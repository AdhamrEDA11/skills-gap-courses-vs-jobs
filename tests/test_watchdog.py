"""Tests for pipeline/watchdog.py: when the backstop dispatches and when it stays quiet. No network.
Run: python tests/test_watchdog.py"""
import os, sys, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import watchdog

TODAY = '2026-12-05'


def test_no_runs_at_all_means_dispatch():
    assert watchdog.needs_dispatch([], TODAY)[0] is True


def test_a_successful_run_today_stops_it():
    runs = [{'id': 1, 'created_at': '2026-12-05T04:22:00Z', 'status': 'completed', 'conclusion': 'success'}]
    assert watchdog.needs_dispatch(runs, TODAY)[0] is False


def test_a_running_run_stops_it():
    runs = [{'id': 2, 'created_at': '2026-12-05T04:33:00Z', 'status': 'in_progress', 'conclusion': None}]
    assert watchdog.needs_dispatch(runs, TODAY)[0] is False


def test_a_failed_run_today_means_dispatch_again():
    runs = [{'id': 3, 'created_at': '2026-12-05T02:00:00Z', 'status': 'completed', 'conclusion': 'failure'}]
    assert watchdog.needs_dispatch(runs, TODAY)[0] is True


def test_yesterdays_success_does_not_count():
    runs = [{'id': 4, 'created_at': '2026-12-04T21:28:00Z', 'status': 'completed', 'conclusion': 'success'}]
    assert watchdog.needs_dispatch(runs, TODAY)[0] is True


def test_a_run_without_a_date_is_ignored():
    runs = [{'id': 5, 'created_at': '', 'status': 'completed', 'conclusion': 'success'}]
    assert watchdog.needs_dispatch(runs, TODAY)[0] is True


def test_a_broken_watchdog_says_so_and_goes_red():
    """The one failure the watchdog must never have: dying quietly, so nobody hears that the day has no run."""
    said = []
    real_call, real_tell = watchdog.call, watchdog.tell
    watchdog.call = lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError('u', 403, 'forbidden', {}, None))
    watchdog.tell = lambda topic, title, message: said.append((title, message))
    try:
        code = watchdog.main()
    finally:
        watchdog.call, watchdog.tell = real_call, real_tell
    assert code == 1, code
    assert said and 'watchdog itself failed' in said[0][0], said
    assert 'nothing was dispatched' in said[0][1], said


def test_every_daily_slot_has_a_watchdog_fire_behind_it():
    """daily.yml asks for 01:17, 05:47 and 13:07 UTC; a slot with no fire behind it can be dropped in silence."""
    t = (ROOT / '.github' / 'workflows' / 'watchdog.yml').read_text()
    daily = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    import re
    at = lambda text: [int(hour) * 60 + int(minute)          # a cron line is "minute hour day month weekday"
                       for minute, hour in re.findall(r'cron: "(\d+) (\d+) \* \* \*"', text)]
    slots, fires = at(daily)[0:3], at(t)
    for s in slots:
        assert any(0 < f - s <= 120 for f in fires), (s, fires)   # a fire within two hours after each slot
    assert len(fires) >= 4, fires                                 # and one late fire for a day that failed throughout


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
