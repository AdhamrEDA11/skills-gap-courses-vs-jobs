"""The lifted course builder must produce exactly what the notebook cell produced, byte for byte.

The cleaning moved out of notebook 02 so an archived day can be rebuilt from its raw.db without a warehouse, and the
daily run must not change at all. The strongest check available without a SQL Server is to keep the notebook's cell as it
stood before the lift (frozen below, unchanged) and hold the module to it: same fixture landing store, both routes, every
row compared.

If this test ever fails, the daily run's stg_course has changed shape or value, which is the one thing the lift was not
allowed to do.

Run: python tests/test_stg_course_lift.py
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import stg_course_build  # noqa: E402
import normalise  # noqa: E402
import source_register  # noqa: E402

# the notebook's txt, now lifted: the frozen cell below calls it, so the comparison is against the real helper
txt = normalise.text_of

RUN = '2026-12-16'
SN = {'mit_ocw': ('mit_ocw', 'course', 'MIT Learn (OCW)'), 'mitx_online': ('mitx_online', 'course', 'MITx Online'),
      'ms_learn': ('ms_learn', 'course', 'Microsoft Learn Catalog'),
      'freecodecamp': ('freecodecamp', 'course', 'freeCodeCamp curriculum')}

MIT_OCW = {'results': [
    {'id': 'ocw-1', 'resource_type': 'course', 'free': True, 'title': 'Intro to <b>Stats</b>',
     'description': 'A <i>course</i> about data.', 'offered_by': {'name': 'MIT Sloan'},
     'certification_type': {'name': 'Certificate'}, 'views': 1200, 'last_modified': '2026-11-01',
     'url': 'https://learn.mit.edu/c/1',
     'runs': [{'year': 2025, 'level': [{'name': 'Undergraduate'}], 'instructors': [{'first_name': 'Ada',
                                                                                    'last_name': 'Lovelace'}]}],
     'topics': [{'name': 'Statistics'}]},
    {'id': 'ocw-2', 'resource_type': 'video', 'free': True, 'title': 'A lecture'},
    {'id': 'ocw-3', 'resource_type': 'course', 'free': False, 'title': 'Paid'},
]}
MITX = {'results': [
    {'id': 'mitx-9', 'title': 'Microeconomics', 'page': {'description': 'Prices and markets.',
                                                         'instructors': [{'name': 'R. Solow'}],
                                                         'page_url': 'https://mitxonline.mit.edu/x'},
     'courseruns': [{'language': 'en', 'is_primary_language': True, 'start_date': '2026-01-05'}],
     'max_price': 0, 'min_price': 0, 'certificate_type': 'Verified', 'required_prerequisites': True,
     'topics': [{'name': 'Economics'}]},
]}
MS = {'modules': [{'uid': 'ms-1', 'title': 'Store data in Azure', 'summary': 'Storage options.',
                   'levels': ['beginner'], 'duration_in_minutes': 90, 'locale': 'en-us',
                   'rating': {'average': 4.6}, 'popularity': 8123, 'last_modified': '2026-10-02',
                   'roles': ['developer'], 'products': ['azure'], 'subjects': ['databases'],
                   'url': 'https://learn.microsoft.com/training/ms-1'}]}
FCC = {'chapters': [{'dashedName': 'chapter-one', 'modules': [{'dashedName': 'module-a', 'blocks': [1, 2, 3]}]}]}


def landing():
    """A landing store shaped like data/raw.db: one table, one row per page fetched."""
    db = sqlite3.connect(':memory:')
    db.execute('create table raw (source text, run_date text, page_key text, body text)')
    for source, key, body in (('mit_ocw', 'p1', MIT_OCW), ('mitx_online', 'p1', MITX), ('ms_learn', 'p1', MS),
                              ('freecodecamp', 'sb_alpha.json', FCC)):
        db.execute('insert into raw values (?,?,?,?)', (source, RUN, key, json.dumps(body)))
    db.commit()
    return db


def screen(src, page, stats=None):
    if stats is not None:
        stats.setdefault(src, {'seen': 0})['seen'] += 1
    return page


STATS = {}


def notebook_cell(raw, run):
    """notebooks/02_clean_load.ipynb cell 7 as it stood before the lift, unchanged except for the two helpers above."""
    def L(src):
        for (b,) in raw.execute('select body from raw where source=? and run_date=? order by page_key', (src, run)):
            yield screen(src, json.loads(b), STATS)
    C = []

    def addc(src, sid, title, desc, provider, level, dur, lang, cert, price, free, rating, pop, lm, yr, inst, pre,
             topics, url):
        C.append((f'{src}:{sid}', src, str(sid), title, desc, provider, level, dur, lang, cert, price, free, rating,
                  pop, lm, yr, inst, pre, topics, SN[src][2], url, RUN))
    seen = set()
    for d in L('mit_ocw'):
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
    for d in L('mitx_online'):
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
    for d in L('ms_learn'):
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
    for k, b in raw.execute("select page_key,body from raw where source='freecodecamp' and page_key like 'sb_%' "
                            'and run_date=?', (RUN,)):
        d = json.loads(b)
        name = k[3:-5]
        ch = d.get('chapters') or []
        nb = sum(len(m.get('blocks', [])) for c in ch for m in c.get('modules', [])) if ch else len(d.get('blocks', []))
        mods = (' '.join(m.get('dashedName', '') for c in ch for m in c.get('modules', [])) + ' '
                + ' '.join(c.get('dashedName', '') for c in ch))
        addc('freecodecamp', name, name.replace('-', ' ').title(), (name + ' ' + mods).replace('-', ' '), 'freeCodeCamp',
             None, None, 'en', None, 0.0, 1, None, None, None, None, None, None, f'{nb} blocks',
             f'https://www.freecodecamp.org/learn/{name}/')
    return C


def the_lift_changes_nothing():
    reference = notebook_cell(landing(), RUN)
    lifted = stg_course_build.build_courses(landing(), RUN, screen, txt, SN, STATS)
    assert len(reference) == len(lifted), f'the lift dropped or added rows: {len(reference)} in the notebook, {len(lifted)} lifted'
    for i, (a, b) in enumerate(zip(reference, lifted)):
        assert a == b, f'row {i} differs\n  notebook: {a}\n  lifted:   {b}'
    # the fixture has to exercise every branch, or a passing comparison proves less than it looks
    assert {r[1] for r in lifted} == {'mit_ocw', 'mitx_online', 'ms_learn', 'freecodecamp'}, lifted
    assert len(lifted) == 4, f'expected one row per source in this fixture, got {len(lifted)}'
    print('ok the lifted builder and the notebook cell produce identical rows')


def the_rules_survive():
    rows = stg_course_build.build_courses(landing(), RUN, screen, txt, SN, STATS)
    ocw = [r for r in rows if r[1] == 'mit_ocw'][0]
    assert ocw[3] == 'Intro to Stats', ocw[3]           # HTML stripped
    assert ocw[10] == 0.0 and ocw[11] == 1, ocw         # free course: price 0, is_free 1
    assert ocw[19] == 'MIT Learn (OCW)', ocw            # source_name from the register, not the row
    assert not [r for r in rows if r[2] in ('ocw-2', 'ocw-3')], 'a video or a paid course was kept'
    fcc = [r for r in rows if r[1] == 'freecodecamp'][0]
    assert fcc[2] == 'alpha', fcc                        # sb_alpha.json -> alpha
    assert fcc[18] == '3 blocks', fcc                    # block depth from chapters/modules
    ms = [r for r in rows if r[1] == 'ms_learn'][0]
    assert ms[7] == 1.5, ms                              # 90 minutes -> 1.5 hours
    print('ok the course rules are the notebook rules')


def the_notebook_calls_the_module():
    """One implementation, two callers: a copy left behind in the notebook would drift from the module silently."""
    nb = json.loads((ROOT / 'notebooks' / '02_clean_load.ipynb').read_text(encoding='utf-8'))
    body = '\n'.join(''.join(c.get('source', [])) for c in nb['cells'])
    assert 'stg_course_build' in body, 'the notebook no longer calls pipeline/warehouse/stg_course_build.py'
    assert 'def addc(' not in body, 'the notebook kept its own copy of the course cleaning, so the two will drift'
    print('ok the notebook builds its courses through the module')


def the_register_and_the_text_helper_are_lifted_unchanged():
    """The two helpers the cleaning needs came out of the notebook too, and the notebook uses them rather than copies."""
    assert len(source_register.SOURCES) == 12, 'the register lost or gained a source'
    assert sum(1 for row in source_register.SOURCES if row[1] == 'course') == 4
    assert source_register.BY_KEY['mit_ocw'][2] == 'MIT Learn (OCW)', source_register.BY_KEY['mit_ocw']
    assert normalise.text_of('Intro to <b>Stats</b> &amp; more') == 'Intro to Stats & more'
    assert normalise.text_of('  a\n\n  b  ') == 'a b', 'whitespace is not collapsed the way the notebook collapsed it'
    assert normalise.text_of(None) == '' and normalise.text_of('') == ''
    body = '\n'.join(''.join(c.get('source', []))
                      for c in json.loads((ROOT / 'notebooks' / '02_clean_load.ipynb').read_text(encoding='utf-8'))['cells'])
    assert 'source_register' in body, 'the notebook no longer reads the register from pipeline/collect/source_register.py'
    assert 'from normalise import text_of as txt' in body, 'the notebook no longer uses the lifted text helper'
    assert 'class T(HTMLParser)' not in body, 'the notebook kept its own text helper'
    assert "SRC=[('mit_ocw'" not in body, 'the notebook kept its own copy of the register'
    print('ok the register and the text helper are lifted, and the notebook uses them')


def main():
    for test in (the_lift_changes_nothing, the_rules_survive, the_notebook_calls_the_module,
                 the_register_and_the_text_helper_are_lifted_unchanged):
        test()
    print('4 tests passed')


if __name__ == '__main__':
    main()
