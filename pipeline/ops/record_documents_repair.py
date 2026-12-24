import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Correct the record's documents answer from the published run itself, and name the build that replaced a failed one.

On 16 December 2026 the live page read "Documents built from the 2026-12-16 data (run 49709566989)" while that run's
documents job had failed its own check and the PDFs a reader downloads had been rebuilt by docs-pdf run 49734365067 at
06:23 UTC. Two faults put it there:

  * site/last_attempt.json lost the failure, because the 05:47 slot's no-refresh run overwrote the day's record with
    documents_conclusion "skipped" - which reads like an answer and is not one. notify.py now keeps the day's answer
    across the skips that follow it;
  * the documents line was written before the run knew how its documents job ended, and nothing rewrote it afterwards.

This module supplies the two facts that fix both, from GitHub rather than from the record's own say-so: the published
run's documents job conclusion, and the later docs-pdf build that replaced the set when that job failed. notify.py calls
reconcile() on every run, and the pages are restamped from the result by the same commit step (last_attempt
--stamp-site). Nothing here writes a page or pushes one: the docs workflow is held to never pushing during a refresh, and
that guard stays.

Nothing is recorded when the day's documents job passed, and an API answer that cannot be read leaves the record exactly
as it was rather than guessing.

  python pipeline/ops/record_documents_repair.py          reconcile the record now and print what changed
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import last_attempt  # noqa: E402

API = 'https://api.github.com'
DOCS_WORKFLOW = 'docs.yml'


def _get(url, token=None, opener=None):
    opener = opener or urllib.request.urlopen
    token = token if token is not None else (os.environ.get('GH_TOKEN') or '')
    if not token and opener is urllib.request.urlopen:
        raise RuntimeError('no GH_TOKEN, so GitHub cannot be asked')
    headers = {'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, headers=headers)
    with opener(req, timeout=30) as response:
        return json.loads(response.read().decode('utf-8'))


def _repo():
    return os.environ.get('GITHUB_REPOSITORY') or 'AdhamrEDA11/skills-gap-courses-vs-jobs'


def published_run(run, opener=None):
    """The run itself: when it started, and what its documents job concluded."""
    return _get(f'{API}/repos/{_repo()}/actions/runs/{run}', opener=opener)


def documents_conclusion(run, opener=None):
    """'success', 'failure', or None when the run or its documents job cannot be read."""
    try:
        jobs = _get(f'{API}/repos/{_repo()}/actions/runs/{run}/jobs?per_page=100', opener=opener).get('jobs') or []
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as error:
        print(f'the documents job of run {run} could not be read: {error}')
        return None
    for job in jobs:
        if (job.get('name') or '').strip() == 'documents':
            return (job.get('conclusion') or '').strip() or None
    return None


def repair_build(after, opener=None):
    """The newest successful docs-pdf run that started after `after`, as the record names a repair, or None."""
    try:
        listed = _get(f'{API}/repos/{_repo()}/actions/workflows/{DOCS_WORKFLOW}/runs?status=success&per_page=20',
                      opener=opener).get('workflow_runs') or []
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as error:
        print(f'the docs-pdf builds could not be listed: {error}')
        return None
    when = (after.get('created_at') or '').strip()
    best = None
    for run in listed:
        started = (run.get('created_at') or '').strip()
        if not started or (when and started <= when):
            continue
        if best is None or started > (best.get('created_at') or ''):
            best = run
    if not best:
        return None
    stamp = (best.get('created_at') or '').replace('T', ' ').replace('Z', '')
    display = ''
    try:
        import time
        display = time.strftime('%d %B %Y, %H:%M UTC', time.strptime(stamp, '%Y-%m-%d %H:%M:%S')).lstrip('0')
    except ValueError:
        display = stamp
    return {'run': str(best.get('id') or ''), 'at': (best.get('created_at') or ''), 'at_display': display,
            'after_run': str((after.get('id') or '')), 'kind': 'pdf',
            'run_url': best.get('html_url') or ''}


def reconcile(record, opener=None):
    """The record with its documents answer corrected from the published run, and a repair named when there is one."""
    if not isinstance(record, dict):
        return record
    published = str((record.get('last_publication') or {}).get('run') or '').strip()
    if not published:
        return record
    conclusion = documents_conclusion(published, opener=opener)
    if conclusion in ('success', 'failure'):
        if (record.get('documents_conclusion') != conclusion
                or str(record.get('documents_conclusion_run') or '') != published):
            print(f'the record said documents {record.get("documents_conclusion")!r} for run '
                  f'{record.get("documents_conclusion_run")!r}; run {published} itself says {conclusion!r}')
            record['documents_conclusion'] = conclusion
            record['documents_conclusion_run'] = published
            record['documents_conclusion_from'] = f'the documents job of run {published}, read from GitHub'
    if record.get('documents_conclusion') != 'failure' or record.get('documents_repair'):
        return record
    try:
        run = published_run(published, opener=opener)
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as error:
        print(f'run {published} could not be read, so no repair is named: {error}')
        return record
    repair = repair_build(run, opener=opener)
    if repair:
        print(f'a later docs-pdf build replaced the documents: run {repair["run"]} at {repair["at_display"]}')
        record['documents_repair'] = repair
    return record


def main():
    record = last_attempt.read()
    if not record:
        print(f'no record at {last_attempt.RECORD}, so there is nothing to reconcile')
        return 0
    before = json.dumps(record, sort_keys=True)
    record = reconcile(record)
    if json.dumps(record, sort_keys=True) == before:
        print('the record already agrees with the published run')
        return 0
    last_attempt.write(record)
    changed = last_attempt.stamp_documents()
    print(f'reconciled the record and restamped {len(changed)} page(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
