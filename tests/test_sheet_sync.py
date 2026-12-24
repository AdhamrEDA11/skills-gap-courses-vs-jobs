"""The Sheet sync must write the day once, prove the file is private, and refuse a spreadsheet that moved.
Run: python tests/test_sheet_sync.py
No Google: a stand-in client holds the tabs in memory."""
import csv
import io
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import sheet_sync as S


class FakeClient:
    def __init__(self, tabs=None):
        self.state = {t: [list(r) for r in rows] for t, rows in (tabs or {}).items()}
        self.calls = []

    def tabs(self):
        return {t: 1 for t in self.state}

    def first_column(self, tab):
        return [r[0] for r in self.state.get(tab, []) if r]

    def header(self, tab):
        rows = self.state.get(tab) or []
        return list(rows[0]) if rows else []

    def values(self, tab):
        return [list(r) for r in (self.state.get(tab) or [])]

    def clear_tail(self, tab, first, last):
        self.calls.append(('clear_tail', tab, last - first + 1))
        self.state[tab] = self.state[tab][:first - 1]

    def append(self, tab, values):
        self.calls.append(('append', tab, len(values)))
        self.state.setdefault(tab, []).extend(values)

    def replace_blocks(self, blocks):
        self.calls.append(('replace_blocks', len(blocks)))
        for tab, first_row, values in blocks:
            rows = self.state.setdefault(tab, [])
            rows[first_row - 1:first_row - 1 + len(values)] = [list(v) for v in values]

    def replace(self, tab, values):
        self.calls.append(('replace', tab, len(values)))
        self.state[tab] = values


def fixture():
    """A tiny history table and a tiny snapshot table, plus a gid map for both."""
    d = Path(tempfile.mkdtemp())
    (d / 'history').mkdir()
    (d / 'exports').mkdir()
    (d / 'history' / 'mart_x.csv').write_text(
        'run_date,skill,jobs\n2026-12-05,a,1\n2026-12-06,a,2\n2026-12-06,b,3\n', encoding='utf-8')
    (d / 'exports' / 'dim_y.csv').write_text('code,name\nUS,United States\nDE,Germany\n', encoding='utf-8')
    return d


def test_plan_appends_only_the_days_rows_and_rewrites_snapshots():
    d = fixture()
    p = S.plan('2026-12-06', hist=d / 'history', exp=d / 'exports', gids={'mart_x': 1, 'dim_y': 2})
    actions = {t: (a, len(rows)) for a, t, _h, rows in p}
    assert actions['mart_x'] == ('append', 2), actions
    assert actions['dim_y'] == ('replace', 2), actions


def test_a_day_already_in_the_tab_is_skipped():
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'], ['2026-12-05', 'a', '1'],
                                    ['2026-12-06', 'a', '2'], ['2026-12-06', 'b', '3']], 'dim_y': []})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    note = {t: (a, n, why) for t, a, n, why in done}
    assert note['mart_x'][1] == 0 and 'already in the tab' in note['mart_x'][2], note
    assert ('append', 'mart_x', 3) not in client.calls, client.calls


def test_the_day_is_appended_once():
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'], ['2026-12-05', 'a', '1']], 'dim_y': []})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    assert ('append', 'mart_x', 2) in client.calls, client.calls
    assert [r[0] for r in client.state['mart_x']] == ['run_date', '2026-12-05', '2026-12-06', '2026-12-06']
    again = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    assert [n for t, a, n, why in again if t == 'mart_x'] == [0], again


def test_a_tab_whose_header_is_shorter_than_its_file_is_rewritten_whole():
    """7 December 2026: pipeline_run gained run_ts, the tab kept its six-column header, and every row sat one column off."""
    d = Path(tempfile.mkdtemp())
    (d / 'history').mkdir()
    (d / 'exports').mkdir()
    (d / 'history' / 'pipeline_run.csv').write_text(
        'run_date,run_ts,source\n2026-12-05,,arbeitnow\n2026-12-06,2026-12-06T07:43:12Z,arbeitnow\n', encoding='utf-8')
    client = FakeClient({'pipeline_run': [['run_date', 'source'], ['2026-12-05', 'arbeitnow'], ['2026-12-06', 'arbeitnow']]})
    done = S.sync(client, '2026-12-06', gids={'pipeline_run': 1}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    assert client.state['pipeline_run'][0] == ['run_date', 'run_ts', 'source'], client.state['pipeline_run']
    assert client.state['pipeline_run'][1] == ['2026-12-05', '', 'arbeitnow'], client.state['pipeline_run']
    assert client.state['pipeline_run'][2] == ['2026-12-06', '2026-12-06T07:43:12Z', 'arbeitnow'], client.state['pipeline_run']
    assert done[0][1] == 'rebuilt' and 'header' in done[0][3], done


def test_a_day_the_tab_never_received_is_repaired_whole():
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'], ['2026-12-06', 'a', '2'], ['2026-12-06', 'b', '3']], 'dim_y': []})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    note = {t: (a, n, why) for t, a, n, why in done}
    assert note['mart_x'][0] == 'rebuilt' and 'never received' in note['mart_x'][2], note
    assert [r[0] for r in client.state['mart_x']] == ['run_date', '2026-12-05', '2026-12-06', '2026-12-06'], client.state['mart_x']


def test_a_tab_that_disagrees_with_its_file_on_row_count_is_repaired_whole():
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'], ['2026-12-05', 'a', '1'], ['2026-12-06', 'a', '2']], 'dim_y': []})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    note = {t: (a, n, why) for t, a, n, why in done}
    assert note['mart_x'][0] == 'rebuilt' and note['mart_x'][1] == 3, note


def test_a_tab_holding_more_rows_than_its_file_is_cut_back():
    """mart_country_skill_gap on 7 December 2026 held 8,829 rows against 8,821 in its file: the surplus has to go, or
    the comparison fails again on every run."""
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'], ['2026-12-05', 'a', '1'], ['2026-12-06', 'a', '2'],
                                    ['2026-12-06', 'b', '3'], ['2026-12-06', 'c', '4'], ['2026-12-06', 'd', '5']],
                         'dim_y': []})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    note = {t: (a, n, why) for t, a, n, why in done}
    assert note['mart_x'][0] == 'rebuilt', note
    assert len(client.state['mart_x']) == 4, client.state['mart_x']
    assert ('clear_tail', 'mart_x', 2) in client.calls, client.calls
    again = S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    assert [n for t, a, n, why in again if t == 'mart_x'] == [0], again


def test_a_snapshot_tab_is_replaced_with_its_header():
    d = fixture()
    client = FakeClient({'mart_x': [], 'dim_y': [['code', 'name'], ['OLD', 'Old']]})
    S.sync(client, '2026-12-06', gids={'mart_x': 1, 'dim_y': 2}, spreadsheet='x', hist=d / 'history', exp=d / 'exports')
    assert client.state['dim_y'][0] == ['code', 'name'] and client.state['dim_y'][1] == ['US', 'United States']
    assert ['OLD', 'Old'] not in client.state['dim_y']


def test_check_tabs_names_a_moved_gid_a_missing_tab_and_an_extra_one():
    client = FakeClient({'mart_x': [], 'dim_y': [], 'stray': []})
    client.tabs = lambda: {'mart_x': 99, 'stray': 5}
    bad = S.check_tabs(client, {'mart_x': 1, 'dim_y': 2})
    assert any('mart_x is gid 99' in b for b in bad), bad
    assert any('dim_y is in the map but not in the spreadsheet' in b for b in bad), bad
    assert any('stray is a tab' in b for b in bad), bad


def test_a_private_file_is_not_reported_open():
    def refused(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 401, 'Unauthorized', {}, io.BytesIO(b''))
    assert S.anonymous_is_open('id', 1, opener=refused) is False


def test_a_link_shared_file_is_reported_open():
    class R:
        status = 200
        def read(self, n=None): return b'run_date,skill\n2026-12-06,a\n'
        def __enter__(self): return self
        def __exit__(self, *a): return False
    assert S.anonymous_is_open('id', 1, opener=lambda req, timeout=None: R()) is True


def test_the_state_file_dates_the_sharing_check():
    d = Path(tempfile.mkdtemp())
    S.record_state('sheet-id', {'mart_x': 1}, '2026-12-06', '2026-12-06', path=d / 'state.json')
    import json
    got = json.loads((d / 'state.json').read_text())
    assert got['checked'] == '2026-12-06' and got['link_readable'] is False
    assert 'sheets-sync@skills-gap-pipeline.iam.gserviceaccount.com' in got['shared_with']



def test_a_republished_day_with_the_same_row_count_is_rebuilt():
    """The tab was compared by header, day set and row count only, so a day published twice kept the first pull: on 18
    December 2026 the tab said 23,302 postings while the file, the marts and the documents said 23,098, with the same
    fifteen rows under the same header. The comparison is value by value now."""
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'],
                                    ['2026-12-05', 'a', '1'],
                                    ['2026-12-06', 'a', '2'],
                                    ['2026-12-06', 'b', '99']]})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1}, hist=d / 'history', exp=d / 'exports')
    action, note = done[0][1], done[0][3]
    assert action == 'repaired', (done, client.calls)
    assert 'disagreed on 2026-12-06' in note, note
    assert ['2026-12-06', 'b', '3'] in client.state['mart_x'], client.state['mart_x']
    # rewritten in place, not by clearing the tab: the 05 Dec rows are untouched and no whole-tab write happened
    assert ('replace_blocks', 1) in client.calls, client.calls
    assert not any(c[0] == 'replace' for c in client.calls), client.calls
    assert ['2026-12-05', 'a', '1'] in client.state['mart_x'], client.state['mart_x']


def test_a_tab_that_already_matches_is_left_alone():
    """The comparison must not rewrite a tab that agrees: a rebuild on every run is churn a reader sees."""
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'],
                                    ['2026-12-05', 'a', '1'],
                                    ['2026-12-06', 'a', '2'],
                                    ['2026-12-06', 'b', '3']]})
    done = S.sync(client, '2026-12-06', gids={'mart_x': 1}, hist=d / 'history', exp=d / 'exports')
    assert done[0][1] == 'append' and done[0][2] == 0, done
    assert not any(c[0] == 'replace' for c in client.calls), client.calls



def test_a_new_day_is_appended_and_an_older_drifted_day_is_repaired_in_the_same_pass():
    """The ordinary case: the tab lacks today and holds an older day that was republished. The comparison used to run
    only when the tab lacked nothing, which is never true on the day being added - so the older block was never
    compared, and on 19 December 2026 the Sheet kept 23,302 for the 18th through a sync that reported success."""
    d = fixture()
    client = FakeClient({'mart_x': [['run_date', 'skill', 'jobs'],
                                    ['2026-12-05', 'a', '1'],
                                    ['2026-12-06', 'a', '99'],
                                    ['2026-12-06', 'b', '99']]})
    with open(d / 'history' / 'mart_x.csv', 'a', encoding='utf-8') as fh:
        fh.write('2026-12-07,a,4\n')
    done = S.sync(client, '2026-12-07', gids={'mart_x': 1}, hist=d / 'history', exp=d / 'exports')
    actions = [(t, a, n) for t, a, n, _note in done]
    assert ('mart_x', 'repaired', 1) in actions, actions          # the 06 day block, rewritten in place
    assert ('mart_x', 'append', 1) in actions, actions            # and today still goes in
    assert ['2026-12-06', 'a', '2'] in client.state['mart_x'], client.state['mart_x']
    assert ['2026-12-07', 'a', '4'] in client.state['mart_x'], client.state['mart_x']   # and today appended


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
