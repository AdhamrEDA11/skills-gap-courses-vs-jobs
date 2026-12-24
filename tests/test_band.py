"""Tests for the volume band and the freshness rule in pipeline/warehouse/history.py, including the day they would have caught:
jobicy went from a median of 499 clean rows to 1,686 on 2026-12-07 and nothing flagged it. Reads the committed history, so
the proof is against the data the repository actually holds. No network, no warehouse.
Run: python tests/test_band.py"""
import csv, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history


def run_rows(day, path=ROOT / 'data' / 'history' / 'run_daily.csv'):
    with open(path, newline='', encoding='utf-8') as f:
        return [(r['source'], r['kind'], r['status'], int(r['requests'] or 0), int(r['records_raw'] or 0),
                 int(r['records_clean'] or 0)) for r in csv.DictReader(f) if r['run_date'] == day]


def series(rows, path):
    """Write (source, clean) pairs as a run_daily.csv the rules can read."""
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(history.RUN_COLS)
        for day, src, clean in rows:
            w.writerow([day, src, 'job', 'ok', 1, clean, clean, 0])
    return path


def test_the_day_nothing_caught_jobicy_is_caught_now():
    rows = run_rows('2026-12-07')
    assert rows, 'the committed history has no 2026-12-07 block'
    flagged = history.band_flags(rows, '2026-12-07')
    assert flagged == ['jobicy'], flagged
    assert history.floor_flags(rows, '2026-12-07') == [], 'the floor rule did not flag anything that day either'
    jobicy = [r for r in rows if r[0] == 'jobicy'][0]
    prev = history.previous_clean('2026-12-07')[['jobicy'][0]]
    assert jobicy[5] == 1686 and prev == [499, 499, 499, 500, 499], (jobicy[5], prev)
    assert 3.3 < jobicy[5] / 499 < 3.5, jobicy[5] / 499


def test_a_doubling_is_flagged_and_a_small_rise_is_not():
    d = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    series([(f'2026-12-0{i}', 'src', 100) for i in (2, 3, 4, 5, 6)], d)
    assert history.band_flags([('src', 'job', 'ok', 1, 190, 190)], '2026-12-07', path=d) == [], '1.9x was flagged'
    assert history.band_flags([('src', 'job', 'ok', 1, 210, 210)], '2026-12-07', path=d) == ['src'], '2.1x was not flagged'


def test_too_few_earlier_runs_flags_nothing():
    d = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    series([('2026-12-05', 'src', 100), ('2026-12-06', 'src', 100)], d)
    assert history.band_flags([('src', 'job', 'ok', 1, 5000, 5000)], '2026-12-07', path=d) == [], \
        'a band was applied without enough earlier days'
    assert history.band_flags([('new', 'job', 'ok', 1, 5000, 5000)], '2026-12-07', path=d) == [], \
        'a source with no history at all was flagged'


def test_a_rerun_of_the_same_day_is_not_compared_with_itself():
    d = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    series([('2026-12-07', 'src', 100)] * 3 + [('2026-12-06', 'src', 100)], d)
    assert history.band_flags([('src', 'job', 'ok', 1, 5000, 5000)], '2026-12-07', path=d) == []


def test_a_fresh_feed_is_not_stale():
    f = history.freshness([('src', '2026-12-06'), ('src', '2026-12-07'), ('src', '2026-12-05')], '2026-12-07')
    assert f['src']['median_age'] == 1 and f['src']['stale'] is False, f


def test_a_feed_that_stopped_updating_is_stale():
    f = history.freshness([('src', '2026-09-01'), ('src', '2026-09-02')], '2026-12-07')
    assert f['src']['stale'] is True and 'older than' in f['src']['why'], f


def test_a_broken_date_field_is_stale_rather_than_fresh():
    f = history.freshness([('src', '')] * 3 + [('src', '2026-12-06')], '2026-12-07')
    assert f['src']['stale'] is True and 'posted_at' in f['src']['why'], f
    f = history.freshness([('src', 'not a date')] * 4, '2026-12-07')
    assert f['src']['stale'] is True and f['src']['median_age'] is None, f


def test_a_future_date_is_age_zero_not_negative():
    f = history.freshness([('src', '2027-01-01')], '2026-12-07')
    assert f['src']['median_age'] == 0 and f['src']['stale'] is False, f


def test_a_source_with_no_postings_is_not_called_stale():
    f = history.freshness([], '2026-12-07')
    assert f == {}, f
    f = history.freshness([('other', '2026-12-06')], '2026-12-07')
    assert 'src' not in f, f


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
