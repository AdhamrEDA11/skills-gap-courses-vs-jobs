#!/usr/bin/env python3
"""Send the result of a refresh run to the n8n webhook, which turns it into one ntfy message.

Run as the last job of daily.yml, after the refresh job, whatever its result:
  REFRESH_RESULT=success|failure|skipped  (the refresh job's result)
  SKIPPED=true|false                      (the same-day guard's output)
  N8N_WEBHOOK_URL=https://.../webhook/...  (repository secret; the job is skipped when it is unset)

The numbers come from the exports committed by the run itself. On a failure they are left out, because the checkout
may still hold the previous day's files. Nothing here can change the data: it reads three CSVs and posts one JSON body.
"""
import csv, json, os, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / 'data' / 'exports'
RUN_URL = (f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'AdhamrEDA11/skills-gap-courses-vs-jobs')}"
           f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")


def rows(name):
    p = EX / name
    if not p.exists():
        return []
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def numbers():
    fam = rows('mart_family_summary.csv')
    jobs = sum(int(r['all_jobs']) for r in fam) if fam else 0
    courses = len(rows('stg_course.csv'))
    checks = rows('model_verification.csv')
    passed = sum(1 for r in checks if (r.get('result') or '').strip().lower() in ('pass', 'ok', 'true', '1'))
    statuses = rows('pipeline_run.csv')
    bad = sorted({r['source'] for r in statuses if (r.get('status') or '').strip() not in ('ok', 'ok,ok')})
    return {
        'postings': jobs,
        'courses': courses,
        'checks_passed': passed,
        'checks_total': len(checks),
        'sources_not_ok': ', '.join(bad) if bad else 'none',
    }


def main():
    url = os.environ.get('N8N_WEBHOOK_URL', '').strip()
    result = (os.environ.get('REFRESH_RESULT') or 'unknown').strip()
    skipped = (os.environ.get('SKIPPED') or 'false').strip().lower() == 'true'
    if not url:
        print('N8N_WEBHOOK_URL is not set, so no notification is sent.')
        return 0
    body = {'status': 'success' if result == 'success' else 'failure',
            'skipped': skipped,
            'run_id': os.environ.get('GITHUB_RUN_ID', ''),
            'run_url': RUN_URL,
            'result': result}
    if result == 'success':
        body.update(numbers())
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json', 'User-Agent': 'skills-gap-notify/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f'n8n answered HTTP {r.status}: {r.read()[:200].decode("utf-8", "replace")}')
        print('sent:', json.dumps(body))
        return 0
    except Exception as e:
        print(f'notification failed: {e!r}', flush=True)
        print('::warning::the run result could not be sent to n8n')
        return 0


if __name__ == '__main__':
    sys.exit(main())
