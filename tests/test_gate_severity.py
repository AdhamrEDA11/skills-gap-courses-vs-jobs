"""A gate row carries a severity, and only a blocking one can stop the run.

Run: python tests/test_gate_severity.py

Why: on 8 December 2026 the two rules added the day before (G16 volume against the source's own median, G17 median posting
age) failed on their first live run and stopped the day for sources that had only returned more complete listings: jobicy
3.27x its median, ashby, greenhouse and lever with 50 to 61 day old postings and zero postings without a date. A change
worth looking at and broken data are different events, so they now have different consequences. This test holds the split
in place: the assert reads blocking rows only, the two advisory gates are written as advisory, the hard ceiling that still
blocks is well above anything the trailing distribution shows, and the readers coalesce an older row with no severity to
blocking rather than to advisory.
"""
import csv
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history

GATES = ROOT / 'notebooks' / '04_quality_gates.ipynb'
SITE = ROOT / 'notebooks' / '06_site_and_docs.ipynb'


def gate_src():
    nb = json.loads(GATES.read_text(encoding='utf-8'))
    return '\n'.join(''.join(c['source']) for c in nb['cells'])


def holds(s, code):
    """True when the notebook still carries this code, whatever the spacing around it: a reformat is not a regression,
    a change of what the cell does is. Both sides lose their whitespace, so line breaks inside a call do not matter."""
    return re.sub(r'\s+', '', code) in re.sub(r'\s+', '', s)


def test_the_assert_reads_blocking_rows_only():
    s = gate_src()
    assert holds(s, "(res.passed==0)&(res.severity=='blocking')"), 'the failing cell does not filter on severity'
    # a row that did not run (EXEMPT, NOT CHECKED) is not a failure either, so the cell excludes it too
    assert holds(s, "~res.detail.fillna('').str.startswith(('NOT CHECKED','EXEMPT'))"), 'a row that did not run can still stop the run'
    assert not holds(s, 'failed=res[res.passed==0]'), 'a cell still fails on every failed row'
    assert holds(s, "severity='advisory'"), 'nothing is written as advisory'


def test_the_advisory_and_blocking_gates_are_the_ones_we_mean():
    s = gate_src()
    for advisory in ("'G16 clean rows are no more than twice the source median of its last 7 runs',src,src not in _band,det,severity='advisory'",
                     "gate('G17 median listing age by board',_board,_ok,_why,severity=_severity)"):
        assert holds(s, advisory), advisory[:60]
    for blocking in ("'G18 clean rows are no more than 10x the source median of its last 7 runs',src,src not in _hard,det",
                     "'G19 posted_at is present and parses on at least 80% of a source postings',src,"):
        assert holds(s, blocking), blocking[:60]
    assert holds(s, "history.band_flags(_rows,RUN,ratio=history.HARD_CEILING)"), 'the hard ceiling is not read from history.py'


def test_the_gate_helper_writes_severity_and_defaults_to_blocking():
    s = gate_src()
    assert holds(s, "def gate(g,scope,ok,det='',severity='blocking')"), 'gate() has no severity argument'
    assert holds(s, 'detail,source,severity) values('), 'gate() does not write the severity column'


def test_the_hard_ceiling_is_well_above_anything_the_history_shows():
    assert history.HARD_CEILING >= 5.0, history.HARD_CEILING
    d = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    with open(d, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(history.RUN_COLS)
        for i in (2, 3, 4, 5, 6):
            w.writerow([f'2026-12-0{i}', 'src', 'job', 'ok', 1, 100, 100, 0])
    assert history.band_flags([('src', 'job', 'ok', 1, 400, 400)], '2026-12-07', path=d, ratio=history.HARD_CEILING) == [], \
        'four times a median was called a broken feed'
    assert history.band_flags([('src', 'job', 'ok', 1, 1000, 1000)], '2026-12-07', path=d, ratio=history.HARD_CEILING) == [], \
        'exactly the ceiling is "no more than", so it passes'
    assert history.band_flags([('src', 'job', 'ok', 1, 1001, 1001)], '2026-12-07', path=d, ratio=history.HARD_CEILING) == ['src'], \
        'past the ceiling did not stop the day'


def test_the_trailing_distribution_justifies_that_number():
    """The largest day-over-median ratio the committed history holds is jobicy's 3.38x; nothing has passed 5x."""
    path = ROOT / 'data' / 'history' / 'run_daily.csv'
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    days = sorted({r['run_date'] for r in rows})
    import statistics
    by = {}
    for r in rows:
        by.setdefault(r['source'], {})[r['run_date']] = int(r['records_clean'] or 0)
    ratios = []
    for src, d in by.items():
        for day in days:
            if day not in d:
                continue
            prev = [d.get(x, 0) for x in days if x < day][-7:]
            prev = [p for p in prev if p]
            if len(prev) >= 3 and statistics.median(prev):
                ratios.append(d[day] / statistics.median(prev))
    assert ratios, 'the committed history holds no comparison to measure'
    assert max(ratios) < history.HARD_CEILING, (max(ratios), history.HARD_CEILING)


def test_the_readers_treat_a_row_without_severity_as_blocking():
    site = ''.join(''.join(c['source']) for c in json.loads(SITE.read_text(encoding='utf-8'))['cells'])
    assert "coalesce(severity,'blocking')" in site, 'the site does not coalesce a missing severity to blocking'
    master = (ROOT / 'pipeline' / 'docs/build_master.py').read_text(encoding='utf-8')
    assert "coalesce(severity,'blocking')" in master, 'the poster counts advisory rows as gates that must pass'
    assert "(g.get('severity') or 'blocking')" in master, 'the exports path does not coalesce a missing severity'


def test_a_fixture_with_one_advisory_flag_is_clean():
    """The case that would have caught run 47991135415: one advisory flag and one blocking pass is a clean day.

    It is a fixture rather than today's data on purpose. A test that only passes because the newest run happens to carry
    no advisory row is not a test, and the pipeline test that failed in that run asserted exactly this, on live data.
    """
    import sqlite3
    w = sqlite3.connect(':memory:')
    w.execute('create table gate_results(run_date text, gate text, scope text, passed int, detail text, source text, severity text)')
    w.executemany('insert into gate_results values(?,?,?,?,?,?,?)', [
        ('2026-12-08', 'G16 clean rows are no more than twice the source median', 'jobicy', 0, '3.27x', 'jobicy', 'advisory'),
        ('2026-12-08', 'G1 rows loaded above 0', 'all', 1, '', None, 'blocking'),
    ])
    assert w.execute('select count(*) from gate_results where passed=0').fetchone()[0] == 1, \
        'the fixture does not reproduce the assertion that failed'
    assert w.execute("select count(*) from gate_results where passed=0 and coalesce(severity,'blocking')='blocking'").fetchone()[0] == 0, \
        'a clean day with one advisory flag is still counted as failed'
    w.execute("update gate_results set passed=0 where gate like 'G1 %'")
    assert w.execute("select count(*) from gate_results where passed=0 and coalesce(severity,'blocking')='blocking'").fetchone()[0] == 1, \
        'a failed blocking gate was not caught'


def test_the_pipeline_test_filters_blocking_rows():
    s = (ROOT / 'tests' / 'test_pipeline.py').read_text(encoding='utf-8')
    assert "where passed=0 and coalesce(severity,'blocking')='blocking'" in s, \
        'test_pipeline counts advisory flags as failed gates again'


def test_the_median_age_is_advisory_at_every_age():
    """The median measures inventory mix, not liveness: Canonical on 10 December 2026 had an 878-day median and a
    three-day-old posting. So no median age blocks anything; liveness is judged by the newest posting instead."""
    import datetime
    run = datetime.date.fromisoformat('2026-12-10')
    pairs = [(f'greenhouse: Board {a}', (run - datetime.timedelta(days=a)).isoformat()) for a in (0, 44, 45, 119, 878)]
    by = {board: (ok, severity) for board, ok, _, severity in history.listing_age_rows(pairs, run.isoformat())}
    assert by == {'greenhouse: Board 0': (True, 'advisory'), 'greenhouse: Board 44': (True, 'advisory'),
                  'greenhouse: Board 45': (False, 'advisory'), 'greenhouse: Board 119': (False, 'advisory'),
                  'greenhouse: Board 878': (False, 'advisory')}, by
    assert holds(gate_src(), "then concat(source, ': ', company) else source end, posted_at from stg_job")


def test_liveness_is_the_newest_posting_and_a_dead_board_is_dropped():
    import datetime
    run = datetime.date.fromisoformat('2026-12-10')
    iso = lambda d: (run - datetime.timedelta(days=d)).isoformat()
    assert history.drop_boards({'greenhouse: Canonical': [iso(3), iso(878), iso(400)]}, run.isoformat()) == [], \
        'a board with an old median and a posting from this week was dropped'
    assert history.drop_boards({'greenhouse: B': [iso(30)]}, run.isoformat()) == [], '30 days is inside the window'
    dropped = history.drop_boards({'greenhouse: B': [iso(31), iso(400)]}, run.isoformat())
    assert dropped == [dict(board='greenhouse: B', source='greenhouse', employer='B', newest=iso(31), postings=2, age=31)], dropped
    assert history.drop_boards({'ashby: C': ['']}, run.isoformat())[0]['age'] is None, \
        'a board with no usable date cannot be shown to be alive'
    s = gate_src()
    assert holds(s, "severity='advisory')"), 'the dropped-board row is not advisory'
    assert holds(s, 'dropped_boards.csv'), 'the gate record never learns which boards were dropped'


def test_the_board_volume_floor_is_advisory_and_needs_three_runs():
    d = Path(tempfile.mkdtemp()) / 'board_volume.csv'
    with open(d, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['run_date', 'board', 'postings'])
        for day, n in (('2026-12-07', 100), ('2026-12-08', 100), ('2026-12-09', 100)):
            w.writerow([day, 'greenhouse: A', n])
    flags = {b: ok for b, ok, _ in history.board_volume_flags([('greenhouse: A', 20), ('greenhouse: New', 5)],
                                                             '2026-12-10', path=d)}
    assert flags == {'greenhouse: A': False, 'greenhouse: New': True}, flags


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok  ', name)
            except AssertionError as e:
                fails += 1
                print('FAIL', name, e)
    print(f'{fails} failed')
    sys.exit(1 if fails else 0)
