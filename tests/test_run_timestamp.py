"""pipeline_run carries the run's UTC instant next to the run date, and the guard reads it as an instant.
Run: python tests/test_run_timestamp.py"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import export_types as E
import model_guard as G

TS = '2026-12-06T07:43:12Z'
HEAD = ['run_date', 'run_ts', 'source', 'requests', 'records_raw', 'records_clean', 'status']


def test_the_contract_declares_the_instant_next_to_the_run_date():
    cols = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())['tables']['pipeline_run']['columns']
    assert list(cols)[:2] == ['run_date', 'run_ts'], cols
    assert cols['run_date'] == 'date' and cols['run_ts'] == 'timestamp', cols


def test_the_warehouse_table_has_the_column_after_the_run_date():
    ddl = (ROOT / 'sql' / 'schema' / '13_operations.sql').read_text()
    line = [l for l in ddl.splitlines() if l.startswith('create table pipeline_run')]
    assert line and 'run_ts nvarchar(30)' in line[0], line
    assert line[0].index('run_date') < line[0].index('run_ts') < line[0].index('source'), line[0]


def test_the_pull_log_cell_writes_the_run_instant():
    nb = json.loads((ROOT / 'notebooks' / '02_clean_load.ipynb').read_text())
    src = ''.join([c for c in nb['cells'] if c.get('id') == '7942204c'][0]['source'])
    assert 'insert into pipeline_run values(?,?,?,?,?,?,?)' in src, src
    assert '(RUN,RUN_TS,src' in src, src
    assert 'select min(started) from pull_log' in src, 'the instant comes from the run itself, not the clock at insert time'


def test_every_instant_is_written_in_one_utc_form():
    assert E.ts_std('2026-12-06T07:43:12.345678') == TS      # what the collector writes: naive utcnow, microseconds
    assert E.ts_std('2026-12-06T09:43:12+02:00') == TS       # any zone becomes UTC
    assert E.ts_std('2026-12-06 07:43:12') == TS
    assert E.ts_std('') == ''
    assert G.declared_type('run_ts', 'timestamp') == 'timestamp'
    assert G.CHECKERS['timestamp'](TS) == TS
    for bad in ('2026-12-06', '2026-12-06T07:43:12', '2026-12-06T07:43:12+00:00', '07:43:12Z'):
        try:
            G.CHECKERS['timestamp'](bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


def test_the_export_check_rejects_a_value_that_is_not_an_instant():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'pipeline_run.csv'
        f.write_text(','.join(HEAD) + f'\n2026-12-06,{TS},arbeitnow,30,6376,6365,ok\n', encoding='utf-8')
        assert E.check_dir(d) == [], E.check_dir(d)
        f.write_text(','.join(HEAD) + '\n2026-12-06,2026-12-06,arbeitnow,30,6376,6365,ok\n', encoding='utf-8')
        bad = E.check_dir(d)
        assert bad and bad[0][1] == 'run_ts', bad


def test_the_dictionary_and_the_load_guide_describe_the_column():
    assert 'pipeline_run,run_ts,' in (ROOT / 'reference' / 'column_descriptions.csv').read_text()
    assert '| `run_ts` | nvarchar(30) |' in (ROOT / 'docs' / 'reference' / 'data_dictionary.md').read_text()
    assert 'run_ts' in (ROOT / 'dashboard' / 'powerbi-sheet-load.txt').read_text()


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
