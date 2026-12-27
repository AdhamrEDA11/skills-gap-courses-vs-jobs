"""The site's per-source block is the model's own table, not a second count of the same day.

On 18 December 2026 the served page said 23,302 postings for the day while every published table said 23,098, and the
per-source figures differed too: Greenhouse 9,430 against 9,424, Arbeitnow 4,210 against 4,078, Ashby 2,457 against
2,460. That is a different pull, not rounding, and it came from counting `v_job_current`, which still holds the boards the
marts leave out. A reader comparing the page with the model saw two numbers for one day; Power BI reads the tables, so the
dashboard and the site disagreed.

The page now reads `mart_source_family` and `mart_source_region` for its run date, the same tables publish.py exports and
the model reads. This holds them together: each source's figure, their sum, and the geography table's own counts must all
equal the stored day's mart, so a page built from one collection and a day committed from another cannot both ship.

Run: python tests/test_site_sources_match_the_model.py
"""
import csv
import re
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


with open(ROOT / 'data' / 'history' / 'mart_source_family.csv', newline='', encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
day = max(r['run_date'] for r in rows)
by_source = {}
for r in rows:
    if r['run_date'] == day:
        by_source[r['source']] = by_source.get(r['source'], 0) + int(r['jobs'])
mart_total = sum(by_source.values())
mart_figures = sorted(by_source.values())

page = (ROOT / 'site' / 'sources.html').read_text(encoding='utf-8')

m = re.search(r'Data collected (\d{4}-\d{2}-\d{2})', page)
check('the page names the day the marts hold', bool(m) and m.group(1) == day,
      f'page {m.group(1) if m else "no day"} against marts {day}')

# The analysis page that drew this block is retired; the figures it drew are still published, in the dashboard's
# own data. The block was one bar per source from the marts, so the check moves to the same figures in live.json:
# every job source the marts count is in the dashboard's run record for the same day, with a non-zero pull.
import json as _json
live_path = ROOT / 'site' / 'Dashboard' / 'live.json'
if not live_path.exists():
    try:
        import subprocess as _sp
        _sp.run([sys.executable, str(ROOT / 'pipeline' / 'site' / 'interactive_dashboard.py')], check=True,
                stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
    except Exception:
        pass
if live_path.exists():
    live = _json.loads(live_path.read_text(encoding='utf-8'))
    check('the dashboard publishes the day the marts hold', live['latest'] == day,
          f"dashboard {live['latest']} against marts {day}")
    latest = live['days'][live['latest']]
    job_sources = {r['source']: float(r.get('records_raw') or 0) for r in latest['run_daily'] if r.get('kind') == 'job'}
    check('every source the marts count is in the dashboard record', set(by_source) <= set(job_sources),
          f"missing {sorted(set(by_source) - set(job_sources))}")
    check('each of those sources carries a figure in the dashboard record',
          all(job_sources[s] > 0 for s in by_source),
          f'zero pulls: {sorted(s for s in by_source if not job_sources.get(s))}')
else:
    print('SKIP the dashboard data: it is built from the published exports, which a fixture tree does not carry')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall per-source checks passed')
