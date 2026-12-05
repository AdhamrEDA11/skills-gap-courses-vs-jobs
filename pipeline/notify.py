#!/usr/bin/env python3
"""Send the result of a refresh run straight to the ntfy topic as one message.

Run as the last job of daily.yml, after the refresh job, whatever its result:
  REFRESH_RESULT=success|failure|skipped  (the refresh job's result)
  SKIPPED=true|false                      (the same-day guard's output)
  NTFY_TOPIC=...                          (repository secret; nothing is sent when it is unset)

The numbers come from the exports committed by the run itself. On a failure they are left out, because the checkout
may still hold the previous day's files. Nothing here can change the data: it reads three CSVs and posts one JSON body. A network failure is
printed as a warning and never fails the job.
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
    jobs = sum(int(r['jobs_all_sources']) for r in fam) if fam else 0
    courses = len(rows('stg_course.csv'))
    checks = rows('model_verification.csv')
    passed = sum(1 for r in checks if (r.get('result') or '').strip().lower() in ('pass', 'ok', 'true', '1'))
    statuses = rows('pipeline_run.csv')
    bad = sorted({r['source'] for r in statuses if (r.get('status') or '').strip() not in ('ok', 'ok,ok')})
    empty = sorted({r['source'] for r in statuses if (r.get('records_clean') or '').strip() in ('', '0')})
    return {
        'postings': jobs,
        'courses': courses,
        'checks_passed': passed,
        'checks_total': len(checks),
        'sources_not_ok': ', '.join(bad) if bad else 'none',
        'sources_empty': ', '.join(empty) if empty else 'none',
    }


def build(body):
    """Title, text, tags, priority and link, the same wording the n8n workflow produced before it was removed."""
    ok = body['status'] == 'success'
    skipped = body['skipped']
    n = lambda v: '?' if v in (None, '') else v
    if ok and skipped:
        msg = (f"Run {n(body.get('run_id'))}: today is already refreshed, nothing was collected. The warehouse still holds "
               f"{n(body.get('postings'))} postings and {n(body.get('courses'))} courses.")
    elif ok:
        msg = (f"Postings {n(body.get('postings'))}, courses {n(body.get('courses'))}, model checks "
               f"{n(body.get('checks_passed'))}/{n(body.get('checks_total'))}, sources not ok: {body.get('sources_not_ok') or 'none'}.")
        if (body.get('sources_empty') or 'none') != 'none':
            msg += f" Empty sources: {body['sources_empty']}."
    else:
        msg = 'The run failed. Open the run for the log.'
    return {'title': ('Skills gap: already refreshed' if skipped else 'Skills gap: run green') if ok else 'Skills gap: run FAILED',
            'message': msg,
            'tags': ['white_check_mark'] if ok else ['rotating_light'],
            'priority': 3 if ok else 5,
            'click': body.get('run_url') or 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'}


def main():
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    result = (os.environ.get('REFRESH_RESULT') or 'unknown').strip()
    skipped = (os.environ.get('SKIPPED') or 'false').strip().lower() == 'true'
    if not topic:
        print('NTFY_TOPIC is not set, so no notification is sent.', flush=True)
        print('::error::NTFY_TOPIC is not set, so the run result was not sent to ntfy')
        return 1
    try:
        body = {'status': 'success' if result == 'success' else 'failure', 'skipped': skipped,
                'run_id': os.environ.get('GITHUB_RUN_ID', ''), 'run_url': RUN_URL, 'result': result}
        if result == 'success':
            body.update(numbers())
        out = build(body)
        out['topic'] = topic
        req = urllib.request.Request('https://ntfy.sh', data=json.dumps(out).encode(),
                                     headers={'Content-Type': 'application/json', 'User-Agent': 'skills-gap-notify/2.0'})
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f'ntfy answered HTTP {r.status}')
        print('sent:', json.dumps({k: v for k, v in out.items() if k != 'topic'}))
    except Exception as e:   # any failure here, including a bad CSV, must not fail the run
        print(f'notification failed: {type(e).__name__}', flush=True)
        print('::warning::the run result could not be sent to ntfy')
    return 0


if __name__ == '__main__':
    sys.exit(main())
