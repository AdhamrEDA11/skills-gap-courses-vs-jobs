"""Read finalized GitHub jobs and the release before reconciling the attempt footer."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import os
import re
import subprocess
from urllib.error import HTTPError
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


def earlier_publication(date, get):
    """Recover a publication for older records by finding a same-day attempt with a green Pages deploy."""
    history = subprocess.check_output(['git', 'log', '-40', '--format=%H', '--', 'site/last_attempt.json'],
                                      cwd=LA.ROOT, text=True).splitlines()
    seen = set()
    for sha in history:
        old = json.loads(subprocess.check_output(['git', 'show', f'{sha}:site/last_attempt.json'], cwd=LA.ROOT))
        run = str(old.get('run') or '')
        if old.get('data_through') != date or old.get('outcome') != LA.OK or not run.isdecimal() or run in seen:
            continue
        seen.add(run)
        jobs = get(f'actions/runs/{run}/jobs?per_page=100')['jobs']
        if any(j['name'] == 'deploy / deploy' and j['conclusion'] == 'success' for j in jobs):
            return {'run': run, 'run_date': date, 'run_url': old.get('run_url'), 'raw_backup': old.get('raw_backup')}
    return None


def enrich(record, get):
    updates = evidence(record, get)
    if record.get('refresh') == 'skipped':
        updates['raw_backup'] = 'not attempted'
    date = record.get('data_through')
    publication = record.get('last_publication') or (earlier_publication(date, get) if date else None)
    if publication:
        pub_run, pub_day = publication['run'], publication['run_date']
        facts = updates if pub_run == record['run'] else evidence({'run': pub_run}, get)
        updates['last_publication'] = {**publication, **{k: facts[k] for k in
            ('workflow_conclusion', 'refresh_conclusion', 'documents_conclusion') if k in facts}}
        repair = facts.get('documents_rebuild_run')
        updates['documents_repair'] = {'run': repair, 'data_run': pub_run, 'run_date': pub_day} if repair else None
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', pub_day) and pub_run.isdecimal():
            try:
                raw = get(f'releases/tags/raw-{pub_day}-{pub_run}')
            except HTTPError as exc:
                if exc.code != 404:
                    raise
            else:
                names = {a['name'] for a in raw.get('assets', [])}
                if {f'{pub_day}.db.gz.enc', f'{pub_day}.json'} <= names:
                    updates['last_publication'].update(raw_backup='kept', raw_backup_url=raw['html_url'])
    return updates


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
        updates = enrich(record, get)
        if updates:
            LA.write({**record, **updates})
            print('Finalized result read from GitHub for run', record['run'])


if __name__ == '__main__':
    main()
