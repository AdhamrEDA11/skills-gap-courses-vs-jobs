import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Dispatch the daily refresh when the day has no run yet, and say so on the ntfy topic.

Run by .github/workflows/watchdog.yml shortly after the first two cron slots of daily.yml. GitHub's
scheduler drops and delays cron fires: between 3 and 5 December 2026 nine slots were expected and four
fires arrived, and on 5 December the 01:17Z slot never fired at all. This job is the in-repo backstop, so
a dropped cron cannot leave the site a day behind without anyone noticing.

It reads the workflow's runs for the current UTC date and dispatches daily.yml only when none of them has
succeeded and none is still running. A second fire of this job therefore sees the dispatched run and does
nothing, and the same-day guard in pipeline/ops/run.py makes any extra run a no-op. It fires after each of the
three daily slots and once late in the day, so a dropped slot or a run that failed all day still ends with an
attempt and a note. If the watchdog itself cannot check or dispatch, it says so on the topic and exits 1
rather than dying quietly.

What it cannot cover: a day when GitHub drops every daily slot and every watchdog fire too. Then nothing here runs, and
nothing here can report it. That case is covered from outside the repository, by an external reader that reads the
published run once a day and asks whether the day fired at all, so a total silence is noticed by something the scheduler
cannot silence. The two are one arrangement, and the record keeps them together: the watchdog covers a dropped slot, the
external reader covers a dropped day.

It also reads the most recent daily run's send step, because the alert is the only thing that tells a person a day went
wrong: a send that never left makes every other fault invisible, and it is the one failure the sender cannot report. This
job is a second runner, so it is the one place that can see a silent sender without asking the sender. It reports that and
goes red. It never dispatches on it: the dispatch above has already been decided and made before this check runs, so a
broken alert can neither cause a run nor stop one.

Each run also states how late it is: EVENT_NAME and SCHEDULE (the cron that fired) are turned into the slot this
fire was meant for and the delay between that slot and this run's start, with the difference stated when the figure is an
upper bound rather than the delay. It is printed, never acted on.

Environment: GH_TOKEN (the workflow token, needs actions:write), REPO, NTFY_TOPIC (optional; the note is
skipped when it is unset), EVENT_NAME and SCHEDULE (from the workflow, empty on a hand dispatch), GITHUB_RUN_ID.
Nothing here reads or writes project data.
"""
import json
from run import deployed_date, site_date
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, time as dtime, timedelta, timezone

API = 'https://api.github.com'
REPO = os.environ.get('REPO', 'AdhamrEDA11/skills-gap-courses-vs-jobs')
TOKEN = os.environ.get('GH_TOKEN', '')
WORKFLOW = 'daily.yml'
WATCHDOG = 'watchdog.yml'
LIVE = ('queued', 'in_progress', 'waiting', 'requested', 'pending')


def needs_dispatch(runs, today):
    """(True, reason) when no run created today has succeeded or is still going."""
    for r in runs:
        if (r.get('created_at') or '')[:10] != today:
            continue
        if (r.get('status') or '') in LIVE:
            return False, f"run {r.get('id')} is still {r.get('status')}"
        if (r.get('conclusion') or '') == 'success':
            return False, f"run {r.get('id')} already succeeded"
    return True, 'no successful or in-progress run for today'


def slots_for_day(cron, day):
    """The slots a day-scoped cron asks for on that day, in order, or None when the line is not that form.

    Read: a minute, then either * or a comma list of hours, then * in the three date fields. That is the shape of every
    schedule in this repository, and anything else is refused rather than guessed at."""
    fields = (cron or '').split()
    if len(fields) != 5:
        return None
    minute, hours, dom, month, dow = fields
    if dom != '*' or month != '*' or dow != '*' or not minute.isdigit():
        return None
    if hours == '*':
        wanted = range(24)
    else:
        try:
            wanted = sorted({int(h) % 24 for h in hours.split(',') if h.strip()})
        except ValueError:
            return None
    return [datetime.combine(day, dtime(h, int(minute) % 60), tzinfo=timezone.utc) for h in wanted]


def say_how_late(now=None, runs=None):
    """Say which slot this fire was meant for and how late it is, as a fact in the run rather than a deduction later.

    GitHub hands a scheduled run the cron that fired and nothing else: it never says which occurrence a late fire belongs
    to. For an hourly cron the mapping is recoverable from the fires themselves. If the workflow has fired once for every
    slot that has come due, fire k is slot k and the difference is the delay. If fewer have fired than were due, a dropped
    fire would make the true delay smaller, so the figure is an upper bound - and both cases say which one they are,
    because a number whose meaning is unstated is the kind of evidence that caused this. It reads only, never fails a run,
    and never dispatches."""
    event = os.environ.get('EVENT_NAME', '').strip()
    cron = os.environ.get('SCHEDULE', '').strip()
    run_id = os.environ.get('GITHUB_RUN_ID', '').strip()
    if event != 'schedule':
        print(f'this fire came from {event or "no event"}, not a schedule, so it has no slot to be late for')
        return 0
    now = now or datetime.now(timezone.utc)
    today = now.strftime('%Y-%m-%d')
    slots = slots_for_day(cron, now.date())
    if not slots:
        print(f'the schedule that fired is "{cron}", which this cannot turn into a slot; only a cron of the form '
              '"minute hours * * *" is read')
        return 0
    if now < slots[0]:
        print(f'this fire came before today\'s first slot ({slots[0].strftime("%H:%M")}Z), so it belongs to '
              'yesterday\'s schedule and no slot is worked out for it')
        return 0
    if runs is None:
        _, page = call(f'{API}/repos/{REPO}/actions/workflows/{WATCHDOG}/runs?created={today}&per_page=50')
        runs = page.get('workflow_runs') or []
    todays = sorted((r for r in runs if (r.get('event') or '') == 'schedule'
                     and (r.get('created_at') or '')[:10] == today),
                    key=lambda r: r.get('created_at') or '')
    if not todays:
        print("this fire is not in the workflow's own run list yet, so the slot it belongs to cannot be worked out")
        return 0
    index = next((i for i, r in enumerate(todays, 1) if str(r.get('id')) == run_id), len(todays))
    started_at = next((r.get('created_at') for r in todays if str(r.get('id')) == run_id), None)
    started = (datetime.strptime(started_at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
               if started_at else now)
    due = sum(1 for when in slots if when <= now)

    def late(when):
        mins = max(int((started - when).total_seconds() // 60), 0)
        return divmod(mins, 60)

    if len(todays) == due:
        # every slot that has come due fired, so fire k is slot k and the difference is the delay
        slot = slots[min(index, len(slots)) - 1]
        hours, mins = late(slot)
        print(f'scheduled fire {index} of {len(todays)} today: slot {slot.strftime("%H:%M")}Z, started '
              f'{started.strftime("%H:%M")}Z, late by {hours}h{mins:02d}m (every slot due has fired, so this is the '
              'delay)', flush=True)
        least = (hours, mins)
    else:
        # fewer fires than slots due: fire k is somewhere between slot k and the last slot that has come due, and naming
        # one of them would be a guess dressed as a fact. Both ends are printed, so the delay is a range, not a number.
        first = slots[min(index, len(slots)) - 1]
        last = slots[min(due, len(slots)) - 1]
        lo_h, lo_m = late(last)
        hi_h, hi_m = late(first)
        print(f'scheduled fire {index} of {len(todays)} today: slot somewhere between {first.strftime("%H:%M")}Z and '
              f'{last.strftime("%H:%M")}Z, started {started.strftime("%H:%M")}Z, late by between {lo_h}h{lo_m:02d}m '
              f'and {hi_h}h{hi_m:02d}m ({due - len(todays)} of the {due} slots this cron asks for today have not '
              'fired, so the slot cannot be pinned)', flush=True)
        least = (lo_h, lo_m)
    if least[0] * 60 + least[1] > 90:
        print(f'::warning::this watchdog fire landed at least {least[0]}h{least[1]:02d}m after the earliest slot it '
              'could have been for', flush=True)
    return 0


PUBLISHED = 'data/published/manifest.json'


def published_day(path=PUBLISHED):
    """The day the published manifest carries, or None when it cannot be read.

    The watchdog asked only whether a run had succeeded, which is the wrong question: on 16 December 2026 the scheduled
    slot failed, a dispatch published the day, and the 05:47 slot skipped over it and went green. A run's colour says
    nothing about whether the site is a day behind. The published manifest does, and it is what this job exists to keep
    current - so a day it already carries needs no dispatch, whatever the runs say."""
    try:
        with open(path, encoding='utf-8') as f:
            day = json.load(f).get('run_date')
    except (OSError, ValueError, AttributeError):
        return None
    return str(day).strip() or None


def call(url, data=None, method=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 method=method or ('POST' if data is not None else 'GET'),
                                 headers={'Authorization': f'Bearer {TOKEN}',
                                          'Accept': 'application/vnd.github+json',
                                          'Content-Type': 'application/json',
                                          'User-Agent': 'skills-gap-watchdog/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode()
        return r.status, (json.loads(body) if body.strip() else {})


def tell(topic, title, message):
    if not topic:
        print('NTFY_TOPIC is not set, so no watchdog note is sent.')
        return
    body = {'topic': topic, 'title': title, 'message': message, 'priority': 4,
            'tags': ['alarm_clock'], 'click': f'https://github.com/{REPO}/actions'}
    try:
        with urllib.request.urlopen(urllib.request.Request(
                'https://ntfy.sh', data=json.dumps(body).encode(),
                headers={'Content-Type': 'application/json', 'User-Agent': 'skills-gap-watchdog/1.0'}),
                timeout=30) as r:
            print(f'ntfy answered HTTP {r.status}')
    except Exception as e:                      # a dead topic must not hide the dispatch
        print(f'watchdog note failed: {type(e).__name__}', flush=True)


def check_and_dispatch():
    """Read today's runs and dispatch daily.yml when none succeeded and none is still going."""
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    day = published_day()
    target = WORKFLOW
    if day == today:
        live = deployed_date()
        if live == today:
            print(f'Pages and the manifest agree on {today}')
            return 0
        if not live or live > today:
            raise RuntimeError(f'Cannot confirm an older Pages date ({live!r}). Check the deployment.')
        # Retry delivery only if the committed site is already current. Otherwise
        # the daily preflight must repair the unfinished build first.
        if site_date() == today:
            target = 'pages.yml'
    status, page = call(f'{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?created={today}&per_page=50')
    runs = page.get('workflow_runs') or []
    if day == today:
        if target == 'pages.yml':
            _, pages = call(f'{API}/repos/{REPO}/actions/workflows/pages.yml/runs?per_page=20')
            runs = runs + pages['workflow_runs']
        if any(r.get('status') in LIVE for r in runs):
            print('A refresh or deployment is active. Check Pages on the next watchdog run.')
            return 0
        reason = f'Pages shows {live} and the manifest shows {today}'
    else:
        dispatch, reason = needs_dispatch(runs, today)
        print(f'{len(runs)} run(s) for {today}; {reason}')
        if not dispatch:
            return 0
    status, _ = call(f'{API}/repos/{REPO}/actions/workflows/{target}/dispatches', {'ref': 'main'})
    print(f'dispatched {target} on main, HTTP {status}')
    tell(os.environ.get('NTFY_TOPIC', '').strip(), f'Skills gap: watchdog dispatched {target}',
         f'{today} UTC. '
         f'{reason}.')
    return 0


SEND_STEP = 'Send the run result to the ntfy topic'
# The verdict step's name, and the name it had before 19 December 2026, when the verdict stopped failing a run over a day
# that was published. Both are read: renaming the step in the workflow without this list would have made every daily run
# look like one from before the split, and a sender that never left would have gone unreported by the one check built to
# catch it. tests/test_watchdog.py pins this list to the workflow's own step names.
VERDICT_STEPS = ('Fail the run only when the day it skipped over is not published',
                 'Fail the run when a hand published the day the run skipped over')


def sender_fault():
    """(True, detail) when the last completed daily run's alert never left, (False, why) otherwise.

    The send step alone is judged. A red notify job is not enough: since 16 December 2026 the job also carries a verdict
    step, and a red there means something other than the alert - the alert was delivered. A run from before that split
    carries the send and the verdict in one step, so its red cannot say whether the message left, and it is not judged
    rather than guessed at. Nothing here writes: it reads two answers from GitHub and returns."""
    _, page = call(f'{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?per_page=10')
    runs = [r for r in (page.get('workflow_runs') or [])
            if (r.get('status') or '') == 'completed' and (r.get('conclusion') or '')]
    if not runs:
        return False, 'there is no completed daily run to read yet'
    run = runs[0]
    rid = run.get('id')
    _, jobs = call(f'{API}/repos/{REPO}/actions/runs/{rid}/jobs?per_page=50')
    job = next((j for j in (jobs.get('jobs') or []) if (j.get('name') or '') == 'notify'), None)
    if job is None:
        return False, f'run {rid} has no notify job to read'
    steps = {s.get('name'): (s.get('conclusion') or '') for s in (job.get('steps') or [])}
    if not any(name in steps for name in VERDICT_STEPS):
        return False, (f'run {rid} has no verdict step this watchdog knows, so its red cannot say whether the alert left; '
                       'the next run will')
    if steps.get(SEND_STEP) == 'failure':
        return True, (f'the alert for run {rid} did not leave: the step "{SEND_STEP}" failed, so a day that went wrong '
                      f'reached nobody. {run.get("html_url") or ""}').strip()
    return False, f'run {rid} delivered its alert ("{SEND_STEP}" {steps.get(SEND_STEP) or "missing"})'


def report_sender_fault():
    """Red the watchdog when the last daily run could not deliver its alert. Reports only, and never dispatches."""
    fault, detail = sender_fault()
    if not fault:
        print(f"the last daily run's alert: {detail}", flush=True)
        return 0
    print(f'::error::ALERT NOT DELIVERED for the last daily run: {detail}', flush=True)
    tell(os.environ.get('NTFY_TOPIC', '').strip(), 'Skills gap: the last daily run could not send its alert',
         f'{detail} This note comes from the watchdog, not from the daily run, and it repeats at each watchdog fire '
         f'until that step passes.')
    return 1


def main():
    """A watchdog that dies silently is the failure it exists to catch: any error is posted, then the job goes red."""
    # First, and never able to stop anything: how late this fire is, so the delay is a fact in the run. A read that
    # cannot be made is printed and left alone; the dispatch decision below does not depend on it.
    try:
        say_how_late()
    except Exception as e:
        print(f'how late this fire is could not be worked out: {type(e).__name__}: {e}', flush=True)
    try:
        code = check_and_dispatch()
    except Exception as e:
        print(f'watchdog failed: {type(e).__name__}: {e}', flush=True)
        tell(os.environ.get('NTFY_TOPIC', '').strip(), 'Skills gap: the watchdog itself failed',
             f'The watchdog could not read today\'s runs or dispatch one ({type(e).__name__}: {e}), so recovery could not be confirmed. '
             f'Check the daily-watchdog run.')
        return 1
    # After the publish decision, never before it: a broken alert must not be able to cause a run or stop one. A read
    # that cannot be made is not a fault it can prove, so it is printed and left alone.
    try:
        fault = report_sender_fault()
    except Exception as e:
        print(f"the last daily run's alert could not be read: {type(e).__name__}: {e}", flush=True)
        fault = 0
    return code or fault


if __name__ == '__main__':
    sys.exit(main())
