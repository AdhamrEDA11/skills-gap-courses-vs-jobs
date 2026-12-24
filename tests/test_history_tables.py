"""Tests for pipeline/warehouse/history_tables.py: a column an export gains is added to the stored blocks as null and written down,
and a column an export loses or renames still fails the run. No warehouse needed. Run: python tests/test_history_tables.py"""
import sys, csv, json, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history_tables as h

SIX = ['run_date', 'source', 'requests', 'records_raw', 'records_clean', 'status']
SEVEN = ['run_date', 'run_ts', 'source', 'requests', 'records_raw', 'records_clean', 'status']
TWO_DAYS = [['2026-12-02', 'arbeitnow', '0', '0', '4971', 'error'],
            ['2026-12-03', 'arbeitnow', '30', '6376', '4971', 'ok']]
TS = '2026-12-06T09:14:02Z'


def store(header, rows, table='pipeline_run'):
    """A temporary history directory holding one file."""
    d = Path(tempfile.mkdtemp())
    with open(d / f'{table}.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    return d


def rows_of(d, table='pipeline_run'):
    with open(d / f'{table}.csv', newline='') as f:
        return list(csv.reader(f))


def note(d):
    p = d / h.CHANGES
    return p.read_text().splitlines() if p.exists() else []


def test_a_gained_column_is_null_on_the_stored_days():
    d = store(SIX, TWO_DAYS)
    kept, n = h.append_day('2026-12-06', 'pipeline_run',
                           [c for c in SEVEN if c != 'run_date'],
                           [[TS, 'arbeitnow', '30', '6376', '4971', 'ok']],
                           d)
    rows = rows_of(d)
    assert rows[0] == SEVEN, rows[0]
    old = [r for r in rows[1:] if r[0] in ('2026-12-02', '2026-12-03')]
    assert len(old) == 2 and all(r[1] == '' for r in old), old          # null, not computed
    assert [r[2] for r in old] == ['arbeitnow', 'arbeitnow']             # the other values keep their meaning
    new = [r for r in rows[1:] if r[0] == '2026-12-06']
    assert len(new) == 1 and new[0][1] == TS, new
    assert kept == 3 and n == 1


def test_the_null_days_are_written_down_once():
    d = store(SIX, TWO_DAYS)
    header = [c for c in SEVEN if c != 'run_date']
    h.append_day('2026-12-06', 'pipeline_run', header, [[TS, 'arbeitnow', '30', '6376', '4971', 'ok']], d)
    text = note(d)
    rows = [l for l in text if l.startswith('| 20')]
    assert len(rows) == 1, rows
    assert '| pipeline_run | run_ts |' in rows[0]
    assert '2: 2026-12-02, 2026-12-03' in rows[0], rows[0]
    assert 'null rather than computed' in rows[0]
    # the same change recorded twice is still one row: the note is keyed by table and column
    h.note_change('pipeline_run', ['run_ts'], ['2026-12-02', '2026-12-03'], d)
    assert len([l for l in note(d) if l.startswith('| 20')]) == 1


def test_no_note_when_the_columns_match():
    d = store(SEVEN, [['2026-12-02', '', 'arbeitnow', '0', '0', '4971', 'error']])
    h.append_day('2026-12-06', 'pipeline_run', [c for c in SEVEN if c != 'run_date'],
                 [[TS, 'arbeitnow', '30', '6376', '4971', 'ok']], d)
    assert note(d) == []


def test_a_dropped_column_still_fails_the_run():
    d = store(SEVEN, [['2026-12-02', TS, 'arbeitnow', '0', '0', '4971', 'error']])
    try:
        h.append_day('2026-12-06', 'pipeline_run', [c for c in SIX if c != 'run_date'],
                     [['arbeitnow', '30', '6376', '4971', 'ok']], d)
    except ValueError as e:
        assert 'the export has columns' in str(e) and 'the stored blocks have' in str(e), str(e)
        assert 'not comparable' in str(e), str(e)
        assert 'Delete data/history/pipeline_run.csv to restart it' in str(e)
    else:
        raise AssertionError('a dropped column was accepted')
    assert rows_of(d)[0] == SEVEN          # nothing written


def test_a_rename_still_fails_the_run():
    d = store(['run_date', 'all_jobs', 'jobs'], [['2026-12-02', '10', '9']], 'mart_skill_gap')
    try:
        h.append_day('2026-12-06', 'mart_skill_gap', ['denominator_jobs', 'jobs'], [['10', '9']], d)
    except ValueError as e:
        assert 'removed or renamed' in str(e)
    else:
        raise AssertionError('a rename was accepted as a widening')
    assert note(d) == []


def test_a_reorder_is_not_a_schema_change():
    d = store(['run_date', 'source', 'status'], [['2026-12-02', 'arbeitnow', 'error']])
    h.append_day('2026-12-06', 'pipeline_run', ['status', 'source'], [['ok', 'arbeitnow']], d)
    rows = rows_of(d)
    assert rows[0] == ['run_date', 'status', 'source'], rows[0]
    assert rows[1] == ['2026-12-02', 'error', 'arbeitnow'], rows[1]   # follows the column name, not the position
    assert note(d) == []


def test_migrate_widens_to_the_contract():
    d = store(SIX, TWO_DAYS)
    out = h.migrate(d, tables=['pipeline_run'])
    assert out['pipeline_run'].startswith('widened with run_ts'), out
    rows = rows_of(d)
    assert rows[0] == SEVEN and all(r[1] == '' for r in rows[1:]), rows
    assert h.migrate(d, tables=['pipeline_run'])['pipeline_run'] == 'already current'


def test_migrate_leaves_a_renamed_column_alone():
    d = store(['run_date', 'all_jobs', 'jobs'], [['2026-12-02', '10', '9']], 'mart_skill_gap')
    out = h.migrate(d, tables=['mart_skill_gap'])
    assert out['mart_skill_gap'].startswith('not migrated'), out
    assert rows_of(d, 'mart_skill_gap')[0] == ['run_date', 'all_jobs', 'jobs']


def test_the_committed_store_has_the_columns_the_contract_declares():
    """The store keeps the same columns as the export, so a run appends instead of failing. A contract column the store
    does not have yet is the one-run window after a column is added; notebook 05 widens it before these tests run."""
    decl = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())['tables']
    for table in h.HISTORY:
        p = ROOT / 'data' / 'history' / f'{table}.csv'
        if not p.exists():
            continue
        header = rows_of(p.parent, table)[0]
        assert header == list(decl[table]['columns']), f'{table}: store {header} vs contract {list(decl[table]["columns"])}'



def test_an_aggregate_day_older_than_the_drill_window_survives():
    """Two windows: a year for the run logs and the summary marts, two weeks for the four drill tables. The day the
    product wants is a year back on the tables the pages plot, and that is the day this test keeps."""
    import datetime
    d = Path(tempfile.mkdtemp())
    start = datetime.date(2026, 11, 1)
    for i in range(40):
        day = (start + datetime.timedelta(days=i)).isoformat()
        h.append_day(day, 'mart_job_mix', ['employment_type', 'jobs'], [['full time', str(i)]], d)
        h.append_day(day, 'fact_course_skill', ['course_key', 'skill'], [['c%d' % i, 'SQL']], d)
    light, heavy = h.days('mart_job_mix', d), h.days('fact_course_skill', d)
    assert len(light) == 40, len(light)                     # every one of the 40 days is still there
    assert light[0] == '2026-11-01', light[0]
    assert len(heavy) == h.KEEP_DAYS_HEAVY == 14, (len(heavy), h.KEEP_DAYS_HEAVY)
    assert heavy[0] == '2026-11-27', heavy[0]               # the days past its window are the ones cut


def test_the_two_windows_are_stated_in_words():
    text = h.windows()
    assert str(h.KEEP_DAYS) in text and str(h.KEEP_DAYS_HEAVY) in text, text
    assert all(t in text for t in h.HEAVY), text
    assert h.HEAVY <= set(h.HISTORY), h.HEAVY - set(h.HISTORY)
    assert h.KEEP_DAYS > h.KEEP_DAYS_HEAVY, 'the small tables are the ones that keep longer'



def test_the_model_and_the_store_keep_history_for_the_same_tables():
    """A table the store keeps but the model does not relate to the Date table cannot be sliced by date; a table the model
    relates but the store does not keep has no earlier day to return. The two lists are read from one place each, so this
    is the check that they cannot drift apart: mart_source_family_skill was in neither list and nothing failed."""
    import model_rels as MR
    stored = set(h.HISTORY) - {'pipeline_run'}          # a run log, deliberately outside the Date relationships
    # course_day is kept as history too, but by the archive rebuild rather than by this module: it is one row per day the
    # rebuild produced, there is no export to append, and its reason is in NOT_IN_HISTORY.
    stored |= {'course_day'}
    related = set(MR.HISTORY_TABLES) - {'skill_daily'}  # skill_daily is written by history.py, not by this module
    assert stored == related, f'kept but not related: {sorted(stored - related)}; related but not kept: {sorted(related - stored)}'


def test_every_published_table_is_kept_or_stated_why_not():
    """A new mart must not quietly sit outside the date slicer: every table the model declares is either kept as history
    or named in NOT_IN_HISTORY with its reason."""
    import json as _json
    from pathlib import Path as _P
    root = _P(__file__).resolve().parents[1]
    tables = _json.loads((root / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))['tables']
    named = set(h.HISTORY) | {'skill_daily'}
    for key in h.NOT_IN_HISTORY:
        named |= {k.strip() for k in key.split(',')}
    outside = sorted(set(tables) - named)
    assert not outside, f'{outside} is published and neither kept as history nor listed in NOT_IN_HISTORY'


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok', name)
    print('all history_tables tests passed')
