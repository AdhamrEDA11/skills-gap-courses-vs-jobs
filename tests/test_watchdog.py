"""Tests for pipeline/ops/watchdog.py: when the backstop dispatches and when it stays quiet. No network.
Run: python tests/test_watchdog.py"""
import os, sys, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import watchdog
from unittest.mock import patch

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
    real_call, real_tell, real_day = watchdog.call, watchdog.tell, watchdog.published_day
    watchdog.call = lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError('u', 403, 'forbidden', {}, None))
    watchdog.tell = lambda topic, title, message: said.append((title, message))
    # the day is behind, so the run gets as far as the call that fails: the point of this test
    watchdog.published_day = lambda path=watchdog.PUBLISHED: None
    try:
        with patch.object(watchdog, 'deployed_date', return_value=watchdog.datetime.now(watchdog.timezone.utc).date().isoformat()):
            code = watchdog.main()
    finally:
        watchdog.call, watchdog.tell, watchdog.published_day = real_call, real_tell, real_day
    assert code == 1, code
    assert said and 'watchdog itself failed' in said[0][0], said
    assert 'recovery could not be confirmed' in said[0][1], said


@patch.object(watchdog, "deployed_date", lambda: watchdog.datetime.now(watchdog.timezone.utc).date().isoformat())
def test_a_day_the_manifest_already_carries_needs_no_dispatch():
    """The watchdog's question is whether the site is a day behind, not whether a run was green.

    16 December 2026: the scheduled slot failed, two dispatches were needed, and the 05:47 slot skipped over the published
    day and went green. Asking only about run conclusions would have dispatched again over a day already published, and
    would keep dispatching for as long as that run stayed red."""
    calls = []
    real_call, real_day = watchdog.call, watchdog.published_day
    watchdog.call = lambda *a, **k: calls.append(a)
    watchdog.published_day = lambda path=watchdog.PUBLISHED: watchdog.datetime.now(watchdog.timezone.utc).strftime('%Y-%m-%d')
    try:
        assert watchdog.check_and_dispatch() == 0
    finally:
        watchdog.call, watchdog.published_day = real_call, real_day
    assert calls == [], f'the watchdog dispatched over a day the manifest already carried: {calls}'
    # The manifest's own answer, not a literal typed here: this asserted '2026-12-16' and broke the first day the manifest
    # moved to the next day, which was the only place this file runs against the committed manifest.
    import json, re
    day = watchdog.published_day()
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2}', day or ''), f'the committed manifest names no day: {day!r}'
    manifest = json.loads((ROOT / watchdog.PUBLISHED).read_text(encoding='utf-8'))
    assert day == str(manifest.get('run_date') or '').strip(), (day, manifest.get('run_date'))


def test_every_daily_slot_has_a_watchdog_fire_behind_it():
    """daily.yml asks for 01:17, 05:47 and 13:07 UTC; a slot with no fire behind it can be dropped in silence.

    The watchdog moved to an hourly fire on 21 December 2026, after ten slots across three workflows produced no run
    between 21:54Z and 06:56Z and the day was published by hand. An hourly line is read here as the twenty-four fires it
    is, so the property is unchanged - every daily slot still has a fire behind it within two hours, and the day still
    gets fires after every slot - while a schedule that names only one hour of the day would fail this.
    """
    t = (ROOT / '.github' / 'workflows' / 'watchdog.yml').read_text()
    daily = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    import re

    def fires_in(text):
        """Every fire in a file, as minutes after midnight: "minute hours day month weekday", hours may be * or a list."""
        out = []
        for minute, hours in re.findall(r'cron: "(\d+) ([\d,]+|\*) \* \* \*"', text):
            m = int(minute)
            named = range(24) if hours == '*' else [int(h) for h in hours.split(',')]
            out.extend(m + 60 * h for h in named)
        return sorted(out)

    slots, fires = fires_in(daily), fires_in(t)
    for slot in slots:
        assert any(0 < f - slot <= 120 for f in fires), (slot, fires)   # a fire within two hours after each slot
    assert len(fires) >= 4, fires                                       # and late fires for a day that failed throughout



def _scheduled_fires(*hours, day='2026-12-21'):
    """The workflow's own scheduled runs for a day, as the API answers them."""
    return [{'id': 900 + h, 'event': 'schedule', 'created_at': f'{day}T{h:02d}:12:00Z'} for h in hours]


def _late(now, runs, run_id, event='schedule', cron='5 * * * *'):
    """watchdog.say_how_late() with the event and the run list handed to it, and what it printed."""
    import contextlib, io
    env = {'EVENT_NAME': event, 'SCHEDULE': cron, 'GITHUB_RUN_ID': str(run_id)}
    real = {k: os.environ.get(k) for k in env}
    out = io.StringIO()
    try:
        os.environ.update(env)
        with contextlib.redirect_stdout(out):
            watchdog.say_how_late(now=now, runs=runs)
    finally:
        for k, v in real.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return out.getvalue()


def test_a_fire_says_which_slot_it_was_meant_for_and_how_late_it_is():
    """Fire eleven of the day, due at 10:05Z, started at 10:12Z, with every slot so far fired: seven minutes late, and it
    says so in its own log instead of the delay being worked out afterwards from the API."""
    now = watchdog.datetime(2026, 12, 21, 10, 33, tzinfo=watchdog.timezone.utc)
    printed = _late(now, _scheduled_fires(*range(11)), run_id=910)     # 00:12Z to 10:12Z
    assert 'scheduled fire 11 of 11 today' in printed, printed
    assert 'slot 10:05Z' in printed, printed
    assert 'started 10:12Z' in printed, printed
    assert 'late by 0h07m' in printed, printed
    assert 'this is the delay' in printed, printed


def test_a_fire_that_has_dropped_slots_names_a_range_not_a_slot():
    """Five fires by 10:33Z when eleven slots had come due. Fire k is slot k only while nothing has been dropped, and on
    22 December 2026 naming one slot put the wrong one on the record twice - 00:05Z for a fire that was the 06:05Z slot.
    So when the fires cannot be matched one for one, the line prints both ends and says it cannot be pinned."""
    now = watchdog.datetime(2026, 12, 21, 10, 33, tzinfo=watchdog.timezone.utc)
    printed = _late(now, _scheduled_fires(6, 7, 8, 9, 10), run_id=910)
    assert 'scheduled fire 5 of 5 today' in printed, printed
    assert 'slot somewhere between 04:05Z and 10:05Z' in printed, printed
    assert 'late by between 0h07m and 6h07m' in printed, printed
    assert 'cannot be pinned' in printed, printed


def test_a_hand_dispatch_has_no_slot_to_be_late_for():
    printed = _late(watchdog.datetime(2026, 12, 21, 10, 33, tzinfo=watchdog.timezone.utc),
                    _scheduled_fires(6), run_id=906, event='workflow_dispatch', cron='')
    assert 'not a schedule, so it has no slot to be late for' in printed, printed


def test_a_cron_that_is_not_day_scoped_is_not_guessed_at():
    """A line pinned to a day of the month asks for one slot a month, and working that out from today's fires would be a
    guess: it is refused by name instead."""
    printed = _late(watchdog.datetime(2026, 12, 21, 10, 33, tzinfo=watchdog.timezone.utc),
                    _scheduled_fires(6), run_id=906, cron='0 6 1 * *')
    assert 'cannot turn into a slot' in printed, printed


def test_a_cron_that_names_hours_still_names_the_slot_it_was_meant_for():
    """The watchdog's line names hours rather than *, and when every slot due has fired a late fire is identifiable: fire
    three of the day is the third hour in the list, whatever the delay."""
    printed = _late(watchdog.datetime(2026, 12, 21, 10, 33, tzinfo=watchdog.timezone.utc),
                    _scheduled_fires(0, 2, 4, 6, 8, 10), run_id=904,
                    cron='5 0,2,4,6,8,10,12,14,16,18,20,22 * * *')
    assert 'scheduled fire 3 of 6 today' in printed, printed
    assert 'slot 04:05Z' in printed, printed
    assert 'started 04:12Z' in printed, printed
    assert 'late by 0h07m' in printed, printed


def test_the_workflow_hands_the_fired_cron_and_the_event_to_the_job():
    """Without these two the job cannot tell a slot from a dispatch, and a late fire goes back to being worked out by
    hand from the API afterwards."""
    workflow = (ROOT / '.github' / 'workflows' / 'watchdog.yml').read_text(encoding='utf-8')
    assert 'EVENT_NAME: ${{ github.event_name }}' in workflow, 'the workflow does not pass the event'
    assert 'SCHEDULE: ${{ github.event.schedule }}' in workflow, 'the workflow does not pass the cron that fired'


SEND, VERDICT = watchdog.SEND_STEP, watchdog.VERDICT_STEPS[0]
RUN = 49796394041


def notify_job(*steps):
    """The jobs answer GitHub gives for one run, with the notify job's steps as (name, conclusion) pairs."""
    red = any(conclusion == 'failure' for _, conclusion in steps)
    return {'jobs': [{'name': 'notify', 'conclusion': 'failure' if red else 'success',
                      'steps': [{'name': name, 'conclusion': conclusion} for name, conclusion in steps]}]}


def run_watchdog(steps, day_is_published=True):
    """watchdog.main() with GitHub faked. Returns (exit code, the notes it sent, every URL it called)."""
    calls, said = [], []

    def fake_call(url, data=None, method=None):
        calls.append(url)
        if '/jobs' in url:
            return 200, notify_job(*steps)
        if 'created=' in url:                     # the runs for today, which the dispatch decision reads
            return 200, {'workflow_runs': []}
        if '/runs?' in url:                       # the last completed run, which the sender check reads
            return 200, {'workflow_runs': [{'id': RUN, 'status': 'completed', 'conclusion': 'failure',
                                            'html_url': f'https://github.com/x/y/actions/runs/{RUN}'}]}
        if '/dispatches' in url:
            return 204, {}
        raise AssertionError(f'unexpected call {url}')

    real_call, real_tell, real_day = watchdog.call, watchdog.tell, watchdog.published_day
    watchdog.call = fake_call
    watchdog.tell = lambda topic, title, message: said.append((title, message))
    watchdog.published_day = lambda path=watchdog.PUBLISHED: (
        watchdog.datetime.now(watchdog.timezone.utc).strftime('%Y-%m-%d') if day_is_published else None)
    try:
        with patch.object(watchdog, 'deployed_date', return_value=watchdog.datetime.now(watchdog.timezone.utc).date().isoformat()):
            code = watchdog.main()
    finally:
        watchdog.call, watchdog.tell, watchdog.published_day = real_call, real_tell, real_day
    return code, said, calls


def test_a_send_that_never_left_reds_the_watchdog():
    """The one fault the sender cannot report: nothing left the building, so no alert says so."""
    code, said, _ = run_watchdog([(SEND, 'failure'), (VERDICT, 'skipped')])
    assert code == 1, code
    assert said and 'could not send its alert' in said[0][0], said
    assert str(RUN) in said[0][1], said


def test_a_verdict_red_is_not_a_sender_fault():
    """16 December: the notify job ends red because a hand published the day, and the alert was delivered. Judging the
    job's colour rather than the send step would cry wolf on the very case the split was built for."""
    code, said, _ = run_watchdog([(SEND, 'success'), (VERDICT, 'failure')])
    assert code == 0, code
    assert said == [], said


def test_a_run_from_before_the_split_is_not_judged():
    """Run 49796394041 sent its alert and went red in the same step. Its red cannot say whether the message left, so the
    watchdog says it cannot tell instead of inventing a fault."""
    code, said, _ = run_watchdog([(SEND, 'failure')])
    assert code == 0, code
    assert said == [], said


def test_a_clean_send_keeps_the_watchdog_green():
    code, said, calls = run_watchdog([(SEND, 'success'), (VERDICT, 'success')])
    assert code == 0, code
    assert said == [], said
    assert not any('/dispatches' in url for url in calls), calls


def test_a_broken_alert_can_neither_cause_a_dispatch_nor_stop_one():
    """The publish path is decided and made before the sender check runs. A broken alert reports; it never dispatches,
    and it never stops a dispatch the day needed."""
    code, said, calls = run_watchdog([(SEND, 'failure'), (VERDICT, 'skipped')], day_is_published=False)
    assert sum('/dispatches' in url for url in calls) == 1, calls
    assert code == 1, code
    assert said and 'watchdog dispatched' in said[0][0], said


def test_a_jobs_answer_that_cannot_be_read_is_not_a_fault():
    """A read that cannot be made is not something the watchdog can prove, so it says so and stays green."""
    said = []
    real_call, real_tell, real_day = watchdog.call, watchdog.tell, watchdog.published_day

    def fake_call(url, data=None, method=None):
        if '/jobs' in url:
            raise urllib.error.HTTPError(url, 502, 'bad gateway', {}, None)
        return 200, {'workflow_runs': [{'id': RUN, 'status': 'completed', 'conclusion': 'success'}]}

    watchdog.call = fake_call
    watchdog.tell = lambda topic, title, message: said.append((title, message))
    watchdog.published_day = lambda path=watchdog.PUBLISHED: watchdog.datetime.now(watchdog.timezone.utc).strftime('%Y-%m-%d')
    try:
        with patch.object(watchdog, 'deployed_date', return_value=watchdog.datetime.now(watchdog.timezone.utc).date().isoformat()):
            code = watchdog.main()
    finally:
        watchdog.call, watchdog.tell, watchdog.published_day = real_call, real_tell, real_day
    assert code == 0, code
    assert said == [], said



def test_the_watchdog_reads_the_verdict_step_the_workflow_actually_has():
    """The names are the only handle the jobs API gives. Renaming the step in the workflow without this list made every
    daily run look like one from before the split, so the one check built to catch a silent sender stopped judging - and
    said so in a line nobody reads."""
    workflow = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
    assert f'- name: {watchdog.SEND_STEP}' in workflow, watchdog.SEND_STEP
    # the first name is the one the workflow carries today; the others are the names earlier runs still have on record
    assert f'- name: {watchdog.VERDICT_STEPS[0]}' in workflow, watchdog.VERDICT_STEPS[0]


def test_stale_pages_retries_only_the_missing_stage():
    today = watchdog.datetime.now(watchdog.timezone.utc).date().isoformat()
    old = '2000-01-01'
    for built, active, expected in [(today, False, ['pages.yml']), (old, False, ['daily.yml']), (today, True, [])]:
        sent = []
        def fake(url, data=None):
            if url.endswith('/dispatches'):
                assert data == {'ref': 'main'}
                sent.append(url.split('/')[-2])
                return 204, {}
            return 200, {'workflow_runs': [{'status': 'queued' if active else 'completed',
                                            'created_at': today, 'conclusion': 'success'}]}
        with patch.multiple(watchdog, published_day=lambda: today, deployed_date=lambda: old,
                            site_date=lambda: built, call=fake, tell=lambda *args: None):
            assert watchdog.check_and_dispatch() == 0
        assert sent == expected, sent


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
