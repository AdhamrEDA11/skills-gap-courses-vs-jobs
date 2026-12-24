"""Daily history of the published marts and facts, so a report filtered to an earlier day still answers.

`data/exports/` holds the latest run only, so a model built from it can only describe today: every table is one snapshot
and a Date filter has nothing to cut. This module keeps the same tables as history instead: `data/history/<table>.csv`,
one block of rows per run date, with `run_date` as the first column so Power BI can relate each table to the Date table.

Rules, the same ones `history.py` has always used for skill_daily:
  * one block per run date; a rerun replaces that date and leaves every other date untouched;
  * `run_date` is the first column of every history file;
  * a file is cut back to its own window of run dates (see KEEP_DAYS and KEEP_DAYS_HEAVY), so the repository cannot
    grow without a limit and no day disappears without a stated rule;
  * only published aggregates are written here. No posting-level row (stg_job, fact_job_skill, job_country) ever is;
  * a column an export has gained since a day was stored is added to the stored blocks as null, and the day-blocks that
    carry null are written down in data/history/schema_changes.md. Null means "no value was ever recorded for that day",
    which is the honest record: nothing computes or infers a value for a day that predates the column;
  * a column an export no longer has, or one that was renamed, is not a widening: the day is not appended and the run
    fails, because the model would plot two different definitions on one axis. RENAMES maps the pure renames so those days
    are still kept by --backfill.

What is in `HISTORY` and what is deliberately not is decided by size; the numbers are in `SIZE_NOTE` below and in
docs/analysis-design/06_data_model.md. The catalogue (stg_course) is the one table a run cannot afford to copy: 3.5 MB of
the 4.7 MB total, and the course numbers the pages show are recomputed from the marts.

Usage:
  python pipeline/warehouse/history_tables.py                     append today's exports (RUN_DATE, else today in UTC)
  python pipeline/warehouse/history_tables.py --report 2026-12-02 print the stored rows of one day
  python pipeline/warehouse/history_tables.py --migrate           widen stored blocks to the columns the contract declares, null for days before a column
  python pipeline/warehouse/history_tables.py --backfill          rebuild history from the daily commits already in git
  python pipeline/warehouse/history_tables.py --days              print the run dates each table holds and the size on disk
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv, json, os, subprocess, sys, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPORTS = ROOT / 'data' / 'exports'

# Tables that carry a course's own fields: a title, a link. A row from a provider whose terms do not allow publishing its
# data never enters one, and the switch is the same PROVIDER_PUBLISH that pipeline/warehouse/publish.py uses for data/published/, so
# there is one place to turn a provider on or off. Fail closed: a course_key whose source nobody has decided about is
# dropped and named in the log rather than written.
HISTORY_DIR = ROOT / 'data' / 'history'

# Retention is two windows, because the tables are two very different sizes. The figures are bytes per run, measured on
# the 5 Dec 2026 exports and written beside each table in HISTORY below.
KEEP_DAYS = 365         # the run logs and the summary marts: 61.7 KB a run, so a year is 22 MB of working tree, and a
                        # date filter on the pages' numbers reaches back a year instead of a month
KEEP_DAYS_HEAVY = 14    # the four drill tables (a skill inside a family, a skill inside a country, a skill inside a source
                        # and family, course to skill): 1.1 MB a run, so 14 days is 15 MB. A year of these alone would be
                        # 419 MB, and 30 days was 34 MB: the whole file is rewritten on every run, so the window is what
                        # the daily commit pays
HEAVY = {'mart_family_skill_gap', 'mart_country_skill_gap', 'mart_source_family_skill', 'fact_course_skill'}   # the tables on KEEP_DAYS_HEAVY
DATE_COL = 'run_date'
CHANGES = 'schema_changes.md'   # the store's own record of a column it gained after some day-blocks were written

# Every published mart and fact the pages read, plus the two run logs. Sizes are bytes per run from the 5 Dec exports.
HISTORY = [
    'mart_skill_gap',            # 11.7 KB  demand and supply per skill
    'mart_family_summary',       #  0.9 KB  postings per role family
    'mart_family_skill_gap',     # 180 KB   skill inside a family
    'mart_country_summary',      #  3.7 KB  postings per country
    'mart_country_skill_gap',    # 288 KB   skill inside a country
    'mart_country_coverage',     #  1.4 KB  why a posting was not placed
    'mart_country_reach',        #  9.6 KB  single-country against listed
    'mart_source_family',        #  4.8 KB  postings per source and family
    'mart_source_family_skill',  # 318 KB   skill inside a source and a family (drill): the source signature reads it
    'mart_source_region',        #  1.1 KB  postings per source and region
    'mart_source_country',       #  3.9 KB  postings per source and country
    'mart_job_mix',              #  1.3 KB  employment type and work mode
    'fact_family_path',          # 12.7 KB  coverage paths
    'fact_course_skill',         # 361 KB   course to skill links (supply shares)
    'gate_results',              # 10.1 KB  one row per gate per source per run
    'pipeline_run',              #  0.5 KB  one row per source per run
]

# Kept as a single snapshot, with the reason, so nobody has to guess later.
NOT_IN_HISTORY = {
    'course_day': 'written by the archive rebuild (pipeline/warehouse/rebuild_archive.py) from the days it produced, one row per '
                  'rebuilt day, not by the run\'s exports: history_tables appends exports, and this file has no export '
                  'to append',
    'stg_course': 'the course catalogue: 3.5 MB a run, 72% of everything. Course numbers on the pages are read from the marts (mart_skill_gap courses, mart_family_summary), which do keep history',
    'dim_source, dim_skill, dim_course, dim_country, dim_role_family, dim_country_region, dim_source_region, dim_employment_type, dim_work_mode, dim_catalog': 'reference data, not facts: a dim is one row per member and does not change with the run',
    'stg_job, fact_job_skill, fact_daily_snapshot': 'posting-level, git-ignored and never published',
}
# Column names that changed after a day was published, old name to the name it has now. A pure rename keeps the numbers,
# so the day is still comparable; backfill re-checks the derived columns before it accepts such a day. A column that was
# added or dropped makes the day incomparable (a row without skill_id cannot join the skill table), so that day is skipped.
RENAMES = {
    'mart_skill_gap': {'all_jobs': 'denominator_jobs', 'all_courses': 'denominator_courses'},
    'mart_family_summary': {'all_jobs': 'jobs_all_sources', 'feed_jobs': 'jobs_unfiltered_feed',
                            'feed_share': 'share_of_unfiltered_feed', 'himalayas_feed_jobs': 'jobs_himalayas_feed',
                            'himalayas_feed_share': 'share_of_himalayas_feed'},
}
FLOOR = 0.005           # the Gap Floor: supply is never divided by less than 0.5% of the catalogue

SIZE_NOTE = ('one run of HISTORY is 1.53 MB as CSV: 61.7 KB in the run logs and summary marts and the rest in the four '
             'drill tables. The two windows are why the folder is 38 MB and not 441: a year of the first class is 22 MB, '
             '14 days of the second is 15 MB, while a year of everything would be 441 MB. The 90-day workflow artifact '
             'holds a second copy of the same files.')


def window(table):
    """Run dates kept for one history table: a year for the run logs and summary marts, two weeks for the drill tables."""
    return KEEP_DAYS_HEAVY if table in HEAVY else KEEP_DAYS


def windows():
    """The retention rule in words, for the run log, the site and the guard: which tables keep a year and which keep two
    weeks, so a missing day is read as the stated cut rather than discovered as a truncation."""
    light = [t for t in HISTORY if t not in HEAVY]
    heavy = [t for t in HISTORY if t in HEAVY]
    return (f'{len(light)} tables keep {KEEP_DAYS} run dates: {", ".join(light)}. '
            f'{len(heavy)} keep {KEEP_DAYS_HEAVY}: {", ".join(heavy)} (1.1 MB a run against 61.7 KB, so a year of them '
            f'would be 419 MB).')


def run_date(env=None):
    """The run date: RUN_DATE when run.py set it, else today in UTC, the same rule as pipeline/warehouse/history.py."""
    return (env if env is not None else os.environ).get('RUN_DATE') or datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def path(table, dest=HISTORY_DIR):
    return Path(dest) / f'{table}.csv'


def read(table, dest=HISTORY_DIR):
    """(header, rows) of a history file; ([run_date]+header of the export, []) when it does not exist yet."""
    p = path(table, dest)
    if not p.exists():
        return None, []
    with open(p, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    return (rows[0], rows[1:]) if rows else (None, [])


def days(table, dest=HISTORY_DIR):
    """The run dates a history file holds, oldest first."""
    header, rows = read(table, dest)
    if not header or DATE_COL not in header:
        return []
    i = header.index(DATE_COL)
    return sorted({r[i] for r in rows if len(r) > i and r[i]})


def read_day(table, run, dest=HISTORY_DIR):
    """The rows stored for one run date, as dicts."""
    header, rows = read(table, dest)
    if not header:
        return []
    return [dict(zip(header, r)) for r in rows if len(r) == len(header) and r[header.index(DATE_COL)] == run]


def write(table, header, rows, dest=HISTORY_DIR):
    """Write a history file: run_date first, then `header`, rows ordered by date so a diff reads as a day at a time."""
    Path(dest).mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path(table, dest)) + '.tmp')
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([DATE_COL] + list(header))
        w.writerows(sorted(rows, key=lambda r: (r[0], r[1:])))
    tmp.replace(path(table, dest))


def note_change(table, added, blocks, dest=HISTORY_DIR):
    """Record a column the store gained after these day-blocks were written, in data/history/schema_changes.md.
    One row per table and column, so the note says which days carry null and why, and nothing is written by hand."""
    p = Path(dest) / CHANGES
    lines = p.read_text(encoding='utf-8').splitlines() if p.exists() else []
    if not lines:
        lines = ['# History schema changes', '',
                 'One row per column a stored history file gained after some of its day-blocks were written. Written by '
                 'pipeline/warehouse/history_tables.py when it appends a day or runs --migrate; nothing here is edited by hand. Null '
                 'means the column did not exist when that day was stored and no value was ever recorded for it: nothing '
                 'computes or infers one.', '',
                 '| date (UTC) | table | column added | day-blocks that carry null | why |',
                 '|---|---|---|---|---|']
    key = f'| {table} | {", ".join(added)} |'
    if not any(key in line for line in lines):
        lines.append(f'| {datetime.datetime.now(datetime.timezone.utc).date().isoformat()} | {table} | {", ".join(added)} | '
                     f'{len(blocks)}: {", ".join(blocks)} | the column did not exist when these days were stored, so no '
                     'value was ever recorded for them; null rather than computed |')
        p.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return p


def widen(table, old_header, old, want, dest=HISTORY_DIR):
    """Bring stored blocks up to `want` when the export gained columns: the new columns are null on every stored row.
    Returns (header, rows). A column the export no longer has, or one renamed, is not a widening but a change of
    definition, so it raises: the model must never plot two definitions on one axis."""
    old_cols, want_cols = list(old_header), list(want)
    added = [c for c in want_cols if c not in old_cols]
    lost = [c for c in old_cols if c not in want_cols]
    if lost:
        raise ValueError(f'{table}: the export has columns {want_cols} and the stored blocks have {old_cols}; a column was '
                         'removed or renamed, so the old blocks are not comparable. Delete data/history/' + table + '.csv to restart it.')
    idx = {c: old_header.index(c) for c in old_cols}
    rows = [[r[idx[c]] if c in idx and idx[c] < len(r) else '' for c in want_cols] for r in old]
    if added:
        blocks = sorted({r[0] for r in rows})
        note_change(table, added, blocks, dest)
        print(f'{table}: {len(blocks)} stored day-block(s) gained {", ".join(added)} as null ({blocks[0]} to {blocks[-1]}); '
              'no value was recorded for those days, so none is computed')
    return list(want), rows


def append_day(run, table, header, rows, dest=HISTORY_DIR, keep=None):
    """Replace one run date's block, keep every other date, then cut the file back to `keep` newest dates.
    Returns (dates_kept, rows_for_this_date)."""
    keep = keep or window(table)
    old_header, old = read(table, dest)
    want = [DATE_COL] + list(header)
    if old_header and old_header != want:
        old_header, old = widen(table, old_header, old, want, dest)
    old = [r for r in old if r[0] != run]
    add = [[run] + list(r) for r in rows]
    kept = sorted({r[0] for r in old} | {run})[-keep:]
    write(table, header, (r for r in old + add if r[0] in kept), dest)
    return len(kept), len(add)


def export_header(table, exports=EXPORTS):
    """The column names today's export of one table has, or None when the export is not there."""
    p = Path(exports) / f'{table}.csv'
    if not p.exists():
        return None
    with open(p, newline='', encoding='utf-8') as f:
        row = next(csv.reader(f), None)
    return None if not row else [c for c in row if c != DATE_COL]


def gap_recomputes(header, body):
    """True when demand_share, supply_share and gap_index still recompute from jobs and courses at the 0.5% floor,
    which is the check model_guard.py makes on today's export. A day that fails it was built by another rule."""
    need = ('jobs', 'denominator_jobs', 'courses', 'denominator_courses', 'demand_share', 'supply_share', 'gap_index')
    if not all(c in header for c in need):
        return False
    i = {c: header.index(c) for c in need}
    for r in body:
        d, nc = int(r[i['denominator_jobs']] or 0), int(r[i['denominator_courses']] or 0)
        ds = int(r[i['jobs']]) / d if d else 0
        ss = int(r[i['courses']]) / nc if nc else 0
        gap = ds / max(ss, FLOOR)
        if (abs(ds - float(r[i['demand_share']])) > 0.00006 or abs(ss - float(r[i['supply_share']])) > 0.00006
                or abs(gap - float(r[i['gap_index']])) > 0.011 + 0.0002 * gap):
            return False
    return True


def comparable(table, header, body, exports=EXPORTS):
    """(today's header, rows in that column order) when the day can sit beside today's rows, else None."""
    cur = export_header(table, exports)
    if not cur:
        return None
    cols = [RENAMES.get(table, {}).get(c, c) for c in header]
    if sorted(cols) != sorted(cur) or len(set(cols)) != len(cols):
        return None
    idx = [cols.index(c) for c in cur]
    rows = [[r[j] for j in idx] for r in body]
    if table in RENAMES and not gap_recomputes(cur, rows):
        return None
    return cur, rows


# Tables that carry a course's own fields, and so follow the provider switch. fact_course_skill is not one of them: its
# three columns are run_date, course_key and skill_id, no title, no URL, no free text, so every provider's pairs stay and
# mart_skill_gap.courses keeps matching the distinct courses here. A table that carries a title or a URL belongs below.
COURSE_ROW_TABLES = ('fact_family_path',)


def course_rows(header, body, switch=None):
    """(kept, {source: dropped}, [sources with no decision]) for a table that carries a course's own fields."""
    import publish
    switch = switch if switch is not None else publish.PROVIDER_PUBLISH
    i = header.index('course_key')
    kept, dropped, refused = [], {}, set()
    for r in body:
        src = (r[i] if i < len(r) else '').split(':')[0]
        if src not in switch:
            refused.add(src)
        elif switch[src]:
            kept.append(r)
        else:
            dropped[src] = dropped.get(src, 0) + 1
    return kept, dropped, sorted(refused)


def append_tables(run=None, exports=EXPORTS, dest=HISTORY_DIR, keep=None, tables=None):
    """Append today's export of every history table, each cut to its own window. A table whose export is missing is
    skipped, not fatal."""
    run = run or run_date()
    out = {}
    for table in (tables or HISTORY):
        src = Path(exports) / f'{table}.csv'
        if not src.exists():
            out[table] = None
            continue
        with open(src, newline='', encoding='utf-8') as f:
            rows = list(csv.reader(f))
        if not rows:
            out[table] = None
            continue
        header, body = rows[0], rows[1:]
        if DATE_COL in header:            # gate_results and pipeline_run already carry it
            i = header.index(DATE_COL)
            header = [c for j, c in enumerate(header) if j != i]
            body = [[c for j, c in enumerate(r) if j != i] for r in body]
        if table in COURSE_ROW_TABLES:
            body, dropped, refused = course_rows(header, body)
            if dropped or refused:
                print(f'{table}: keeping {len(body)} rows; dropped {dropped or "none"} because their provider may not be '
                      f'published' + (f'; REFUSED sources with no publish decision: {refused}' if refused else ''),
                      flush=True)
                if refused:
                    print(f'::warning::{table} dropped rows from {refused}: no publish decision for those sources',
                          flush=True)
        out[table] = append_day(run, table, header, body, dest, keep or window(table))
    return out


def migrate(dest=HISTORY_DIR, contract=ROOT / 'reference' / 'model_contract.json', tables=None):
    """Widen stored history files to the columns the contract declares for their export, the same change append_day
    makes at run time, without needing a run. Used once when a column is added and the store already holds days.
    A stored file holding a column the contract does not declare is left alone and reported: that is a rename, and only
    --backfill (with RENAMES) may rebuild such a day."""
    decl = json.loads(Path(contract).read_text(encoding='utf-8'))['tables']
    out = {}
    for table in (tables or HISTORY):
        declared = (decl.get(table) or {}).get('columns')
        header, rows = read(table, dest)
        if not header or not declared:
            out[table] = None
            continue
        want = list(declared)
        if header == want:
            out[table] = 'already current'
            continue
        lost = [c for c in header if c not in want]
        if lost:
            out[table] = f'not migrated: stored columns the contract does not declare: {lost}'
            continue
        _h, rows = widen(table, header, rows, want, dest)
        write(table, want[1:], rows, dest)
        out[table] = f'widened with {", ".join(c for c in want if c not in header)}'
    return out


def size_report(dest=HISTORY_DIR):
    """[(table, run dates held, bytes on disk)] plus the total, for the retention decision."""
    out = []
    for table in HISTORY:
        p = path(table, dest)
        out.append((table, len(days(table, dest)), p.stat().st_size if p.exists() else 0))
    return out


def report(run, tables=None, dest=HISTORY_DIR):
    """Print the stored row count of one run date per table, and the same count for the newest date, so a day that
    differs is visible at a glance. Returns {table: (rows_for_run, rows_for_newest)}."""
    out = {}
    for table in (tables or HISTORY):
        n = len(read_day(table, run, dest))
        held = days(table, dest)
        newest = len(read_day(table, held[-1], dest)) if held else 0
        out[table] = (n, newest)
        print(f'{table:28s} {run}: {n:6d} rows   newest ({held[-1] if held else "-"}): {newest:6d} rows')
    return out


def backfill(repo=ROOT, exports='data/exports', dest=HISTORY_DIR, tables=None, keep=3650):
    """Rebuild history from the daily commits already in git: for every run date, the newest commit that carried it.
    Used once, to give the model the days the repository already published before this module existed."""
    log = subprocess.run(['git', 'log', '--format=%h', '--', f'{exports}/pipeline_run.csv'],
                         cwd=str(repo), capture_output=True, text=True, check=True).stdout.split()
    first_for = {}
    for sha in log:                                   # newest commit first, so the first hit for a date is the last commit that day
        raw = subprocess.run(['git', 'show', f'{sha}:{exports}/pipeline_run.csv'],
                             cwd=str(repo), capture_output=True, text=True)
        if raw.returncode:
            continue
        rows = list(csv.reader(raw.stdout.splitlines()))
        if len(rows) < 2:
            continue
        d = rows[1][rows[0].index(DATE_COL)]
        first_for.setdefault(d, sha)
    done, skipped = {}, []
    for run in sorted(first_for):
        sha = first_for[run]
        for table in (tables or HISTORY):
            raw = subprocess.run(['git', 'show', f'{sha}:{exports}/{table}.csv'],
                                 cwd=str(repo), capture_output=True, text=True)
            if raw.returncode:
                done.setdefault(table, 0)
                continue
            rows = list(csv.reader(raw.stdout.splitlines()))
            if not rows:
                continue
            header, body = rows[0], rows[1:]
            if DATE_COL in header:
                i = header.index(DATE_COL)
                header = [c for j, c in enumerate(header) if j != i]
                body = [[c for j, c in enumerate(r) if j != i] for r in body]
            got = comparable(table, header, body, ROOT / exports)
            if got is None:
                skipped.append((table, run))          # another set of columns or another rule that day: not comparable
                continue
            append_day(run, table, got[0], got[1], dest, keep)
            done[table] = done.get(table, 0) + 1
    return first_for, done, skipped


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--report' in a:
        report(a[a.index('--report') + 1])
    elif '--days' in a:
        for table, n, b in size_report():
            print(f'{table:28s} {n:3d} of {window(table):3d} run dates {b:9d} bytes')
        print(f'total {sum(b for _t, _n, b in size_report()):,} bytes; {SIZE_NOTE}')
    elif '--migrate' in a:
        for table, v in migrate().items():
            print(f'{table:28s} {v}')
    elif '--backfill' in a:
        dates, done, skipped = backfill()
        print('run dates found in git:', ', '.join(sorted(dates)))
        for table in HISTORY:
            print(f'  {table:28s} {len(days(table)):3d} run dates, {done.get(table, 0)} written from git')
        if skipped:
            print('skipped (columns or the gap rule changed since that day, so its rows are not comparable):')
            for table, run in skipped:
                print(f'  {table:28s} {run}')
    else:
        res = append_tables()
        for table, v in res.items():
            print(f'{table:28s} ' + ('no export, skipped' if v is None else f'{v[1]} rows for {run_date()}, {v[0]} run dates kept'))
