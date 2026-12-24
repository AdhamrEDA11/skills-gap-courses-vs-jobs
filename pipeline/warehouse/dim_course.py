"""dim_course: the course dimension, one row per course key the model has ever seen.

Why it exists: `fact_course_skill` and `fact_family_path` keep one block of rows per run date, and a catalogue can drop a
course that an earlier block still names. `stg_course` is the run's snapshot, so a relationship from those facts to it
orphans every row whose course has since left its catalogue: `mit_ocw:21208` was in the 2026-12-02 to 12-04 blocks and is
in no later snapshot. This dimension never drops a key. Each run merges the snapshot into the rows already stored, and the
first build also seeds the keys the retained history names, so history written before this file existed resolves too.

`first_seen_run` and `last_seen_run` say when a course was in a run's catalogue. `in_current_run` is 1 when this run's
`stg_course` holds the course, so a course-supply count can read the current members while a Date filter still reaches the
history rows. Attributes come from the last run that had the course; a course that left before this file existed is seeded
from its last `fact_family_path` row, and what that row does not carry stays blank rather than being guessed.

Usage:
  python pipeline/warehouse/dim_course.py            merge this run's snapshot into data/exports/dim_course.csv
  python pipeline/warehouse/dim_course.py --check    report only; exit 1 if a retained course key is not in the dimension
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv, datetime, os, sys
from pathlib import Path

import publish  # the per-course publish switch, one home for it
PUBLISH = publish.PROVIDER_PUBLISH

ROOT = Path(__file__).resolve().parents[2]
EXPORTS = ROOT / 'data' / 'exports'
HISTORY = ROOT / 'data' / 'history'
DIM = EXPORTS / 'dim_course.csv'

COLS = ['course_key', 'source', 'source_id', 'title', 'provider', 'level', 'level_raw', 'is_free', 'language',
        'source_name', 'source_url', 'first_seen_run', 'last_seen_run', 'in_current_run', 'metadata_published']
DESC = COLS[:11]                      # the descriptive columns, copied from stg_course when it has the course
FROM_STG = ['title', 'provider', 'level', 'level_raw', 'is_free', 'language', 'source_name', 'source_url']
FROM_PATH = ['title', 'provider', 'level', 'level_raw', 'source_url']   # all a fact_family_path row carries
HIST_FACTS = ['fact_course_skill', 'fact_family_path']


def read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def split_key(key):
    source, _, source_id = str(key).partition(':')
    return source, source_id


def history_keys(root=ROOT):
    """{course_key: (first run date, last run date)} over every retained block of the fact tables that name a course."""
    first, last = {}, {}
    for t in HIST_FACTS:
        p = Path(root) / 'data' / 'history' / f'{t}.csv'
        if not p.exists():
            continue
        for r in read(p):
            k, d = r.get('course_key', ''), r.get('run_date', '')
            if not k or not d:
                continue
            if k not in first or d < first[k]:
                first[k] = d
            if k not in last or d > last[k]:
                last[k] = d
    return {k: (first[k], last[k]) for k in first}


def path_attributes(root=ROOT):
    """{course_key: {title, provider, level, level_raw, source_url}} from the newest fact_family_path row for each key,
    which is the only description a course that has left the catalogue still has."""
    p = Path(root) / 'data' / 'history' / 'fact_family_path.csv'
    if not p.exists():
        return {}
    best = {}
    for r in read(p):
        k = r.get('course_key', '')
        if not k:
            continue
        if k not in best or r.get('run_date', '') >= best[k].get('run_date', ''):
            best[k] = r
    return {k: {c: r.get(c, '') for c in FROM_PATH} for k, r in best.items()}


def build(stg_rows, prev_rows=(), hist=None, attrs=None, run=None):
    """The merged dimension. stg_rows is this run's snapshot, prev_rows the dimension as stored, hist the retained
    history keys, attrs the descriptions that history still holds. Pure: the same inputs give the same rows."""
    run = str(run)
    hist, attrs = hist or {}, attrs or {}
    names = {r.get('source', ''): r.get('source_name', '') for r in stg_rows if r.get('source')}
    dim, order = {}, []
    for r in prev_rows:                                  # keep what is already stored, in its own order
        k = r.get('course_key', '')
        if not k or k in dim:
            continue
        dim[k] = {c: r.get(c, '') for c in COLS}
        order.append(k)
    current = set()
    for r in stg_rows:                                   # this run's snapshot wins on every descriptive column
        k = r.get('course_key', '')
        if not k:
            continue
        current.add(k)
        old = dim.get(k)
        row = {c: (r.get(c, '') if c in FROM_STG else '') for c in COLS}
        row['course_key'], row['source'], row['source_id'] = k, *split_key(k)
        row['first_seen_run'] = min(old['first_seen_run'], run) if old and old.get('first_seen_run') else run
        row['last_seen_run'] = run
        row['in_current_run'] = 1
        if old is None:
            order.append(k)
        dim[k] = row
    for k in order:                                      # a course this run's catalogue no longer holds
        if k not in current:
            dim[k]['in_current_run'] = 0
    # 1 when this row carries the catalogue's attributes, 0 when the provider's terms do not allow publishing them. The
    # row exists either way, so every key the two course facts name resolves; publish.py blanks the attributes and
    # sheet_sync.py mirrors only the 1s, and a listing that shows titles filters on this column.
    for k in order:
        dim[k]['metadata_published'] = 1 if PUBLISH.get(dim[k]['source'], False) else 0
    for k, (first, last) in sorted(hist.items()):        # a key the retained history names and no snapshot has
        if k in dim:
            continue
        row = {c: '' for c in COLS}
        row['course_key'], row['source'], row['source_id'] = k, *split_key(k)
        for c in FROM_PATH:
            row[c] = (attrs.get(k) or {}).get(c, '')
        row['source_name'] = names.get(row['source'], '')
        row['first_seen_run'], row['last_seen_run'] = first, last
        row['in_current_run'] = 1 if k in current else 0
        dim[k] = row
        order.append(k)
    return [dim[k] for k in sorted(dim)]


def write(rows, path=None):
    path = Path(path or DIM)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)


def problems(rows, stg_rows, hist):
    """What a reader must be told: a repeated key, a key from the history the dimension does not hold, a key this run
    collected that the dimension lost, or a run window that runs backwards."""
    bad = []
    keys = [r['course_key'] for r in rows]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        bad.append(f'{len(dup)} repeated course_key(s): {dup[:5]}')
    have = set(keys)
    miss_hist = sorted(set(hist) - have)
    if miss_hist:
        bad.append(f'{len(miss_hist)} retained history key(s) not in the dimension: {miss_hist[:5]}')
    miss_stg = sorted({r.get('course_key', '') for r in stg_rows if r.get('course_key')} - have)
    if miss_stg:
        bad.append(f'{len(miss_stg)} key(s) collected in this run are not in the dimension: {miss_stg[:5]}')
    backwards = [r['course_key'] for r in rows if r['first_seen_run'] and r['last_seen_run']
                 and r['first_seen_run'] > r['last_seen_run']]
    if backwards:
        bad.append(f'{len(backwards)} row(s) whose first_seen_run is after last_seen_run: {backwards[:5]}')
    return bad


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    run = os.environ.get('RUN_DATE') or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    stg = EXPORTS / 'stg_course.csv'
    if not stg.exists():
        print(f'nothing to merge: {stg.relative_to(ROOT)} does not exist (a pipeline run writes it)')
        return 2
    stg_rows = read(stg)
    prev = read(DIM) if DIM.exists() else []
    hist, attrs = history_keys(ROOT), path_attributes(ROOT)
    if '--check' in argv:                 # the file as stored, not a rebuild: the check must see a gap, not repair it
        bad = problems(prev, stg_rows, hist)
        if bad:
            print('dim_course does not cover the model: ' + '; '.join(bad))
            return 1
        print(f'dim_course covers every retained key: {len(prev):,} courses, {len(hist):,} named by the history')
        return 0
    rows = build(stg_rows, prev, hist, attrs, run)
    bad = problems(rows, stg_rows, hist)
    write(rows)
    new = len({r['course_key'] for r in rows}) - len({r['course_key'] for r in prev})
    seeded = len(set(hist) - {r['course_key'] for r in prev} - {r.get('course_key', '') for r in stg_rows})
    gone = sum(1 for r in rows if r['in_current_run'] == 0)
    print(f'dim_course: {len(rows):,} courses for {run}: {new:,} new, {seeded:,} seeded from the retained history, '
          f'{gone:,} not in this run\'s catalogue')
    if bad:
        print('  WARNING: ' + '; '.join(bad))
    return 0


if __name__ == '__main__':
    sys.exit(main())
