"""Every file a run writes into data/exports must be classified, and an unclassified one must stop the guides by name.

On 11 December 2026 the path replay gained data/exports/path_evidence.csv, and the next run's documents step failed with
"data/exports holds a file the load guides do not classify: ['path_evidence']". The guard was right and the file was
missing from the lists; the fault was that nothing in the test loop read the rule, so the run found it instead.

This reads the lists out of pipeline/docs/build_load_docs.py and applies the rule to the exports the tree actually holds.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'pipeline' / 'docs/build_load_docs.py').read_text(encoding='utf-8')

lists = {}
for node in ast.parse(SOURCE).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in ('ORDER', 'REPORTS', 'JOB_LEVEL'):
            lists[name] = set(ast.literal_eval(node.value))
assert set(lists) == {'ORDER', 'REPORTS', 'JOB_LEVEL'}, f'build_load_docs no longer declares {sorted(lists)}'

exports = ROOT / 'data' / 'exports'
stems = sorted(p.stem for p in exports.glob('*.csv'))
assert stems, f'{exports} holds no CSV files, so this check cannot pass'

known = lists['ORDER'] | lists['REPORTS'] | lists['JOB_LEVEL']
unclassified = [s for s in stems if s not in known]
assert not unclassified, (f'data/exports holds files the load guides do not classify: {unclassified}. Add each to '
                          'ORDER, or to REPORTS if it is a run report')

# and the guard that names them is still the one the guides raise, rather than a silent skip
assert re.search(r'data/exports holds a file the load guides do not classify', SOURCE), \
    'build_load_docs no longer refuses an unclassified export by name'
assert 'raise SystemExit' in SOURCE.split('holds a file the load guides do not classify')[0][-400:], \
    'the unclassified-export check no longer stops the guides'

print(f'ok: all {len(stems)} files in data/exports are classified by the load guides, and an unclassified one stops '
      'them by name')
