#!/usr/bin/env python3
"""Dispatch the daily refresh when the day has no run yet, and say so on the ntfy topic.

Run by .github/workflows/watchdog.yml shortly after the first two cron slots of daily.yml. GitHub's
scheduler drops and delays cron fires: between 3 and 5 December 2026 nine slots were expected and four
fires arrived, and on 5 December the 01:17Z slot never fired at all. This job is the in-repo backstop, so
a dropped cron cannot leave the site a day behind without anyone noticing.

It reads the workflow's runs for the current UTC date and dispatches daily.yml only when none of them has
succeeded and none is still running. A second fire of this job therefore sees the dispatched run and does
nothing, and the same-day guard in pipeline/run.py makes any extra run a no-op. It fires after each of the
three daily slots and once late in the day, so a dropped slot or a run that failed all day still ends with an
attempt and a note. If the watchdog itself cannot check or dispatch, it says so on the topic and exits 1
rather than dying quietly.

What it cannot cover: a day when GitHub drops every daily slot and every watchdog fire too. Then nothing here runs, and
nothing here can report it. That case is covered from outside the repository, by an external reader that reads the
published run once a day and asks whether the day fired at all, so a total silence is noticed by something the scheduler
cannot silence. The two are one arrangement, and the record keeps them together: the watchdog covers a dropped slot, the
external reader covers a dropped day.

Environment: GH_TOKEN (the workflow token, needs actions:write), REPO, NTFY_TOPIC (optional; the note is
skipped when it is unset). Nothing here reads or writes project data.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = 'https://api.github.com'
REPO = os.environ.get('REPO', 'AdhamrEDA11/skills-gap-courses-vs-jobs')
TOKEN = os.environ.get('GH_TOKEN', '')
WORKFLOW = 'daily.yml'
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
    if day == today:
        print(f'the published manifest already carries {today}, so no dispatch is needed')
        return 0
    status, page = call(f'{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?created={today}&per_page=50')
    runs = page.get('workflow_runs') or []
    dispatch, reason = needs_dispatch(runs, today)
    print(f'{len(runs)} run(s) for {today}; {reason}')
    if not dispatch:
        return 0
    status, _ = call(f'{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches', {'ref': 'main'})
    print(f'dispatched {WORKFLOW} on main, HTTP {status}')
    tell(os.environ.get('NTFY_TOPIC', '').strip(), 'Skills gap: watchdog dispatched the daily run',
         f'No daily refresh had run for {today} by {datetime.now(timezone.utc).strftime("%H:%M")}Z, '
         f'so the watchdog dispatched one. Reason: {reason}.')
    return 0


def main():
    """A watchdog that dies silently is the failure it exists to catch: any error is posted, then the job goes red."""
    try:
        return check_and_dispatch()
    except Exception as e:
        print(f'watchdog failed: {type(e).__name__}: {e}', flush=True)
        tell(os.environ.get('NTFY_TOPIC', '').strip(), 'Skills gap: the watchdog itself failed',
             f'The watchdog could not read today\'s runs or dispatch one ({type(e).__name__}: {e}), so nothing was '
             f'dispatched and a missing daily run would go unnoticed. Check the daily-watchdog run.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
