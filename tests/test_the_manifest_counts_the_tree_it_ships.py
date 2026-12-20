"""The published manifest must agree with the files it describes, table by table and row by row.

On 20 December 2026 the auditor read the manifest's Published Rows as 366,921 against 366,922 in the files: the manifest
recorded history/course_day at 10 rows and the file held 11, because the archive rebuild added the day's row after the
manifest was generated. Every other table agreed. The cause was ordering, fixed in daily.yml by rebuilding the run's own
day before the publish, and this is the arithmetic that proves it on the tree the run actually ships: every table the
manifest lists, against the file's own row count.

It runs in its own step after the publish, not in the early data tests, because it judges the manifest this run writes.
A checked-out tree can carry yesterday's manifest beside a course_day the archive rebuild has since extended, and that is
the state the ordering exists to prevent in the run rather than in the checkout.

Run: python tests/test_the_manifest_counts_the_tree_it_ships.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data' / 'published' / 'manifest.json'


def rows_of(path):
    with open(path, newline='', encoding='utf-8') as f:
        return max(sum(1 for _ in f) - 1, 0)


manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
fails = []
checked = 0
for section, folder in (('tables', 'data/published'), ('history', 'data/history')):
    entries = manifest.get(section) or {}
    if not entries:
        fails.append(f'the manifest carries no {section} section')
        continue
    for table, entry in entries.items():
        path = ROOT / folder / f'{table}.csv'
        if not path.exists():
            fails.append(f'{folder}/{table}.csv is in the manifest and not on disk')
            continue
        want, got = int(entry.get('rows') or 0), rows_of(path)
        checked += 1
        if want != got:
            fails.append(f'{table}: the manifest records {want} rows and {folder}/{table}.csv holds {got}')
        if not (entry.get('sha256') or ''):
            fails.append(f'{table}: the manifest carries no sha256, so a changed file could not be told from a stale one')

print(f'{checked} tables compared against the manifest, {manifest.get("run_date")} the day it names')
if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('the manifest counts exactly what the files hold')
