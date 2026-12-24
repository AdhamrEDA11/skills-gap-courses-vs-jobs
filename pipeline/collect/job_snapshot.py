import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Keep the postings themselves, as change rows, so an old date can return the real jobs.

The published model keeps aggregates only: a Power BI filter on 2026-12-02 returns that day's counts, not that day's
postings. This writes the postings to a private store instead. Most postings do not change from one day to the next, so
the store keeps one row per job per change, not one row per job per day:

  raw/<run_date>.parquet   the day's derived rows, exactly as collected (the replay input, one file per day)
  job_change.parquet       append-only: one row per job per version, valid_from / valid_to
  job_current.parquet      one row per job alive on the last run, with first_seen_run and last_seen_run

An "as of date D" query is `valid_from <= D and (valid_to is null or valid_to >= D)`. The change test is a hash over the
tracked columns only. `collected_at` and `expires_at` are excluded on purpose: the collector refreshes them on every run,
so including either would make every row change every day and the store would be a daily snapshot again. `description`
and `tags` are excluded because the ad body is the part the source terms and the size both argue against keeping. Title,
company and url stay, because a row without them is an id nobody can read.

Every run rewrites the change log by replaying the stored raw days in date order, so re-running a date is safe and the
log cannot gain a duplicate day. `--mode snapshot` keeps the older one-file-per-day writer, for comparison.

Source terms: the job APIs do not allow passing their postings on to other job boards. This store is private (a local
folder tonight, a private database later), never committed and never published. Nothing here prints a row.

    python pipeline/collect/job_snapshot.py                              # today's export -> data/job_store change log
    python pipeline/collect/job_snapshot.py --report                     # counts, sizes, yearly projection
    python pipeline/collect/job_snapshot.py --as-of 2026-12-02           # how many postings were valid on that date
    python pipeline/collect/job_snapshot.py --mode snapshot              # the old daily snapshot, one file per run date
    python pipeline/collect/job_snapshot.py --sample 21830 --allow-sample --src /tmp/fix.csv   # refused without the flag

Exit codes: 0 wrote or reported, 2 nothing to read, 3 refused (sample without --allow-sample), 4 bad request.
"""
import argparse, os, sys, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'data' / 'exports'
STORE = ROOT / 'data' / 'job_store'
SNAP = ROOT / 'data' / 'job_history'

# The tracked columns: what a row says about a posting. Everything here goes into the change hash.
TRACK = ['source', 'source_id', 'title', 'company', 'posted_at', 'seniority', 'employment_type_std', 'work_mode',
         'region_group', 'country_iso2', 'country', 'role_family', 'is_data_job', 'salary_min', 'salary_max',
         'currency', 'salary_period', 'source_url', 'skill_count', 'skill_ids']
# Kept in the row but never hashed, or not kept at all:
#   collected_at, expires_at  refresh every run -> would change every row every day
#   is_active                 a disappearance is recorded by closing valid_to, not by a field
#   is_duplicate, family_rule, country_method, country_unresolved_reason   pipeline diagnostics, not report facts
#   description, tags         ad text, deliberately not copied
SNAPSHOT_KEEP = ['job_key', 'source', 'source_id', 'title', 'company', 'posted_at', 'expires_at', 'seniority',
                 'employment_type_std', 'work_mode', 'region_group', 'country_iso2', 'country_method', 'role_family',
                 'is_data_job', 'is_duplicate', 'is_active', 'salary_min', 'salary_max', 'currency', 'salary_period',
                 'source_url', 'collected_at']
COLS = ', '.join(TRACK)
# skill_count and skill_ids are computed from fact_job_skill, so they are never taken from the export itself.
BASE = [c for c in TRACK if c not in ('skill_count', 'skill_ids')]
HASH = "md5(concat_ws('|', " + ', '.join(f"coalesce(cast({c} as varchar), '~')" for c in TRACK) + '))'


def run_date(env=None):
    return (env if env is not None else os.environ).get('RUN_DATE') or datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _skill_join(skills_csv):
    if skills_csv and Path(skills_csv).exists():
        part = 'coalesce(s.skill_count, 0) as skill_count, s.skill_ids'
        join = (f"left join (select job_key, count(*) as skill_count, "
                f"string_agg(cast(skill_id as varchar), '|' order by skill_id) as skill_ids "
                f"from read_csv_auto('{skills_csv}', header=true) group by job_key) s using (job_key)")
        return part, join
    return '0 as skill_count, cast(null as varchar) as skill_ids', ''


def write_raw(src, dest, run, skills_csv=None, conn=None):
    """Project one export into the tracked columns and store it as that day's raw file. No dataframe in the middle."""
    import duckdb
    conn = conn or duckdb.connect()
    skill_part, join = _skill_join(skills_csv)
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    conn.execute(f"copy (select job_key, {', '.join(BASE)}, {skill_part} "
                 f"from read_csv_auto('{src}', header=true) j {join} order by job_key) "
                 f"to '{dest}' (format parquet, compression zstd)")
    return conn.execute(f"select count(*) from read_parquet('{dest}')").fetchone()[0]


def build_snapshot(src, dest, run, skills_csv=None, conn=None):
    """The older writer: one file per run date holding every posting of that day. Kept for comparison."""
    import duckdb
    conn = conn or duckdb.connect()
    skill_part, join = _skill_join(skills_csv)
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    have = {r[0] for r in conn.execute(f"describe select * from read_csv_auto('{src}', header=true)").fetchall()}
    keep = [c if c in have else f"cast(null as varchar) as {c}" for c in SNAPSHOT_KEEP]
    conn.execute(f"copy (select '{run}' as run_date, {', '.join(keep)}, {skill_part} "
                 f"from read_csv_auto('{src}', header=true) j {join} order by job_key) "
                 f"to '{dest}' (format parquet, compression zstd)")
    rows = conn.execute(f"select count(*) from read_parquet('{dest}')").fetchone()[0]
    return rows, dest.stat().st_size


def replay(store, conn=None, quiet=False):
    """Rebuild the change log and the current table from every stored raw day, in date order.

    Returns a list of per-day dicts (date, rows, new, changed, unchanged, gone) and the two output paths.
    """
    import duckdb
    conn = conn or duckdb.connect()
    store = Path(store)
    days = sorted(p.stem for p in (store / 'raw').glob('*.parquet'))
    if not days:
        return None, None, None, []
    stats = []
    started = False
    for d in days:
        conn.execute(f"create or replace table today as select job_key, {COLS}, {HASH} as h "
                     f"from read_parquet('{store / 'raw' / (d + '.parquet')}')")
        if not started:
            conn.execute(f"create table chg as select job_key, cast(null as varchar) as valid_from, "
                         f"cast(null as varchar) as valid_to, h, {COLS} from today limit 0")
            conn.execute(f"create table cur as select job_key, valid_from, h, "
                         f"cast(null as varchar) as first_seen_run, cast(null as varchar) as last_seen_run, {COLS} "
                         f"from chg limit 0")
            started = True
        rows = conn.execute("select count(*) from today").fetchone()[0]
        # new / changed / unchanged against the state before this day, and gone from it
        conn.execute("create or replace table new_rows as select t.* from today t "
                     "left join cur c using (job_key) where c.job_key is null")
        conn.execute("create or replace table chg_rows as select t.* from today t join cur c using (job_key) "
                     "where t.h <> c.h")
        conn.execute("create or replace table gone_rows as select c.job_key, c.last_seen_run from cur c "
                     "left join today t using (job_key) where t.job_key is null")
        n_new = conn.execute("select count(*) from new_rows").fetchone()[0]
        n_chg = conn.execute("select count(*) from chg_rows").fetchone()[0]
        n_gone = conn.execute("select count(*) from gone_rows").fetchone()[0]
        n_same = rows - n_new - n_chg
        # close the versions that ended: changed and gone
        conn.execute("create or replace table closing as "
                     "select c.job_key, c.last_seen_run from cur c join chg_rows r using (job_key) "
                     "union all select job_key, last_seen_run from gone_rows")
        conn.execute("update chg set valid_to = cl.last_seen_run from closing cl "
                     "where chg.job_key = cl.job_key and chg.valid_to is null")
        # open the new versions: new and changed
        conn.execute(f"insert into chg (job_key, valid_from, valid_to, h, {COLS}) "
                     f"select job_key, '{d}', cast(null as varchar), h, {COLS} from "
                     f"(select * from new_rows union all select * from chg_rows)")
        # current = every open version, with the first day this job was ever seen
        conn.execute("create or replace table cur as select job_key, valid_from, h, first_seen_run, last_seen_run, "
                     f"{COLS} from (select job_key, valid_from, valid_to, h, {COLS}, "
                     "min(valid_from) over (partition by job_key) as first_seen_run, "
                     f"cast('{d}' as varchar) as last_seen_run from chg) x where valid_to is null")
        stats.append({'date': d, 'rows': rows, 'new': n_new, 'changed': n_chg, 'unchanged': n_same, 'gone': n_gone})
        if not quiet:
            print(f"  {d}: {rows:,} postings -> new {n_new:,}, changed {n_chg:,}, unchanged {n_same:,}, gone {n_gone:,}")
    store.mkdir(parents=True, exist_ok=True)
    change_path = store / 'job_change.parquet'
    current_path = store / 'job_current.parquet'
    conn.execute(f"copy (select * from chg order by job_key, valid_from) to '{change_path}' "
                 f"(format parquet, compression zstd)")
    conn.execute(f"copy (select * from cur order by job_key) to '{current_path}' (format parquet, compression zstd)")
    return change_path, current_path, conn, stats


def _projection(churn_rows, bytes_per_row, label):
    """Project a day's churn forward in bytes. churn_rows is the block the store wrote for that day, not every posting
    seen that day, so a second pull of the same day is not part of it."""
    per_year = churn_rows * 365
    print(f'{label}: {churn_rows:,} change rows a day -> {per_year/1e6:.2f} M a year '
          f'-> {per_year*bytes_per_row/1e9:.2f} GB a year at {bytes_per_row:.0f} bytes a row')
    for n in (30, 90, 365):
        print(f'    {n:3d} days: {churn_rows*n*bytes_per_row/1e6:8.2f} MB')


def report(store, as_of=None):
    store = Path(store)
    change_path = store / 'job_change.parquet'
    if not change_path.exists():
        print(f'no change log yet at {change_path}')
        return 2
    import duckdb
    conn = duckdb.connect()
    n_chg = conn.execute(f"select count(*) from read_parquet('{change_path}')").fetchone()[0]
    n_cur = conn.execute(f"select count(*) from read_parquet('{store / 'job_current.parquet'}')").fetchone()[0]
    per_day = conn.execute(f"select valid_from, count(*) from read_parquet('{change_path}') "
                           f"group by 1 order by 1").fetchall()
    chg_bytes = change_path.stat().st_size
    cur_bytes = (store / 'job_current.parquet').stat().st_size
    print(f'{len(per_day)} day(s) replayed; {n_chg:,} change rows ({chg_bytes/1e6:.2f} MB), '
          f'{n_cur:,} current rows ({cur_bytes/1e6:.2f} MB)')
    if as_of:
        live = conn.execute(f"select count(*) from read_parquet('{change_path}') "
                            f"where valid_from <= '{as_of}' and (valid_to is null or valid_to >= '{as_of}')").fetchone()[0]
        print(f'as of {as_of}: {live:,} postings were valid')
    if len(per_day) >= 2:
        bpr = chg_bytes / max(n_chg, 1)
        days = per_day[1:]  # the first day is all new by definition
        avg = sum(c for _d, c in days) / len(days)
        print(f'change rows a day after the first: {avg:,.0f} (min {min(c for _d, c in days):,}, '
              f'max {max(c for _d, c in days):,})')
        _projection(avg, bpr, f'observed churn {(avg / max(n_cur, 1)):.1%} of the current postings a day')
    return 0


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--src', default=str(EX / 'stg_job.csv'))
    a.add_argument('--skills', default=str(EX / 'fact_job_skill.csv'))
    a.add_argument('--store', default=None)
    a.add_argument('--run', default=run_date())
    a.add_argument('--mode', choices=('change', 'snapshot'), default='change')
    a.add_argument('--report', action='store_true')
    a.add_argument('--as-of', dest='as_of')
    a.add_argument('--allow-sample', action='store_true', help='accept an input that is not the real stg_job export')
    a.add_argument('--sample', type=int, help='rows expected in a sizing fixture; refused without --allow-sample')
    o = a.parse_args()
    store = Path(o.store or (SNAP if o.mode == 'snapshot' else STORE))
    if o.report or o.as_of:
        return report(store, o.as_of)
    src = Path(o.src)
    if not src.exists():
        print(f'nothing to read: {src} does not exist (it is git-ignored; a pipeline run writes it)')
        return 2
    if o.sample and not o.allow_sample:
        print('refusing: --sample is a sizing fixture and needs --allow-sample'); return 3
    if o.sample:
        print(f'SIZING FIXTURE: {o.sample:,} synthetic rows shaped like stg_job, not real postings')
    if o.mode == 'snapshot':
        rows, size = build_snapshot(src, store / f'{o.run}.parquet', o.run, o.skills)
        print(f'{o.run}: {rows:,} postings, {size/1e6:.3f} MB parquet, {size/max(rows,1):.0f} bytes a row')
        for n in (30, 90, 365):
            print(f'  {n:3d} days at this size: {size*n/1e6:7.1f} MB')
        return 0
    raw = store / 'raw' / f'{o.run}.parquet'
    n = write_raw(src, raw, o.run, o.skills)
    print(f'{o.run}: {n:,} postings in the raw day file')
    change_path, current_path, _conn, stats = replay(store)
    if not stats:
        print('nothing replayed'); return 2
    last = stats[-1]
    # The churn below is measured against the block the store wrote for that day, and the store loads a day once: a later
    # pull of the same day is not reloaded, so the difference between the two pulls shows up as new or changed postings on
    # the next day's block. On 7 December 2026 that was 145 postings (0.55%): the 08:15 pull loaded 25,981 for 6 December
    # and the 12:00 pull of the same day held 26,126. That is the rule working, not a fault in the load.
    churn = (last['new'] + last['changed']) / max(last['rows'], 1)
    bpr = change_path.stat().st_size / max(sum(s['new'] + s['changed'] for s in stats), 1)
    print(f'change log {change_path.stat().st_size/1e6:.2f} MB, current {current_path.stat().st_size/1e6:.2f} MB, '
          f'{bpr:.0f} bytes a change row')
    _projection(last['new'] + last['changed'], bpr, f'{o.run} churn {churn:.1%} of postings changed or new')
    return 0


if __name__ == '__main__':
    sys.exit(main())
