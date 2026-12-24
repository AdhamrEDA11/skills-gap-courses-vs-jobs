import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""The course rows of a run, built from its raw landing store, as one pure function.

Why this is a module and not notebook code. stg_course is written once per run and never kept by day, so no stored day can
answer a measure that reads it: [Free Share], [Catalogs Collected] and [Published Courses Teaching Nothing] raise
NotStored for any day but the newest, and the four course marts (mart_course_provider, mart_course_level,
mart_course_hours, mart_course_provider_skill) are published snapshots derived from it. To read pages 1 and 4 on an
archived day, that day's stg_course has to be rebuilt from that day's raw.db, which is archived per run as
raw-<date>-<run_id>. Notebook cells cannot be called from a workflow, so the cleaning lives here and the notebook calls
it: one implementation, two callers.

The rules are the notebook's, unchanged and in the same order: MIT OCW free courses only, MITx Online with its
prerequisite flag, Microsoft Learn across modules, learning paths, courses and certifications, and freeCodeCamp one
course per superblock keyed sb_*.json with its block depth. A row is a 22-tuple in the column order the notebook's insert
uses, and nothing here decides what to do with it.

  from stg_course_build import build_courses
  C = build_courses(raw, run, screen, txt, SN)      # raw: sqlite3 connection to data/raw.db
"""
import json


def build_courses(raw, run, screen, txt, sources, stats=None):
    """Every course row for `run`, in the notebook's column order.

    raw      sqlite3 connection to the run's data/raw.db
    run      the run date, as stored in the landing layer
    screen   schema_contract.screen, applied to each page as it is read
    txt      the notebook's HTML-to-text, the one function the cleaning depends on for wording
    sources  the source register: sources[src][2] is the name a row carries
    stats    the schema-drift counters the notebook passes to screen; handed on unchanged, so a source whose records are
             dropped for a missing field is still counted the same way it was
    """
    rows = []

    def addc(src, sid, title, desc, provider, level, dur, lang, cert, price, free, rating, pop, lm, yr, inst, pre,
             topics, url):
        rows.append((f'{src}:{sid}', src, str(sid), title, desc, provider, level, dur, lang, cert, price, free,
                     rating, pop, lm, yr, inst, pre, topics, sources[src][2], url, run))

    def pages(src):
        for (body,) in raw.execute('select body from raw where source=? and run_date=? order by page_key', (src, run)):
            yield screen(src, json.loads(body), stats)

    # MIT OCW: free courses only; rows for videos, documents and paid offerings are dropped
    seen = set()
    for d in pages('mit_ocw'):
        for r in d['results']:
            if r['id'] in seen or r.get('resource_type') != 'course' or not r.get('free'):
                continue
            seen.add(r['id'])
            runs = r.get('runs') or []
            yr = max([x.get('year') for x in runs if x.get('year')], default=None)
            lv = sorted({(l.get('name') if isinstance(l, dict) else str(l)) for x in runs for l in (x.get('level') or [])})
            ins = sorted({((i.get('first_name') or '') + ' ' + (i.get('last_name') or '')).strip()
                          for x in runs for i in (x.get('instructors') or [])} - {''})
            top = [t['name'] for t in r.get('topics') or []]
            addc('mit_ocw', r['id'], txt(r['title']), txt(r.get('description')), (r.get('offered_by') or {}).get('name'),
                 ', '.join(lv) or None, None, None, (r.get('certification_type') or {}).get('name'), 0.0, 1, None,
                 r.get('views'), r.get('last_modified'), yr, '; '.join(ins[:8]) or None, None, '; '.join(top),
                 r.get('url') or r.get('learn_url'))

    # MITx Online: the page holds the description and the instructors, the course holds the runs and the price
    for d in pages('mitx_online'):
        for r in d['results']:
            pg = r.get('page') or {}
            runs = r.get('courseruns') or []
            lang = next((x['language'] for x in runs if x.get('is_primary_language')), None)
            yrs = [int(x['start_date'][:4]) for x in runs if x.get('start_date')]
            ins = sorted({str(i.get('name') or i) for i in (pg.get('instructors') or [])})
            free = 1 if (r.get('max_price') in (0, 0.0, None, '0.0') and r.get('min_price') in (0, 0.0, None, '0.0')) else 0
            addc('mitx_online', r['id'], txt(r['title']), txt(pg.get('description')), 'MITx Online', None, None, lang,
                 r.get('certificate_type'), float(r.get('min_price') or 0), free, None, None, None,
                 max(yrs) if yrs else None, '; '.join(ins[:8]) or None, 1 if r.get('required_prerequisites') else 0,
                 '; '.join(t.get('name', str(t)) if isinstance(t, dict) else str(t) for t in r.get('topics') or []),
                 pg.get('page_url') or 'https://mitxonline.mit.edu/')

    # Microsoft Learn: four kinds in one response, each its own row shape
    for d in pages('ms_learn'):
        for kind, key in (('module', 'modules'), ('learning path', 'learningPaths'), ('course', 'courses'),
                          ('certification', 'certifications')):
            for r in d.get(key, []):
                lv = r.get('levels') or []
                dur = (r['duration_in_minutes'] / 60 if r.get('duration_in_minutes') else r.get('duration_in_hours'))
                ex = []
                for k in ('roles', 'products', 'subjects'):
                    ex += r.get(k) or []
                addc('ms_learn', r['uid'], txt(r['title']), txt(r.get('summary')), 'Microsoft Learn (' + kind + ')',
                     ', '.join(lv) or None, dur, (r.get('locale') or (r.get('locales') or [None])[0]), None, 0.0, 1,
                     (r.get('rating') or {}).get('average') if isinstance(r.get('rating'), dict) else None,
                     r.get('popularity'), r.get('last_modified'),
                     int(r['last_modified'][:4]) if r.get('last_modified') else None, None, None, '; '.join(ex),
                     r.get('url'))

    # freeCodeCamp: the superblock files carry no titles, so one course per superblock and the depth is its block count
    for k, b in raw.execute("select page_key,body from raw where source='freecodecamp' and page_key like 'sb_%' "
                            'and run_date=?', (run,)):
        d = json.loads(b)
        name = k[3:-5]
        ch = d.get('chapters') or []
        blocks = (sum(len(m.get('blocks', [])) for c in ch for m in c.get('modules', [])) if ch
                  else len(d.get('blocks', [])))
        mods = (' '.join(m.get('dashedName', '') for c in ch for m in c.get('modules', [])) + ' '
                + ' '.join(c.get('dashedName', '') for c in ch))
        addc('freecodecamp', name, name.replace('-', ' ').title(), (name + ' ' + mods).replace('-', ' '), 'freeCodeCamp',
             None, None, 'en', None, 0.0, 1, None, None, None, None, None, None, f'{blocks} blocks',
             f'https://www.freecodecamp.org/learn/{name}/')
    return rows
