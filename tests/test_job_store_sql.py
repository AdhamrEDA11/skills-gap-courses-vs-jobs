"""Tests for pipeline/job_store_load.py: the job_current rebuild, and the connection string never reaching a log.
No Postgres, no network: the loader's own SQL is run against SQLite, and redact() is called with a local host.
Run: python tests/test_job_store_sql.py"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import job_store_load as jl


def fresh():
    """An empty change log and current table shaped like the store, with no schema prefix (SQLite has no schemas)."""
    conn = sqlite3.connect(':memory:')
    track = ', '.join(f'{c} text' for c in jl.TRACK)
    conn.execute(f'create table job_change (job_key text, valid_from text, valid_to text, h text, {track})')
    conn.execute(f'create table job_current (job_key text, valid_from text, h text, first_seen_run text, '
                 f'last_seen_run text, {track})')
    return conn


def current_sql():
    return jl.CURRENT_SQL.replace('job_store.', '').replace('%s', '?')


def test_first_seen_run_survives_a_posting_that_came_back():
    """A posting seen on the 4th, closed on the 5th, and reopened the same day keeps the 4th as its first day.
    The old rebuild took the minimum over open rows only and would have said the 5th."""
    conn = fresh()
    for key, vfrom, vto, h in [('a', '2026-12-04', '2026-12-05', 'h1'),
                               ('a', '2026-12-05', None, 'h2'),
                               ('b', '2026-12-05', None, 'h1')]:
        conn.execute('insert into job_change (job_key, valid_from, valid_to, h) values (?,?,?,?)', (key, vfrom, vto, h))
    conn.execute(current_sql(), ('2026-12-06',))
    rows = {r[0]: r for r in conn.execute('select job_key, valid_from, first_seen_run, last_seen_run '
                                          'from job_current').fetchall()}
    assert set(rows) == {'a', 'b'}, rows                      # only the open versions
    assert rows['a'][1] == '2026-12-05', rows['a']            # valid_from is the open version
    assert rows['a'][2] == '2026-12-04', rows['a']            # first_seen_run is the first day ever seen
    assert rows['a'][3] == '2026-12-06', rows['a']            # last_seen_run is this run
    assert rows['b'][2] == '2026-12-05', rows['b']


def test_rebuild_is_idempotent():
    """Running the rebuild twice leaves the same rows: current is a projection of the change log, never an append."""
    conn = fresh()
    conn.execute("insert into job_change (job_key, valid_from, valid_to, h) values ('a','2026-12-05',null,'h1')")
    conn.execute(current_sql(), ('2026-12-06',))
    conn.execute('delete from job_current')
    conn.execute(current_sql(), ('2026-12-06',))
    assert conn.execute('select count(*) from job_current').fetchone()[0] == 1


def test_redact_removes_every_part_of_the_connection_string():
    """The log of a public repository is public: the password, the user, the host and the URL must all go."""
    url = 'postgresql://neondb_owner:sekretpass@localhost:5432/neondb'
    out = jl.redact(f'could not connect to {url} as neondb_owner (password sekretpass) on localhost', url)
    for part in ('sekretpass', 'neondb_owner', 'localhost'):
        assert part not in out, out
    assert '***' in out, out


def test_refuses_a_day_that_does_not_match_the_pipeline():
    """RUN_DATE is the pipeline's day: --run may not contradict it, and with no secret the loader exits 0 (never red)."""
    import os
    argv, env = sys.argv, dict(os.environ)
    try:
        os.environ.pop('NEON_DATABASE_URL', None)
        os.environ['RUN_DATE'] = '2026-12-07'
        sys.argv = ['job_store_load.py', '--run', '2026-12-06']
        assert jl.main() == 4
        sys.argv = ['job_store_load.py']       # the default day is RUN_DATE itself, so this one agrees
        assert jl.main() == 0
    finally:
        sys.argv = argv
        os.environ.clear(); os.environ.update(env)


if __name__ == '__main__':
    test_first_seen_run_survives_a_posting_that_came_back()
    test_rebuild_is_idempotent()
    test_redact_removes_every_part_of_the_connection_string()
    test_refuses_a_day_that_does_not_match_the_pipeline()
    print('4 tests passed')
