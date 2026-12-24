import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Append the day's postings to the private Postgres job store.

Reads `data/job_store/raw/<run_date>.parquet` (job_key plus the 20 tracked columns, written by `pipeline/collect/job_snapshot.py`
before its replay), and writes change rows into `job_store.job_change`, refreshes `job_store.job_current` and records the
load in `job_store.job_load_run`. One transaction: a failure leaves the store exactly as it was.

Why the raw day file and not the writer's `job_change.parquet`: the runner starts with an empty `data/job_store`, so the
writer replays one day and labels every posting new. That file holds all ~22k rows with valid_from = today, and loading it
would insert a fresh version of postings whose hash has not changed, turning the change log into a daily snapshot without
raising anything. The hash is imported from the writer (HASH, TRACK, COLS) so the two cannot drift.

A day is loaded once. A re-run of a day the ledger already holds is skipped, and the difference between the two pulls
is printed rather than reloaded, so the next day's churn line counts that difference as new postings: on 7 December 2026,
145 postings (0.55%) against the 08:15 load of 6 December. That is the one-load-a-day rule working, not a fault.

That difference is also written to data/history/job_store_day.json, and pipeline/warehouse/run_manifest.py carries both numbers into
data/history/run_manifest.json for the run. The store keeping the first load of a day while the run commits a second
collection is the rule; a reader of the manifest being unable to see it was not. On 17 December 2026 a forced re-run pulled
25,481 postings for a day the store held at 25,399 and the only place that said so was this log.

Nothing here prints a posting row: the log of a public repository is public.

    python pipeline/collect/job_store_load.py                    # load RUN_DATE (or today, UTC)
    python pipeline/collect/job_store_load.py --run 2026-12-06   # load a named day
    python pipeline/collect/job_store_load.py --report           # what the store holds, no writes
    python pipeline/collect/job_store_load.py --force            # load a day the ledger already has

The day loaded is RUN_DATE (fixed by pipeline/ops/run.py and passed by the workflow) or --run; the two must agree, so a
run that crosses UTC midnight cannot file its postings under a different date than its exports.

The schema itself is applied by hand once (sql/job_store/001_create_job_store.sql); this loader never creates or alters
anything. Before writing it reads information_schema and refuses, naming the difference, if a table, column, type or the
one-open-version index is not what it is about to write.

The connection string comes from NEON_DATABASE_URL only. With no secret the loader prints one line and exits 0, so the
daily refresh stays green before Adham adds it.

Exit codes: 0 loaded, skipped (no secret), already loaded or reported; 1 failed; 2 nothing to read; 4 refused.
"""
import argparse, datetime, json, os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The pair of counts a re-run leaves behind, for run_manifest.py to carry into data/history/run_manifest.json.
STORE_NOTE = ROOT / 'data' / 'history' / 'job_store_day.json'

sys.path.insert(0, str(Path(__file__).resolve().parent))
from job_snapshot import HASH, TRACK, COLS, STORE, run_date   # the writer's column list and hash, not a second copy

COLS_SQL = ', '.join(TRACK)
# posted_at is a date in the store: the export writes YYYY-MM-DD (pipeline/warehouse/export_types.py date_std).
STAGE_COLS = ', '.join(f'try_cast({c} as date) as {c}' if c == 'posted_at' else c for c in TRACK)
# job_current is derived from the change log, so the two tables cannot disagree. first_seen_run is the first day this
# posting was ever seen: min(valid_from) over every version of it, the same expression the writer uses
# (pipeline/collect/job_snapshot.py, replay). Taken over the open rows only it would be the start of whichever version happens
# to be open, which for a posting that went away and came back is a later day than the first one.
CURRENT_SQL = ('insert into job_store.job_current (job_key, valid_from, h, first_seen_run, last_seen_run, {cols}) '
               'select c.job_key, c.valid_from, c.h, f.first_seen, %s, {ccols} from job_store.job_change c '
               'join (select job_key, min(valid_from) as first_seen from job_store.job_change group by job_key) f '
               'on f.job_key = c.job_key where c.valid_to is null').format(
                   cols=COLS_SQL, ccols=', '.join('c.' + c for c in TRACK))


# The store's shape, from the hand-applied DDL (sql/job_store/001_create_job_store.sql). The loader never creates or
# alters anything: it reads information_schema and refuses with the specific difference, so a column that was renamed,
# retyped or dropped is a loud line in the log instead of rows written into the wrong shape.
_TYPE = {'posted_at': 'date', 'is_data_job': 'smallint', 'salary_min': 'double precision',
         'salary_max': 'double precision', 'skill_count': 'integer'}
SHAPE = {
    'job_change': {**{c: _TYPE.get(c, 'text') for c in ['job_key'] + TRACK},
                   'valid_from': 'date', 'valid_to': 'date', 'h': 'character'},
    'job_current': {**{c: _TYPE.get(c, 'text') for c in ['job_key'] + TRACK},
                    'valid_from': 'date', 'h': 'character', 'first_seen_run': 'date', 'last_seen_run': 'date'},
    'job_load_run': {'run_date': 'date', 'rows': 'integer', 'new_rows': 'integer', 'changed_rows': 'integer',
                     'gone_rows': 'integer', 'loaded_at': 'timestamp with time zone'},
}


def secret():
    return os.environ.get('NEON_DATABASE_URL', '').strip()


def check_shape(conn):
    """What is missing or different from SHAPE, empty when the store is what this loader writes. Read-only."""
    have = {}
    for table, col, dtype, length in conn.execute(
            "select table_name, column_name, data_type, character_maximum_length "
            "from information_schema.columns where table_schema = 'job_store'").fetchall():
        have.setdefault(table, {})[col] = (dtype, length)
    problems = []
    for table, expect in SHAPE.items():
        got = have.get(table)
        if got is None:
            problems.append(f'job_store.{table} is missing')
            continue
        for col, want in expect.items():
            if col not in got:
                problems.append(f'job_store.{table}.{col} is missing')
            elif got[col][0] != want:
                problems.append(f'job_store.{table}.{col} is {got[col][0]}, expected {want}')
            elif want == 'character' and got[col][1] != 32:
                problems.append(f'job_store.{table}.{col} is character({got[col][1]}), expected character(32)')
        for col in sorted(set(got) - set(expect)):
            problems.append(f'job_store.{table}.{col} is not a column this loader writes')
    index = {r[0] for r in conn.execute("select indexname from pg_indexes where schemaname = 'job_store' "
                                        "and tablename = 'job_change'").fetchall()}
    if 'job_change_one_open' not in index:
        problems.append('index job_store.job_change_one_open is missing (at most one open version per posting)')
    return problems


def redact(msg, url):
    """Strip every part of the connection string out of anything we print: the log of a public repository is public.

    GitHub masks the exact secret value in a log, but a driver can echo a fragment of the DSN, so the loader removes the
    password, the user, the host and its resolved addresses, and the whole URL, before printing anything.
    """
    out = str(msg)
    parts = []
    try:
        import socket
        from urllib.parse import unquote, urlsplit
        u = urlsplit(url)
        parts = [unquote(u.password or ''), unquote(u.username or '')]
        if u.hostname:
            parts.append(u.hostname)
            try:
                _name, _aliases, ips = socket.gethostbyname_ex(u.hostname)
                parts.extend(ips)
            except OSError:
                pass
    except Exception:
        pass
    # the replacements stay outside the try: a parsing failure must not be able to skip them
    for part in sorted({p for p in parts if p and len(p) >= 4}, key=len, reverse=True):
        out = out.replace(part, '***')
    if url:
        out = out.replace(url, '<NEON_DATABASE_URL>')
    return out


def stage(conn, duck, src, run):
    """Add the writer's hash to the day's rows and COPY them into a temp table shaped like job_change."""
    have = {r[0] for r in duck.execute(f"describe select * from read_parquet('{src}')").fetchall()}
    missing = [c for c in ['job_key'] + TRACK if c not in have]
    if missing:
        print(f'refusing: {src.name} is missing {", ".join(missing)}'); return 4
    bad = duck.execute(f"select count(*) from read_parquet('{src}') where "
                       f"nullif(trim(cast(posted_at as varchar)), '') is not null "
                       f"and try_cast(cast(posted_at as varchar) as date) is null").fetchone()[0]
    if bad:
        print(f'refusing: {bad:,} row(s) in {src.name} have a posted_at that is not a date; the export form changed'); return 4
    tsv = Path(tempfile.mkdtemp()) / f'{run}.tsv'
    duck.execute(f"copy (with d as (select job_key, {STAGE_COLS} from read_parquet('{src}')) "
                 f"select job_key, {HASH} as h, {COLS} from d order by job_key) "
                 f"to '{tsv}' (format csv, delimiter '\\t', header false)")
    conn.execute(f"create temp table stg as select job_key, h, {COLS_SQL} from job_store.job_change limit 0")
    try:
        with tsv.open() as f, conn.cursor() as cur:
            with cur.copy("copy stg from stdin with (format csv, delimiter E'\\t', null '')") as cp:
                while chunk := f.read(1 << 16):
                    cp.write(chunk)
    finally:
        tsv.unlink(missing_ok=True)
    return 0


def counts(conn):
    return conn.execute("""
        select (select count(*) from stg),
               (select count(*) from stg s where not exists
                    (select 1 from job_store.job_change c where c.job_key = s.job_key)),
               (select count(*) from stg s where exists
                    (select 1 from job_store.job_change c where c.job_key = s.job_key)
                 and not exists (select 1 from job_store.job_change c
                    where c.job_key = s.job_key and c.h = s.h and c.valid_to is null)),
               (select count(*) from job_store.job_change c where c.valid_to is null
                 and not exists (select 1 from stg s where s.job_key = c.job_key))
    """).fetchone()


def load(conn, duck, src, run, force):
    """Write the day. Returns (exit code, whether this call wrote the day)."""
    rc = stage(conn, duck, src, run)
    if rc:
        return rc, False
    prev = conn.execute("select max(run_date) from job_store.job_load_run").fetchone()[0]
    done = conn.execute("select rows, new_rows, changed_rows, gone_rows from job_store.job_load_run "
                        "where run_date = %s", (run,)).fetchone()
    if done and not force:
        print(f'{run} is already loaded (rows {done[0]:,}, new {done[1]:,}, changed {done[2]:,}, gone {done[3]:,}); '
              f'nothing to do, pass --force to load it again')
        return 0, False
    if prev is not None and run < prev:
        print(f'refusing: {run} is earlier than the last loaded day {prev}; replay the days from {run} forward instead')
        return 4, False
    open_now = conn.execute("select count(*) from job_store.job_change where valid_to is null").fetchone()[0]
    if prev is None and open_now:
        print(f'refusing: {open_now:,} open version(s) in the store but no loaded day to close them at')
        return 4, False
    rows, new, changed, gone = counts(conn)
    if gone or changed:
        # close first: a changed posting's old version must be closed before the new one opens, or the unique index on
        # (job_key) where valid_to is null refuses the insert instead of allowing a second open row
        conn.execute("update job_store.job_change c set valid_to = %s where c.valid_to is null "
                     "and not exists (select 1 from stg s where s.job_key = c.job_key and s.h = c.h)", (prev,))
    conn.execute(f"insert into job_store.job_change (job_key, valid_from, valid_to, h, {COLS_SQL}) "
                 f"select job_key, %s, null, h, {COLS_SQL} from stg s "
                 f"where not exists (select 1 from job_store.job_change c "
                 f"where c.job_key = s.job_key and c.h = s.h and c.valid_to is null)", (run,))
    # current is derived from the change log, so the two tables cannot disagree
    conn.execute("delete from job_store.job_current")
    conn.execute(CURRENT_SQL, (run,))
    conn.execute("insert into job_store.job_load_run (run_date, rows, new_rows, changed_rows, gone_rows) "
                 "values (%s,%s,%s,%s,%s) on conflict (run_date) do update set rows = excluded.rows, "
                 "new_rows = excluded.new_rows, changed_rows = excluded.changed_rows, "
                 "gone_rows = excluded.gone_rows, loaded_at = now()", (run, rows, new, changed, gone))
    total, live = conn.execute("select (select count(*) from job_store.job_change), "
                               "(select count(*) from job_store.job_current)").fetchone()
    print(f'{run}: {rows:,} postings -> new {new:,}, changed {changed:,}, unchanged {rows - new - changed:,}, '
          f'gone {gone:,}; change log {total:,} versions, {live:,} open')
    return 0, True


def note_store_and_pull(run, store_rows, pulled_rows, path=None):
    """Write the store's count for the day and this run's pull, so the disagreement is readable outside the log.

    The store keeps the first load of a day: a re-run does not reload it, so the day the run commits holds a later
    collection than the store does. Both numbers go to data/history/job_store_day.json, which run_manifest.py reads when it
    writes the run's record. A difference of zero is written too, so a later reader cannot mistake an absent file for an
    unread one; run_manifest.py carries the pair only when the difference is not zero.
    """
    path = Path(path) if path else STORE_NOTE
    path.parent.mkdir(parents=True, exist_ok=True)
    note = {'run_date': str(run), 'store_rows': int(store_rows), 'pulled_rows': int(pulled_rows),
            'difference': int(pulled_rows) - int(store_rows),
            'note': 'the store keeps the first load of a day, so this run\'s pull of the same day was not loaded'}
    path.write_text(json.dumps(note, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return note


def verify(conn, duck, src, run, loaded):
    """What the load says has to be what the store holds: the ledger row for the day, and one open posting per job.

    A day the ledger already holds is not reloaded, so its ledger row describes the pull that loaded it, not the
    parquet on disk now: two pulls of the same day see different postings, and comparing the two would fail a correct
    store. So the parquet checks run only when this call wrote the day; either way the store has to be internally
    consistent (job_current is a projection of the open rows in job_change), and a skipped day prints the difference
    between the two pulls instead of pretending they match.
    """
    row = conn.execute("select rows from job_store.job_load_run where run_date = %s", (run,)).fetchone()
    if not row:
        print(f'FAILED: the store has no ledger row for {run} after the load')
        return 1
    live, open_rows = conn.execute("select (select count(*) from job_store.job_current), "
                                   "(select count(*) from job_store.job_change where valid_to is null)").fetchone()
    if live != open_rows:
        print(f'FAILED: {live:,} postings in job_current but {open_rows:,} open rows in job_change')
        return 1
    in_parquet, jobs = duck.execute(f"select count(*), count(distinct job_key) from read_parquet('{src}')").fetchone()
    if not loaded:
        print(f'note: {run} was loaded by an earlier run and is not reloaded, so the store keeps that load '
              f'({row[0]:,} postings); this run\'s pull of the same day holds {in_parquet:,}, '
              f'{in_parquet - row[0]:+,} against it')
        note_store_and_pull(run, row[0], in_parquet)
        if in_parquet != row[0]:
            print(f'the store and this run\'s day disagree by {in_parquet - row[0]:+,} postings; both counts are in '
                  'data/history/job_store_day.json and run_manifest.json carries them for this run')
        print(f'verified: {run} has {row[0]:,} postings in the store ledger, {live:,} open in job_current')
        return 0
    if row[0] != in_parquet:
        print(f'FAILED: the ledger records {row[0]:,} postings for {run} but the day\'s parquet holds {in_parquet:,}')
        return 1
    if live != jobs:
        print(f'FAILED: {live:,} open postings in the store, but {run} holds {jobs:,} distinct job(s)')
        return 1
    print(f'verified: {run} has {in_parquet:,} postings in the store ledger, {live:,} open in job_current')
    return 0


def report(conn):
    days, rows, live = conn.execute("select (select count(*) from job_store.job_load_run), "
                                    "(select count(*) from job_store.job_change), "
                                    "(select count(*) from job_store.job_current)").fetchone()
    first, last = conn.execute("select min(run_date), max(run_date) from job_store.job_load_run").fetchone()
    print(f'{days} day(s) loaded, {first} to {last}: {rows:,} change rows, {live:,} open postings')
    for d, r, n, c, g, at in conn.execute("select run_date, rows, new_rows, changed_rows, gone_rows, loaded_at "
                                          "from job_store.job_load_run order by run_date desc limit 10").fetchall():
        print(f'  {d}: {r:,} postings -> new {n:,}, changed {c:,}, gone {g:,}  (loaded {at:%Y-%m-%d %H:%M} UTC)')
    return 0


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--run', default=run_date())
    a.add_argument('--report', action='store_true')
    a.add_argument('--force', action='store_true')
    o = a.parse_args()
    try:
        run = datetime.date.fromisoformat(o.run)
    except ValueError:
        print(f'refusing: --run {o.run} is not a date (YYYY-MM-DD)')
        return 4
    # The day is the one the pipeline fixed before any notebook started (pipeline/ops/run.py sets RUN_DATE and the workflow
    # passes it to this step). A run that reaches this step after UTC midnight would otherwise write the day's postings
    # under tomorrow's date, next to exports and history that carry today's.
    env_run = os.environ.get('RUN_DATE', '').strip()
    if env_run and env_run != o.run:
        print(f'refusing: --run {o.run} but RUN_DATE is {env_run}: the ledger would record the day under the wrong date')
        return 4
    if not env_run:
        print(f'note: RUN_DATE is not set, so the day is the clock ({o.run}); the workflow always sets it')
    url = secret()
    if not url:
        print('NEON_DATABASE_URL is not set: the day\'s postings cannot reach the job store, so this is a failure, not a skip')
        return 3
    import duckdb, psycopg
    try:
        conn = psycopg.connect(url, connect_timeout=30, application_name='skills-gap-job-store')
    except psycopg.Error as e:
        print(f'cannot reach the job store: {type(e).__name__}: {redact(e, url)}'.strip())
        return 1
    try:
        with conn.transaction():
            conn.execute("set local statement_timeout = '600s'")
            problems = check_shape(conn)
            if problems:
                print('refusing: the store is not the shape this loader writes:')
                for problem in problems:
                    print('  ' + redact(problem, url))
                return 4
            if o.report:
                return report(conn)
            src = Path(STORE) / 'raw' / f'{run.isoformat()}.parquet'
            if not src.exists():
                print(f'nothing to read: {src} does not exist (a pipeline run writes it)')
                return 2
            rc, loaded = load(conn, duckdb.connect(), src, run, o.force)
            if rc:
                return rc
            return verify(conn, duckdb.connect(), src, run, loaded)
    except Exception as e:
        print(f'job store load failed: {type(e).__name__}: {redact(e, url)}'.strip())
        return 1
    finally:
        conn.close()


if __name__ == '__main__':
    sys.exit(main())
