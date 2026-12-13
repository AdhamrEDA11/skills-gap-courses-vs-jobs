"""Read finalized GitHub jobs and the release before reconciling the attempt footer."""
import json
import os
import re
from urllib.request import Request, urlopen

import last_attempt as LA


def evidence(record, get):
    run_id = str(record.get('run', ''))
    if not run_id.isdecimal():
        return {}
    run = get(f'actions/runs/{run_id}')
    if run.get('status') != 'completed' or run.get('conclusion') not in ('success', 'failure', 'cancelled', 'timed_out'):
        return {}
    jobs = {j['name']: j['conclusion'] for j in get(f'actions/runs/{run_id}/jobs?per_page=100')['jobs']}
    out = dict(workflow_conclusion=run['conclusion'], refresh_conclusion=jobs.get('refresh'),
               documents_conclusion=jobs.get('documents'), documents_rebuild_run=None)
    if jobs.get('documents') != 'failure' or jobs.get('refresh') != 'success':
        return out
    release = get('releases/tags/docs-pdf')
    if not re.search(rf'\bby run {run_id}\b', release.get('body') or ''):
        return out
    asset = next((a for a in release['assets'] if a['name'] == '00_summary.pdf'), {})
    updated = asset.get('updated_at')
    if not updated:
        return out
    candidates = get('actions/workflows/docs.yml/runs?status=success&per_page=10')['workflow_runs']
    for candidate in candidates:
        if not candidate['created_at'] <= updated <= candidate['updated_at'] or candidate['created_at'] <= run['created_at']:
            continue
        jobs = get(f'actions/runs/{candidate["id"]}/jobs?per_page=100')['jobs']
        if any(s['name'] == 'Publish the PDFs as release assets' and s['conclusion'] == 'success'
               and s['started_at'] <= updated <= s['completed_at']
               for j in jobs for s in j.get('steps', [])):
            out['documents_rebuild_run'] = str(candidate['id'])
            break
    return out


def main():
    repo = os.environ['GITHUB_REPOSITORY']
    token = os.environ.get('GH_TOKEN')
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'skills-gap-attempt-reconcile'}
    if token:
        headers['Authorization'] = f'Bearer {token}'

    def get(path):
        with urlopen(Request(f'https://api.github.com/repos/{repo}/{path}', headers=headers), timeout=20) as resp:
            return json.load(resp)

    record = LA.read()
    if record:
        updates = evidence(record, get)
        if updates:
            LA.write({**record, **updates})
            print('Finalized result read from GitHub for run', record['run'])


if __name__ == '__main__':
    main()
