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

# the bar block: one <text x="0"> label and one <text x="N"> figure per source, drawn from the marts
block = re.search(r'<h3>Postings by source</h3>(.*?)</svg>', page, re.S)
check('page 1 carries the postings-by-source block', bool(block), 'no block matched')
bars = [int(v.replace(',', '')) for v in
        re.findall(r'<rect[^>]*/><text x="\d+"[^>]*>([\d,]+)</text>', block.group(1))] if block else []
check('every source is drawn with a figure', len(bars) >= 5, f'{len(bars)} bars found')
check(f'the per-source block sums to the day\'s mart ({mart_total:,})', sum(bars) == mart_total,
      f'the block sums to {sum(bars):,} and the day\'s mart says {mart_total:,}')
check('each source\'s figure is that source\'s mart figure', sorted(bars) == mart_figures,
      f'page {sorted(bars)} against marts {mart_figures}')

# the geography table repeats the same per-source figures; it must not carry a second pull either
geo = re.search(r'geography bias\)</h3>(.*?)</table>', page, re.S)
check('page 1 carries the geography table', bool(geo), 'no table matched')
geo_figures = [int(n.replace(',', '')) for n in re.findall(r'<tr><td>[^<]*</td><td>([\d,]+)</td>', geo.group(1))] if geo else []
check('the geography table repeats the same per-source figures', sorted(geo_figures) == mart_figures,
      f'page {sorted(geo_figures)} against marts {mart_figures}')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall per-source checks passed')
