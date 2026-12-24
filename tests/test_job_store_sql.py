"""Tests for pipeline/collect/job_store_load.py: the job_current rebuild, and the connection string never reaching a log.
No Postgres, no network: the loader's own SQL is run against SQLite, and redact() is called with a local host.
Run: python tests/test_job_store_sql.py"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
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
    """RUN_DATE is the pipeline's day: --run may not contradict it, and with no secret the loader fails (exit 3) rather
    than reporting a load that did not happen."""
    import os
    argv, env = sys.argv, dict(os.environ)
    try:
        os.environ.pop('NEON_DATABASE_URL', None)
        os.environ['RUN_DATE'] = '2026-12-07'
        sys.argv = ['job_store_load.py', '--run', '2026-12-06']
        assert jl.main() == 4
        sys.argv = ['job_store_load.py']       # the default day is RUN_DATE itself, so this one agrees
        assert jl.main() == 3                  # and still no secret, so still a failure
    finally:
        sys.argv = argv
        os.environ.clear(); os.environ.update(env)


class FakeStore:
    """The two catalogue queries check_shape makes, answered from a description of the store."""

    def __init__(self, cols, indexes=('job_change_one_open',)):
        self.cols = cols                     # [(table, column, data_type, character_maximum_length)]
        self.indexes = indexes
        self._last = 'columns'

    def execute(self, sql, params=None):
        self._last = 'columns' if 'information_schema' in sql else 'indexes'
        return self

    def fetchall(self):
        return self.cols if self._last == 'columns' else [(i,) for i in self.indexes]


def shape_rows():
    return [(t, c, dt, 32 if dt == 'character' else None) for t, cols in jl.SHAPE.items() for c, dt in cols.items()]


def test_shape_matches_the_ddl():
    assert jl.check_shape(FakeStore(shape_rows())) == []


def test_shape_column_counts_match_the_ddl():
    """The hand-applied DDL has 24, 25 and 6 columns: the loader must expect exactly what it writes."""
    assert (len(jl.SHAPE['job_change']), len(jl.SHAPE['job_current']), len(jl.SHAPE['job_load_run'])) == (24, 25, 6)


def test_shape_names_a_dropped_column():
    rows = [r for r in shape_rows() if not (r[0] == 'job_change' and r[1] == 'h')]
    problems = jl.check_shape(FakeStore(rows))
    assert any('job_change.h is missing' in x for x in problems), problems


def test_shape_names_a_retyped_column():
    rows = [(t, c, 'text' if (t, c) == ('job_change', 'posted_at') else dt, ln) for t, c, dt, ln in shape_rows()]
    problems = jl.check_shape(FakeStore(rows))
    assert any('job_change.posted_at is text, expected date' in x for x in problems), problems


def test_shape_names_a_missing_table():
    rows = [r for r in shape_rows() if r[0] != 'job_load_run']
    problems = jl.check_shape(FakeStore(rows))
    assert any('job_load_run is missing' in x for x in problems), problems


def test_shape_names_a_missing_index_and_an_extra_column():
    problems = jl.check_shape(FakeStore(shape_rows() + [('job_change', 'mystery', 'text', None)], ()))
    assert any('job_change_one_open is missing' in x for x in problems), problems
    assert any('job_change.mystery is not a column' in x for x in problems), problems


class FakeLedger:
    """The two queries verify() makes: the day's ledger row, then job_current against the open rows in job_change."""

    def __init__(self, rows, live, open_rows=None):
        self.rows, self.live, self._last = rows, live, 'ledger'
        self.open_rows = live if open_rows is None else open_rows

    def execute(self, sql, params=None):
        self._last = 'ledger' if 'job_load_run' in sql else 'current'
        return self

    def fetchone(self):
        if self._last == 'ledger':
            return None if self.rows is None else (self.rows,)
        return (self.live, self.open_rows)


class FakeParquet:
    """count(*) and count(distinct job_key) of the day's parquet."""

    def __init__(self, n, jobs):
        self.v = (n, jobs)

    def execute(self, sql):
        return self

    def fetchone(self):
        return self.v


def test_verify_accepts_a_load_that_landed():
    import datetime
    run = datetime.date(2026, 12, 6)
    assert jl.verify(FakeLedger(24129, 24129), FakeParquet(24129, 24129), 'x.parquet', run, True) == 0


def test_verify_fails_when_the_ledger_disagrees_with_the_parquet():
    import datetime
    run = datetime.date(2026, 12, 6)
    assert jl.verify(FakeLedger(23911, 23911), FakeParquet(24129, 24129), 'x.parquet', run, True) == 1


def test_verify_fails_when_the_store_holds_a_different_number_of_open_postings():
    import datetime
    run = datetime.date(2026, 12, 6)
    assert jl.verify(FakeLedger(24129, 20000), FakeParquet(24129, 24129), 'x.parquet', run, True) == 1


def test_verify_fails_when_the_day_never_reached_the_ledger():
    import datetime
    run = datetime.date(2026, 12, 6)
    assert jl.verify(FakeLedger(None, 0), FakeParquet(24129, 24129), 'x.parquet', run, True) == 1


def test_verify_fails_when_job_current_is_not_a_projection_of_the_open_rows():
    """The store's own consistency is checked whether or not this run wrote the day."""
    import datetime
    run = datetime.date(2026, 12, 6)
    assert jl.verify(FakeLedger(24129, 24129, open_rows=24000), FakeParquet(24129, 24129), 'x.parquet', run, True) == 1


def test_verify_accepts_a_day_an_earlier_run_already_loaded():
    """A second pull of the same day holds different postings; the store keeps the first load, and saying so is not a
    failure. This is the state a forced re-run of a day reaches: the ledger row and the parquet on disk cannot agree."""
    import contextlib, datetime, io
    run = datetime.date(2026, 12, 6)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = jl.verify(FakeLedger(25981, 25981), FakeParquet(26126, 26126), 'x.parquet', run, False)
    text = out.getvalue()
    assert rc == 0, text
    assert 'loaded by an earlier run' in text and '25,981' in text and '26,126' in text, text
    assert '+145' in text, text
    assert 'verified' in text, text


if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1
    print(n, 'tests passed')
