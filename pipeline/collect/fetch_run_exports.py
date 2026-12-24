"""Put the run of record's own working set in data/exports, so the documents can be rebuilt outside the daily run.

The Power BI guide states figures from the run's exports (`data/exports`), which are not committed: the catalogue export
alone is 2.5 MB and the whole set is rebuilt every day. A machine that has never run the pipeline therefore cannot
rebuild the guide, and a check that guesses whether the committed guide is stale is not worth having.

So the docs workflow fetches the artifact the daily refresh already keeps, `daily-data-<run id>`, and unpacks it. What
comes back is the same set of files the refresh built the guide from, which is what makes the rebuild in
`check_guide_rebuild.py` a real comparison instead of an approximation.

  python pipeline/collect/fetch_run_exports.py              the newest artifact the repository holds
  python pipeline/collect/fetch_run_exports.py --run 1234   a named run's artifact

Reads GH_TOKEN (or GITHUB_TOKEN) from the environment. Fails with the reason when there is nothing to fetch: a check
that cannot get its inputs has not passed.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = os.environ.get('GITHUB_REPOSITORY', 'AdhamrEDA11/skills-gap-courses-vs-jobs')
API = 'https://api.github.com'


def token():
    value = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not value:
        raise SystemExit('fetch_run_exports: no GH_TOKEN or GITHUB_TOKEN in the environment, so the run\'s exports '
                         'cannot be fetched and the documents cannot be rebuilt here')
    return value


class _NoAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Drop the token when GitHub redirects to storage.

    An artifact download answers 302 to a signed URL on another host, and that URL rejects a request that also carries
    our bearer token. Following the redirect with the header still attached fails with 401, which is what this hit the
    first time it ran.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        follow = super().redirect_request(req, fp, code, msg, headers, newurl)
        if follow is not None and not newurl.startswith(API):
            follow.remove_header('Authorization')
        return follow


_OPENER = urllib.request.build_opener(_NoAuthOnRedirect)


def call(path, accept='application/vnd.github+json'):
    request = urllib.request.Request(f'{API}{path}', headers={
        'Authorization': f'Bearer {token()}', 'Accept': accept, 'X-GitHub-Api-Version': '2022-11-28'})
    with _OPENER.open(request, timeout=60) as response:
        return response.read()


def landed_commit(run_id):
    """The commit the run's data landed as: the newest "Daily data" commit on main since the run started.

    The stamp names the data commit, because that is the commit that identifies the data, and this record is compared with
    it (pipeline/docs/check_stamp_commit.py). Until 16 December 2026 this looked for "Daily site" instead, so on run
    49709566989 the record said 7014d6a (the pages commit) while the stamp said b2c3351 (the data commit) and the docs-pdf
    workflow failed the push on a stamp that was right.

    A run whose data commit found nothing to commit leaves no "Daily data" commit at all, and then the pages commit is
    the only commit it made, so that is the answer.
    """
    try:
        run = json.loads(call(f'/repos/{REPO}/actions/runs/{run_id}'))
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError):
        return ''
    started = run.get('created_at') or ''
    if not started:
        return ''
    commits = json.loads(call(f'/repos/{REPO}/commits?sha=main&since={started}&per_page=50'))
    found = {}
    for commit in commits:
        message = (commit.get('commit', {}).get('message') or '').splitlines()[0]
        for kind in ('Daily data', 'Daily site'):
            if message.startswith(kind) and kind not in found:
                found[kind] = commit.get('sha') or ''
    return found.get('Daily data') or found.get('Daily site') or ''


def artifact(run=None):
    """(id, name, created_at) of the daily-data artifact to use."""
    artifacts = json.loads(call(f'/repos/{REPO}/actions/artifacts?per_page=100'))['artifacts']
    daily = [a for a in artifacts if a['name'].startswith('daily-data-') and not a['expired']]
    if run is not None:
        daily = [a for a in daily if a['name'] == f'daily-data-{run}']
    if not daily:
        raise SystemExit('fetch_run_exports: the repository holds no unexpired daily-data artifact'
                         + (f' for run {run}' if run is not None else '')
                         + ', so the documents cannot be rebuilt from the run they describe')
    return max(daily, key=lambda a: a['created_at'])


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    run = None
    if '--run' in argv:
        run = int(argv[argv.index('--run') + 1])
    chosen = artifact(run)
    payload = call(f'/repos/{REPO}/actions/artifacts/{chosen["id"]}/zip', accept='application/vnd.github+json')
    archive = zipfile.ZipFile(BytesIO(payload))
    wanted = [n for n in archive.namelist() if n.startswith(('exports/', 'history/'))]
    if not wanted:
        raise SystemExit(f'fetch_run_exports: {chosen["name"]} holds no exports/ or history/ directory, so it is not '
                         'the artifact this check needs')
    for name in wanted:
        target = ROOT / 'data' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(name))
    # The artifact keeps the course-skill table in history/ and leaves it out of exports/, which the pipeline has always
    # done. The guide reads it from exports, so put the run's block there: same rows, same file the run built with.
    hist = ROOT / 'data' / 'history' / 'fact_course_skill.csv'
    if hist.exists() and not (ROOT / 'data' / 'exports' / 'fact_course_skill.csv').exists():
        import csv
        with open(hist, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        if rows and 'run_date' in rows[0]:
            run_date = max(str(r['run_date']) for r in rows)
            rows = [r for r in rows if str(r['run_date']) == run_date]
        with open(ROOT / 'data' / 'exports' / 'fact_course_skill.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f'fetch_run_exports: data/exports/fact_course_skill.csv from the run block ({len(rows):,} rows)')

    # Which run this set belongs to, written beside it: the documents built here describe that run's data, so their
    # first page names it rather than the rebuild. Without this a rebuild published PDFs whose page one named the
    # rebuild's own run id, which on 12 December 2026 was how the release came to say three different runs at once.
    wr = chosen.get('workflow_run') or {}
    run_id = str(wr.get('id') or chosen['name'].rsplit('-', 1)[-1])
    # The commit to name is the one the run published its pages in, not the one it started from: the start commit holds
    # the previous day's tree, so a reader who opened it would find nothing of the day the page states. The run commits
    # its pages as "Daily site <date>"; that commit on main inside the run's window is the one to name.
    sha = landed_commit(run_id) or wr.get('head_sha') or ''
    run_date = ''
    run_log = ROOT / 'data' / 'history' / 'pipeline_run.csv'
    if run_log.exists():
        import csv
        with open(run_log, newline='', encoding='utf-8') as f:
            days = [r.get('run_date') or '' for r in csv.DictReader(f)]
        run_date = max((d for d in days if d), default='')
    (ROOT / 'data' / 'exports' / 'published_run.json').write_text(json.dumps(
        {'run_id': run_id, 'sha': sha, 'run_date': run_date,
         'artifact': chosen['name'], 'artifact_created_at': chosen['created_at']}, indent=1) + '\n', encoding='utf-8')
    exports = sum(1 for n in wanted if n.startswith('exports/'))
    print(f'fetch_run_exports: {chosen["name"]} ({chosen["created_at"]}): {exports} export file(s) and '
          f'{len(wanted) - exports} history file(s) into data/')
    print(f'fetch_run_exports: the documents describe run {run_id} at commit {sha or "(not stated)"}, '
          f'data through {run_date}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
