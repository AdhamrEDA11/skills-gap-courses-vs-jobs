"""No page may carry a data cutoff the run does not own.

On 10 December 2026 the review found two live pages dated 2026-12-03 beside eight dated 2026-12-10, an eight-day-old
cutoff in the middle of a site that says one date everywhere else. Nothing stopped that: each page prints its own
cutoff from its own build, and a page built by an older notebook copy keeps its old date while the rest move on.

This reads the run of record and fails if any page disagrees with it, so a mixed-cutoff site cannot be published.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUT = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')

run_log = ROOT / 'data' / 'history' / 'pipeline_run.csv'
assert run_log.exists(), f'{run_log} is missing, so there is no run of record to check the pages against'
with run_log.open(encoding='utf-8') as fh:
    dates = [row['run_date'] for row in csv.DictReader(fh) if row.get('run_date')]
assert dates, 'the run log names no run, so there is no date the pages must carry'
run_date = max(dates)

pages = sorted((ROOT / 'site').glob('*.html'))
assert pages, 'site/ has no pages to check, so this check cannot pass'

seen = {}
for page in pages:
    found = CUT.findall(page.read_text(encoding='utf-8'))
    assert found, f'{page.name}: the page does not say "Data collected <date>"'
    assert len(set(found)) == 1, f'{page.name}: the page carries more than one cutoff: {sorted(set(found))}'
    seen[page.name] = found[0]

wrong = {name: date for name, date in seen.items() if date != run_date}
assert not wrong, (f'the run of record is {run_date}, but these pages carry another cutoff: '
                   + ', '.join(f'{n} says {d}' for n, d in sorted(wrong.items())))

print(f'ok site cutoff: all {len(pages)} pages say {run_date}, the run of record')
