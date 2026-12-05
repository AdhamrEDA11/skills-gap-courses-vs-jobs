"""Tests for pipeline/watchdog.py: when the backstop dispatches and when it stays quiet. No network.
Run: python tests/test_watchdog.py"""
import sys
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


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
