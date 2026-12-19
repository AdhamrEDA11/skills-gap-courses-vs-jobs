"""A query may not filter a mart by run_date: the warehouse marts carry no such column.

On 19 December 2026 the repair run died in notebook 06 with "Invalid column name 'run_date'" from
`select sum(jobs_all_sources) from mart_family_summary where run_date=?`. The marts are rebuilt by every run and hold the
run's own day; run_date is added when they are exported to data/history, so it is a column of the CSV, not of the table.
The line had been in the page code since the day before and had never run, because every run since had died earlier.

This reads the notebooks and fails on a query that names a mart_ table and filters it by run_date, so the next one is
caught here rather than on a run that has already collected the day.

Run: python tests/test_marts_have_no_run_date.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# the warehouse tables that do carry run_date, and the only ones a query may filter by it
WITH_RUN_DATE = {'pipeline_run', 'gate_results', 'skill_daily'}

fails = []
statements = []

for path in sorted((ROOT / 'notebooks').glob('*.ipynb')):
    nb = json.loads(path.read_text(encoding='utf-8'))
    for n, cell in enumerate(nb.get('cells') or []):
        if cell.get('cell_type') != 'code':
            continue
        source = ''.join(cell.get('source') or [])
        # one SQL statement at a time, over the string literals the cell holds
        for sql in re.findall(r'"([^"\n]*(?:select|with)[^"\n]*)"|\'([^\'\n]*(?:select|with)[^\'\n]*)\'', source, re.I):
            text = sql[0] or sql[1]
            statements.append((path.name, n, text))

for name, cell, text in statements:
    low = text.lower()
    if 'run_date' not in low:
        continue
    tables = set(re.findall(r'\b(?:from|join)\s+([a-z_][a-z0-9_]*)', low))
    marts = {t for t in tables if t.startswith('mart_') and t not in WITH_RUN_DATE}
    if marts:
        fails.append(f'{name} cell {cell}: filters {sorted(marts)} by run_date, and the warehouse mart has no such column')

print(f'{len(statements)} SQL statements read from the notebooks')
if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('no notebook filters a mart by run_date')
