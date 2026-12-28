"""The dashboard publishes the day the run published, and the marts' own figures for it.

The dashboard feed (site/Dashboard/live.json) is built from data/published/manifest.json, so the day it carries is the
day this run published. This check used to sit in tests/test_site_sources_match_the_model.py, which runs in "Tests (the
data)", before the publish step: on the first run of a day the feed therefore still carried yesterday's published set
and the comparison could only fail. On 28 December 2026 run 52235474256 stopped there with "dashboard 2026-12-27 against
marts 2026-12-28", and the day's data was never published. It runs now in its own step, after the publish and after the
run's own manifest is written, and tests/test_dashboard_after_publish.py holds that order.

Three things are held together here, all for the same day: the published manifest's run date, the day the feed names as
latest, and the day the marts hold. Then the retired per-source block's figures: every job source the marts count is in
the dashboard's run record for that day, with a non-zero pull, so the page and the model cannot show two numbers for one
day (18 December 2026: 23,302 on the page against 23,098 in every published table).

Run: python tests/test_dashboard_day.py
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


published_path = ROOT / 'data' / 'published' / 'manifest.json'
if not published_path.exists():
    print('SKIP the dashboard day: this tree carries no published set (a fixture tree, not a run)')
    sys.exit(0)

published = json.loads(published_path.read_text(encoding='utf-8'))['run_date']

with open(ROOT / 'data' / 'history' / 'mart_source_family.csv', newline='', encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
day = max(r['run_date'] for r in rows)
by_source = {}
for r in rows:
    if r['run_date'] == day:
        by_source[r['source']] = by_source.get(r['source'], 0) + int(r['jobs'])

check('the published manifest names the day the marts hold', published == day,
      f'published {published} against marts {day}')

live_path = ROOT / 'site' / 'Dashboard' / 'live.json'
if live_path.exists():
    live_path.unlink()
built = subprocess.run([sys.executable, str(ROOT / 'pipeline' / 'site' / 'interactive_dashboard.py')],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
if built.returncode != 0 or not live_path.exists():
    # The builder refuses when the run manifest and the published set name different days; it says which, so print it
    # here instead of dying on a traceback the log would have to be read for.
    check('the dashboard feed builds from this run\'s published set', False,
          (built.stdout or '').strip().splitlines()[-1] if built.stdout.strip() else f'exit {built.returncode}')
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
live = json.loads(live_path.read_text(encoding='utf-8'))

check('the dashboard publishes the day the marts hold', live['latest'] == day,
      f"dashboard {live['latest']} against marts {day}")
check('the dashboard publishes the day the published set carries', live['latest'] == published,
      f"dashboard {live['latest']} against published {published}")

latest = live['days'][live['latest']]
job_sources = {r['source']: float(r.get('records_raw') or 0) for r in latest['run_daily'] if r.get('kind') == 'job'}
check('every source the marts count is in the dashboard record', set(by_source) <= set(job_sources),
      f'missing {sorted(set(by_source) - set(job_sources))}')
check('each of those sources carries a figure in the dashboard record',
      all(job_sources[s] > 0 for s in by_source),
      f'zero pulls: {sorted(s for s in by_source if not job_sources.get(s))}')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nthe dashboard, the published set and the marts name one day')
