import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""The published set: the day's dimensions and course catalogue, written to data/published/ for the public model to read.

Three allowlists, all written out here rather than derived from data/exports, so nothing becomes public by appearing:

  * which tables are published (PUBLISHED), which are derived here rather than exported (DERIVED), which data/history
    already commits and is therefore pointed at instead of copied (HISTORY_PUBLISHED), and which exist in data/exports and
    never are published (NOT_PUBLISHED, with reasons);
  * which columns of each table are published (COLUMNS), with every column left out named in EXCLUDED_COLS and the reason;
  * which course providers may have per-course rows published at all (PROVIDER_PUBLISH). It fails closed: a source that is
    not on the switch refuses to publish rather than passing through.

The line is catalogue against content. A course's identity and its numbers may be published for a provider whose terms
allow it: course_key, title, provider, source_url, the licence terms, price, rating, hours, level. What the catalogue wrote
about the course may not: a description, a body, a summary, or any other long free-text column, from any source, in any
file. Microsoft Learn publishes no row at all: its API terms forbid copying or redistributing its data, so it contributes
aggregate statistics by provider and by skill (the mart_course_* tables) and nothing else.

dim_course is the one dimension that carries a row for every course key, because the two course facts point at it and a
key it does not hold orphans their rows. A provider that may not have per-course rows published keeps its key and loses
every attribute: the row exists so the relationship holds and the counts reconcile, and metadata_published says which kind
of row it is. stg_course, the per-course table a reader sees, stays filtered to the providers on the switch.

A course's skill pairs are published for every provider, including the one that is off the switch: data/history/fact_course_skill.csv
carries run_date, course_key and skill_id and nothing else, and the terms forbid copying its catalogue text, not the fact that a
course covers a skill. That is why mart_skill_gap.courses equals the distinct courses in it, and why a test asserts it.
Job postings are never published in any shape: the job APIs do not allow republishing them.

manifest.json carries the run date, when it was generated, and per published table its row count and sha256, plus a history
section pointing at the file under data/history that already holds the rest, so a reader can tell a stale day from a fresh
one and a half-written file from a whole one without trusting a commit time.

  python pipeline/warehouse/publish.py            rebuild data/published/ from data/exports/
  python pipeline/warehouse/publish.py --check     fail on anything the allowlists do not carry, on a cell that is content rather
                                        than a label, on a row from a provider that may not be published, and on a
                                        keys-only dimension row that carries an attribute or the wrong flag

A build that cannot publish every allowlisted table writes nothing: the folder keeps the last complete day, dated by its
own manifest, rather than a partial set carrying today's date.
"""
import argparse, collections, csv, hashlib, json, os, re, statistics, sys, tempfile
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPORTS = ROOT / 'data' / 'exports'
HISTORY = ROOT / 'data' / 'history'
OUT = ROOT / 'data' / 'published'
MANIFEST = 'manifest.json'

PUBLISHED = (
    # dimensions: reference data, one row per member, no postings
    'dim_source', 'dim_skill', 'dim_country', 'dim_role_family', 'dim_country_region', 'dim_source_region',
    'dim_employment_type', 'dim_work_mode', 'dim_catalog',
    # course catalogue, per provider, and the aggregates that stand in for a provider whose rows may not be published
    'dim_course', 'stg_course',
    'mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill',
    'salary_by_family',
)

# Built here from the run's own exports, because they are a derived view of the catalogue and the terms rule belongs with
# the publication rule. No notebook, model or .bim change is needed for them.
DERIVED = ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill')

# data/history already commits these publicly, so they are pointed at rather than copied. Power BI reads the path.
HISTORY_PUBLISHED = {
    'mart_skill_gap': 'data/history/mart_skill_gap.csv',
    'mart_family_summary': 'data/history/mart_family_summary.csv',
    'mart_family_skill_gap': 'data/history/mart_family_skill_gap.csv',
    'mart_country_summary': 'data/history/mart_country_summary.csv',
    'mart_country_skill_gap': 'data/history/mart_country_skill_gap.csv',
    'mart_country_coverage': 'data/history/mart_country_coverage.csv',
    'mart_country_reach': 'data/history/mart_country_reach.csv',
    'mart_source_family': 'data/history/mart_source_family.csv',
    'mart_source_family_skill': 'data/history/mart_source_family_skill.csv',
    'mart_source_region': 'data/history/mart_source_region.csv',
    'mart_source_country': 'data/history/mart_source_country.csv',
    'mart_job_mix': 'data/history/mart_job_mix.csv',
    'gate_results': 'data/history/gate_results.csv',
    'pipeline_run': 'data/history/pipeline_run.csv',
    'course_day': 'data/history/course_day.csv',
    'fact_course_skill': 'data/history/fact_course_skill.csv',
    'fact_family_path': 'data/history/fact_family_path.csv',
    'skill_daily': 'data/history/skill_daily.csv',
}

# Tables that exist only as a committed history file: no SQL file creates them, no notebook exports them, so the warehouse
# dictionary in reference/column_descriptions.csv has no entry to name them by. skill_daily is the daily skill series
# history.py writes and the Date table is built from; the manifest points Power BI at it like the marts above. course_day
# is the day index the archive rebuild writes (pipeline/warehouse/rebuild_archive.py), one row per day whose course tables it
# rebuilt, and the Date table starts on its first day.
HISTORY_ONLY = ('skill_daily', 'course_day')

NOT_PUBLISHED = {
    'stg_job': 'posting-level: a title, a company and a description per posting',
    'fact_job_skill': 'posting-level: the posting-to-skill rows',
    'fact_daily_snapshot': 'posting-level: the day\'s postings',
    'job_country': 'posting-level: the country resolved for each posting',
}

# A certificate column carries the provider's own words, and its negative is a value like any other: "No Certificate"
# was counted as a certificate, so every MIT provider read a share of 1.0 while 563 of the 8,024 courses actually carry
# one (7.0%). Anything that names a certificate counts; a blank or a stated absence does not.
NO_CERTIFICATE = ('', 'no certificate', 'none', 'no', 'n/a', 'not stated', 'false', '0')


def has_certificate(value):
    """True only when the catalogue says the course carries a certificate."""
    return str(value or '').strip().lower() not in NO_CERTIFICATE


# The per-course publish switch, by source. Fail closed: a source that is not listed here refuses to publish.
PROVIDER_PUBLISH = {
    'mit_ocw': True,        # CC BY-NC-SA: attribution and non-commercial, credited on the Sources page
    'mitx_online': True,    # metadata only, per the register
    'ms_learn': False,      # API terms forbid copying or redistributing its data: aggregates only
    'freecodecamp': False,  # BSD-3-Clause would allow it; kept off deliberately. Turning it on adds 101 courses to the
                            # 8,026-item catalogue and would re-open every figure reconciled across the site, the model,
                            # the documents and the DAX for about 3% more per-course rows: not worth the churn. One line
                            # to change if that trade is ever worth making.
}
PER_COURSE = ('dim_course', 'stg_course')

# A dimension the facts point at must hold every key they name, or the fact row orphans: on 2026-12-08, 5,230 of the
# 7,641 course-skill links named a key the published dim_course did not hold, on every retained day, and the measure that
# subtracted the two universes read -1,361. So dim_course carries a row for every course key, and a provider that may not
# have per-course rows published keeps its row with these attributes blanked. The row exists for the relationship; it is
# not there to be read. stg_course is not in this set: it is the per-course table a reader sees, and it stays filtered.
KEYS_ONLY_DIM = {'dim_course': ('title', 'level', 'level_raw', 'is_free', 'language', 'source_url')}


def keys_only(rows, table='dim_course'):
    """Every row, with the attributes blanked where the provider is off the publish switch, and the flag that says which."""
    hide = KEYS_ONLY_DIM[table]
    out = []
    for r in rows:
        r = dict(r)
        on = bool(PROVIDER_PUBLISH.get(r.get('source', '')))
        r['metadata_published'] = 1 if on else 0
        if not on:
            for c in hide:
                r[c] = ''
        out.append(r)
    return out

# Every published column, per table. A column absent from both COLUMNS and EXCLUDED_COLS stops that table publishing.
COLUMNS = {
    'dim_source': ('source', 'kind', 'source_name', 'source_url', 'license_terms', 'access'),
    'dim_skill': ('skill_id', 'skill', 'family', 'is_soft_skill', 'origin'),
    'dim_country': ('country_iso2', 'country', 'continent', 'un_region', 'un_subregion', 'region_group'),
    'dim_role_family': ('role_family', 'is_unclassified'),
    'dim_country_region': ('region_group',),
    'dim_source_region': ('region_group',),
    'dim_employment_type': ('employment_type_std', 'label', 'sort_order'),
    'dim_work_mode': ('work_mode', 'label', 'sort_order'),
    'dim_catalog': ('source', 'source_name', 'source_url', 'license_terms', 'access'),
    'salary_by_family': ('role_family', 'postings', 'median', 'p25', 'p75'),
    'dim_course': ('course_key', 'source', 'source_id', 'title', 'provider', 'level', 'level_raw', 'is_free',
                   'language', 'source_name', 'source_url', 'first_seen_run', 'last_seen_run', 'in_current_run',
                   'metadata_published'),
    'stg_course': ('course_key', 'source', 'source_id', 'title', 'provider', 'level', 'level_raw', 'duration_hours',
                   'language', 'certificate', 'price_usd', 'is_free', 'rating', 'popularity_count', 'popularity_score',
                   'last_modified', 'year_taught', 'next_run_year', 'has_prerequisites', 'source_name', 'source_url',
                   'collected_at'),
    'mart_course_provider': ('source', 'provider', 'courses', 'free_share', 'hours_stated', 'hours_avg', 'hours_median',
                             'certificate_share', 'updated_recent_share'),
    'mart_course_level': ('source', 'provider', 'level', 'courses', 'share'),
    'mart_course_hours': ('source', 'provider', 'hours_bucket', 'courses'),
    'mart_course_provider_skill': ('source', 'provider', 'skill_id', 'courses'),
}

# Columns that exist in a published table and are left out, with the reason. Nothing else may be left out.
EXCLUDED_COLS = {
    'stg_course': {
        'description': 'the catalogue\'s own text about the course: content, not catalogue metadata',
        'instructors': 'the names of the people teaching it: no measure reads them, and a person is not catalogue metadata',
        'topics': 'free-text topics lifted from the listing: skills already arrive as fact_course_skill through the skill dictionary',
        'popularity': 'the raw popularity field before it was split into popularity_count and popularity_score',
    },
}

# Never published under any table name, even if a table's allowlist were edited to include one.
CONTENT_COLS = {'description', 'body', 'summary', 'content', 'text', 'long_description', 'about', 'syllabus',
                'job_id', 'posting_id', 'company', 'apply_url'}

# A published or history cell must be a label or a number, not a piece of the catalogue's prose. The column allowlist
# catches a column name; this catches a title column that quietly starts carrying a summary.
MAX_CELL = 200
TAG = re.compile(r'<\s*/?\s*[a-zA-Z][^>]*>')
SENT = re.compile(r'[.!?]\s')
PROSE_WORDS = 12      # a label shorter than this is never judged as prose: catalogue titles carry subtitles and abbreviations


def run_date(env=None):
    return (env if env is not None else os.environ).get('RUN_DATE') or \
        datetime.now(timezone.utc).date().isoformat()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def header(path):
    with open(path, newline='', encoding='utf-8') as f:
        return next(csv.reader(f), [])


def rows_of(path):
    with open(path, newline='', encoding='utf-8') as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)


def read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def bad_cell(col, value):
    """None when the cell is a label or a number, otherwise what is wrong with it."""
    if not isinstance(value, str) or not value:
        return None
    if len(value) > MAX_CELL:
        return f'{col} holds {len(value)} characters'
    if TAG.search(value):
        return f'{col} carries HTML'
    if not col.endswith('_url') and len(value.split()) >= PROSE_WORDS:
        if value.rstrip().endswith('.'):      # a title may end in '?' (a question is a title); prose ends in a full stop
            return f'{col} reads like a sentence rather than a label'
        if len(SENT.findall(value)) >= 3:
            return f'{col} reads like a sentence rather than a label'
    return None


def cell_problems(rows, cols):
    out = []
    for r in rows:
        for c in cols:
            why = bad_cell(c, r.get(c, ''))
            if why:
                out.append(why)
                break
        if out:
            break
    return out


def unknown_columns(table, head):
    """Columns in the export that nobody has decided about: neither published nor excluded with a reason."""
    return [c for c in head if c not in COLUMNS.get(table, ()) and c not in EXCLUDED_COLS.get(table, {})]


def write_csv(path, cols, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, '') for c in cols])
    return len(rows)


def hours_bucket(h):
    try:
        v = float(h)
    except (TypeError, ValueError):
        return 'not stated'
    for lo, hi, label in [(0, 1, 'under 1'), (1, 2, '1 to 2'), (2, 5, '2 to 5'), (5, 10, '5 to 10'),
                          (10, 20, '10 to 20'), (20, 40, '20 to 40')]:
        if lo <= v < hi:
            return label
    return '40 or more'


def course_aggregates(exports, run):
    """The four derived tables, over every source: provider summaries, level mix, hours histogram, provider by skill."""
    sc = read(Path(exports) / 'stg_course.csv')
    dc = read(Path(exports) / 'dim_course.csv')
    fcs = read(Path(exports) / 'fact_course_skill.csv')
    src = {r['course_key']: r.get('source', '') for r in dc}
    by_prov = collections.defaultdict(list)
    for r in sc:
        by_prov[(r.get('source', ''), r.get('provider', ''))].append(r)
    today = date.fromisoformat(run)
    prov = []
    for (s, p), rs in sorted(by_prov.items()):
        hrs = []
        for r in rs:
            try:
                v = float(r.get('duration_hours') or '')
                if v > 0:
                    hrs.append(v)
            except ValueError:
                pass
        recent = 0
        for r in rs:
            lm = (r.get('last_modified') or '').strip()
            if lm:
                try:
                    recent += (today - date.fromisoformat(lm)).days <= 365
                except ValueError:
                    pass
        n = len(rs) or 1
        prov.append({'source': s, 'provider': p, 'courses': len(rs),
                     'free_share': round(sum(1 for r in rs if r.get('is_free') == '1') / n, 4),
                     'hours_stated': len(hrs),
                     'hours_avg': round(statistics.mean(hrs), 2) if hrs else '',
                     'hours_median': round(statistics.median(hrs), 2) if hrs else '',
                     'certificate_share': round(sum(1 for r in rs if has_certificate(r.get('certificate'))) / n, 4),
                     'updated_recent_share': round(recent / n, 4)})
    tot = collections.Counter((r.get('source', ''), r.get('provider', '')) for r in sc)
    lvl = collections.Counter((r.get('source', ''), r.get('provider', ''), r.get('level', '')) for r in sc)
    levels = [{'source': s, 'provider': p, 'level': l, 'courses': n,
               'share': round(n / tot[(s, p)], 4)} for (s, p, l), n in sorted(lvl.items())]
    buckets = collections.Counter((r.get('source', ''), r.get('provider', ''), hours_bucket(r.get('duration_hours')))
                                 for r in sc)
    hours = [{'source': s, 'provider': p, 'hours_bucket': b, 'courses': n}
             for (s, p, b), n in sorted(buckets.items())]
    prov_of = {r['course_key']: (r.get('source', ''), r.get('provider', '')) for r in sc}
    pairs = collections.Counter()
    for r in fcs:
        k = prov_of.get(r.get('course_key', ''))
        if k:
            pairs[(k[0], k[1], r.get('skill_id', ''))] += 1
    skills = [{'source': s, 'provider': p, 'skill_id': k, 'courses': n} for (s, p, k), n in sorted(pairs.items())]
    return {'mart_course_provider': prov, 'mart_course_level': levels, 'mart_course_hours': hours,
            'mart_course_provider_skill': skills}


def build(exports=EXPORTS, out=OUT, run=None, root=None):
    """({table: {rows, sha256}}, problems). Writes nothing at all when any allowlisted table cannot be published."""
    exports, out = Path(exports), Path(out)
    root = Path(root) if root is not None else ROOT
    run = run or run_date()
    problems, plan = [], {}
    for name in PUBLISHED:
        if name in DERIVED:
            continue
        src = exports / f'{name}.csv'
        if not src.exists():
            problems.append(f'{name} is on the published list but this run did not export it')
            continue
        head = header(src)
        unknown = unknown_columns(name, head)
        if unknown:
            problems.append(f'{name} carries {unknown}, which is neither published nor excluded with a reason')
            continue
        bad = [c for c in COLUMNS[name] if c in CONTENT_COLS]
        if bad:
            problems.append(f'{name} publishes {bad}, which is content: never published')
            continue
        rows = read(src)
        if name in PER_COURSE:
            off = sorted({r.get('source', '') for r in rows} - set(PROVIDER_PUBLISH))
            if off:
                problems.append(f'{name} carries sources with no publish decision ({off}): refusing rather than passing '
                                f'them through')
                continue
            if name in KEYS_ONLY_DIM:
                rows = keys_only(rows, name)
            else:
                rows = [r for r in rows if PROVIDER_PUBLISH[r['source']]]
        cols = [c for c in COLUMNS[name] if c in head]
        if name in KEYS_ONLY_DIM and 'metadata_published' not in cols:
            cols = cols + ['metadata_published']       # written here, not carried by the export
        why = cell_problems(rows, cols)
        if why:
            problems.append(f'{name} carries content rather than a label: {why[0]}')
            continue
        plan[name] = (cols, rows)
    for name in DERIVED:
        try:
            plan[name] = (list(COLUMNS[name]), course_aggregates(exports, run)[name])
        except FileNotFoundError as e:
            problems.append(f'{name} needs {Path(e.filename).name} to derive it, and this run did not export it')
    if problems:
        return {}, problems
    out.mkdir(parents=True, exist_ok=True)
    tables = {}
    for name, (cols, rows) in plan.items():
        dest = out / f'{name}.csv'
        n = write_csv(dest, cols, rows)
        tables[name] = {'rows': n, 'sha256': sha256(dest), 'bytes': dest.stat().st_size}
    for f in sorted(out.glob('*.csv')):
        if f.stem not in PUBLISHED:
            f.unlink()
            print(f'removed {f.name}: no longer on the published list', flush=True)
    history = {}
    for name, rel in HISTORY_PUBLISHED.items():
        p = root / rel
        if p.exists():
            history[name] = {'path': rel, 'rows': rows_of(p), 'sha256': sha256(p)}
            if name == 'course_day':
                # Archives can advance while a refresh is gated. Keep both the physical
                # index and the exact subset belonging to the last publication.
                header_line, *days = p.read_bytes().splitlines(keepends=True)
                released = [line for line in days if line.split(b',', 1)[0] <= run.encode()]
                if len(released) != len(days):
                    history[name]['as_published'] = {
                        'rows': len(released),
                        'sha256': hashlib.sha256(header_line + b''.join(released)).hexdigest(),
                    }
    manifest = {'run_date': run,
                'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'tables': {k: {'rows': v['rows'], 'sha256': v['sha256']} for k, v in sorted(tables.items())},
                'history': dict(sorted(history.items()))}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return tables, problems


def check(out=OUT, root=None, run=None):
    """Problems with the folder and the history it points at: a file the allowlists do not carry, a manifest entry that
    disagrees with its file, a content column or a content-shaped cell, a row from a provider that may not be published,
    an allowlisted table the folder does not carry at all, and a manifest that describes a different day than this run.

    The last two close the gap that let a stale manifest sit inside a fresh commit: every other check here compares the
    manifest with the files beside it, so a whole folder from an older day - or a folder missing a table, with a manifest
    hand-written to match - agreed with itself and passed, while Power BI read a manifest that was not this run's."""
    out = Path(out)
    root = Path(root) if root is not None else ROOT
    run = run or run_date()
    if not out.exists():
        return [f'{out} does not exist']
    mpath = out / MANIFEST
    if not mpath.exists():
        return [f'{out / MANIFEST} is missing']
    manifest = json.loads(mpath.read_text(encoding='utf-8'))
    tables = manifest.get('tables') or {}
    problems = []
    for f in sorted(out.glob('*.csv')):
        if f.stem not in PUBLISHED:
            problems.append(f'{f.name} is in the published folder but not on the allowlist')
            continue
        entry = tables.get(f.stem)
        if not entry:
            problems.append(f'{f.name} has no manifest entry')
            continue
        if sha256(f) != entry.get('sha256'):
            problems.append(f'{f.name} does not match the sha256 in the manifest (half-written or edited since)')
        rows = rows_of(f)
        if rows != entry.get('rows'):
            problems.append(f'{f.name} holds {rows} rows, the manifest says {entry.get("rows")}')
        head = header(f)
        extra = [c for c in head if c not in COLUMNS.get(f.stem, ())]
        if extra:
            problems.append(f'{f.name} carries {extra}, which is not on its column allowlist')
        bad = [c for c in head if c in CONTENT_COLS]
        if bad:
            problems.append(f'{f.name} carries {bad}, which is content: never published')
        data = read(f)
        why = cell_problems(data, head)
        if why:
            problems.append(f'{f.name} carries content rather than a label: {why[0]}')
        if f.stem in KEYS_ONLY_DIM:
            hide = KEYS_ONLY_DIM[f.stem]
            leaked = [r.get('course_key', '?') for r in data
                      if not PROVIDER_PUBLISH.get(r.get('source', ''))
                      and (r.get('metadata_published') != '0' or any(r.get(c, '') for c in hide))]
            if leaked:
                problems.append(f'{f.name} carries attributes, or no metadata_published flag, on a row whose provider may '
                                f'not publish them: {leaked[:3]}')
            unflagged = [r.get('course_key', '?') for r in data
                         if PROVIDER_PUBLISH.get(r.get('source', '')) and r.get('metadata_published') != '1']
            if unflagged:
                problems.append(f'{f.name} carries rows from a provider that may publish them without the flag: {unflagged[:3]}')
        elif f.stem in PER_COURSE:
            off = sorted({r.get('source', '') for r in data} - {s for s, on in PROVIDER_PUBLISH.items() if on})
            if off:
                problems.append(f'{f.name} carries rows from {off}, which may not be published')
    for name in tables:
        if name not in PUBLISHED:
            problems.append(f'the manifest lists {name}, which is not on the allowlist')
        elif not (out / f'{name}.csv').exists():
            problems.append(f'the manifest lists {name} but {name}.csv is missing')
    for name in HISTORY_PUBLISHED:
        if name not in (manifest.get('history') or {}):
            problems.append(f'the manifest does not point at the history file for {name}')
    for name in PUBLISHED:
        if not (out / f'{name}.csv').exists():
            problems.append(f'{name}.csv is missing: the allowlist says this run publishes it, and a folder without it '
                            "is not this run's")
    for name, entry in (manifest.get('history') or {}).items():
        p = root / (entry.get('path') or '')
        if not entry.get('path'):
            problems.append(f'the history entry for {name} has no path')
        elif not p.exists():
            problems.append(f'the history entry for {name} points at {entry["path"]}, which does not exist')
        elif sha256(p) != entry.get('sha256'):
            problems.append(f'{entry["path"]} does not match the sha256 in the manifest')
        else:
            head = header(p)
            bad = [c for c in head if c in CONTENT_COLS]
            if bad:
                problems.append(f'{entry["path"]} carries {bad}, which is content: no history file may hold it')
            why = cell_problems(read(p), head)
            if why:
                problems.append(f'{entry["path"]} carries content rather than a label: {why[0]}')
    if not manifest.get('run_date'):
        problems.append('the manifest has no run_date')
    elif manifest['run_date'] != run:
        problems.append(f'the manifest says the published set is for {manifest["run_date"]}, but this run is {run}: a '
                        'manifest from another day describes files from another day')
    if not manifest.get('generated_at'):
        problems.append('the manifest has no generated_at')
    return problems


def built_now(exports=None, root=None):
    """(folder, problems) for the published set this run would write, built into a temporary directory.

    The folder and its manifest are one product of one run, so they are checked as a pair. data/published is written by the
    publish step, which runs after the gate passes, so a test that read it was comparing the last green run's folder against
    history files this run had already rewritten: on 2026-12-08 that failed every run from 11:53 on while the data itself
    was fine. Returns (None, []) when there is nothing to build, which is a local run outside the pipeline."""
    exports = Path(exports) if exports is not None else EXPORTS
    if not (exports / 'stg_course.csv').exists():
        return None, []
    out = Path(tempfile.mkdtemp(prefix='published-this-run-')) / 'published'
    tables, problems = build(exports=exports, out=out, run=run_date(), root=root)
    return out, problems


PUBNOTE = re.compile(r'The published set this page was built from is the manifest generated \d{4}-\d{2}-\d{2}T[\d:]+Z\.')


def stamp_site(root=None):
    """Rewrite the page sentence that names the published set, from the manifest this run committed.

    The pages are built in the notebook step, before this module writes the manifest, so the sentence named the previous
    generation: on 12 December 2026 site/index.html said "generated 2026-12-11T18:53:51Z" while the committed manifest
    said 21:22:56Z, and the two differed by six rows of dim_course and six of stg_course. The sentence exists only so a
    reader can trace the page to the set it came from, which makes a wrong one worse than none. Returns (pages rewritten,
    pages that still disagree)."""
    root = Path(root) if root is not None else ROOT
    path = root / 'data' / 'published' / MANIFEST
    if not path.exists():
        return [], ['data/published/manifest.json is missing, so no page can name the set it was built from']
    gen = (json.loads(path.read_text(encoding='utf-8')).get('generated_at') or '').strip()
    if not gen:
        return [], ['the published manifest names no generated_at']
    want = f'The published set this page was built from is the manifest generated {gen}.'
    changed, bad = [], []
    for page in sorted((root / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        if not PUBNOTE.search(body):
            continue
        new = PUBNOTE.sub(want, body, count=1)
        if new != body:
            page.write_text(new, encoding='utf-8')
            changed.append(page.name)
        if want not in page.read_text(encoding='utf-8'):
            bad.append(page.name)
    return changed, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--powerbi-only', action='store_true', help='rebuild from the verified public inputs')
    ap.add_argument('--stamp-site', action='store_true')
    a = ap.parse_args()
    if a.stamp_site:
        changed, bad = stamp_site()
        print(f'the published-set sentence was rewritten on {len(changed)} page(s)')
        for page in bad:
            print(f'::error::{page} does not name the manifest this run published')
        return 1 if bad else 0
    import powerbi_star
    if a.check or a.powerbi_only:
        problems = check()
        if not problems:
            powerbi_star.publish(check=a.check)

        print(f'published set: {len(PUBLISHED)} tables allowed, {len(list(OUT.glob("*.csv")))} files on disk')
        for p in problems:
            print('FAIL', p, flush=True)
        return 1 if problems else 0
    tables, problems = build()
    for p in problems:
        print('::warning::' + p, flush=True)
    if problems:
        print('the published folder was not touched: it still holds the last complete day', flush=True)
        return 1
    powerbi_star.publish()
    total = sum(t['bytes'] for t in tables.values())
    print(f'published {len(tables)} tables, {sum(t["rows"] for t in tables.values())} rows, {total} bytes '
          f'for {run_date()}', flush=True)
    for name, t in tables.items():
        dropped = sorted(EXCLUDED_COLS.get(name, {}))
        print(f'  {name}.csv {t["rows"]} rows {t["bytes"]} bytes {t["sha256"][:12]}'
              + (f' (dropped {dropped})' if dropped else ''), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
