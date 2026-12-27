"""The site's headline posting count is the figure the model publishes, not a second count of its own.

On 18 December 2026 the served page said 23,302 postings for the day while the model's [Total Jobs], the documents and
data/history/run_manifest.json all said 23,098. The page counted `count(*) from v_job_current`, which includes the boards
the run leaves out - the ones the note under the same card names - while [Total Jobs] is SUM(mart_family_summary
[jobs_all_sources]) and the marts drop them. One day, two counts, on two surfaces a reader can open side by side.

The page now reads the marts. This holds the two together: the card in site/p1.html must equal the stored day's mart sum,
so a page built from one collection and a day committed from another cannot both ship.

Run: python tests/test_site_headline_is_the_model.py
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_values as MV  # noqa: E402

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


with open(ROOT / 'data' / 'history' / 'mart_family_summary.csv', newline='', encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
day = max(r['run_date'] for r in rows)
model_total = sum(int(r['jobs_all_sources']) for r in rows if r['run_date'] == day)

card = re.search(r'<b>([\d,]+)</b><span>postings the employer still lists</span>',
                 (ROOT / 'site' / 'index.html').read_text(encoding='utf-8'))
check('the home page carries the posting headline', bool(card), 'no card matched')
shown = int(card.group(1).replace(',', '')) if card else None
check(f'the page states the stored day\'s own total ({model_total:,})', shown == model_total,
      f'the page says {shown:,} and the day\'s mart says {model_total:,}')

# the day the page shows must be the day the marts hold, or the comparison above is between two different days
footer = (ROOT / 'site' / 'index.html').read_text(encoding='utf-8')
m = re.search(r'Data collected (\d{4}-\d{2}-\d{2})', footer)
check('the page names the day the marts hold', bool(m) and m.group(1) == day,
      f'page {m.group(1) if m else "no day"} against marts {day}')

# and the model's own measure agrees with the table, so the three surfaces are one figure
check('the model\'s [Total Jobs] is that table\'s sum',
      MV.select(day).total_jobs() == model_total, f'{MV.select(day).total_jobs():,} against {model_total:,}')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall headline checks passed')
