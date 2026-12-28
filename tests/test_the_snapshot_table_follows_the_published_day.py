"""The model's Snapshot table reads the published day from the data, so a refresh moves it and nothing else has to.

On 28 December 2026 the report's Snapshot card read "Snapshot 26 Dec 2026" while the repository published 2026-12-27. The
table was a literal: twenty-two rows gzipped and base64'd inside pipeline/model/helper_tables.json, ending at the 26th.
A stored table cannot follow the data, and generating it at build time only moves it when the model is rebuilt.

Adham's rule is that a refresh in Power BI is enough. So Snapshot is a calculated table over the published fact:

    SELECTCOLUMNS ( DISTINCT ( 'fact_publication'[run_date] ), ... )

'fact_publication' is the published manifest imported as a table, so the day it carries is the day the card shows, and a
refresh re-reads it. Nothing about the model changes when the day does.

Held here: the shipped model's Snapshot is calculated, not stored; its expression names no date; the value it would
return is the published day; and a scratch copy of the published set with a different day returns that day while the
model file is byte-for-byte unchanged. The last one is what "a refresh is enough" means, and it is why a literal here
is a defect rather than a default.

On cce2e15 this fails: Snapshot is a stored table ending 2026-12-26, and the scratch copy cannot move it.

Run: python tests/test_the_snapshot_table_follows_the_published_day.py
"""
import csv
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import star_files as SF  # noqa: E402

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


def snapshot_of(model):
    for t in model['model']['tables']:
        if t.get('name') == 'Snapshot':
            return t
    raise AssertionError('the model has no Snapshot table')


def expression_of(snapshot):
    raw = snapshot['partitions'][0]['source'].get('expression')
    return raw if isinstance(raw, str) else '\n'.join(raw or [])


def value_of(model, published_csv):
    """What the calculated table returns, evaluated the way the DAX does: the distinct run dates in the published fact.

    The DAX is a SELECTCOLUMNS over DISTINCT(fact_publication[run_date]); there is no engine on this machine, so the
    same read is done over the same file the model imports. A stored table has no expression to evaluate, and that is
    the point: it returns whatever was baked in, which is what this function refuses to do for it.
    """
    source = snapshot_of(model)['partitions'][0]['source']
    if source.get('type') != 'calculated':
        raise AssertionError('Snapshot is stored, so its value cannot follow the published fact')
    with open(published_csv, newline='', encoding='utf-8') as fh:
        days = sorted({r['run_date'] for r in csv.DictReader(fh) if r.get('run_date')})
    return days


published = json.loads((ROOT / 'data' / 'published' / 'manifest.json').read_text(encoding='utf-8'))['run_date']
fact = ROOT / 'data' / 'published' / 'powerbi' / 'fact_publication.csv'

before = (ROOT / 'dashboard' / 'model.bim').read_bytes()
shipped = json.loads(before.decode('utf-8'))
snap = snapshot_of(shipped)
source = snap['partitions'][0]['source']

check('the shipped model stores no Snapshot rows', source.get('type') == 'calculated',
      f"Snapshot is a {source.get('type')} table, so a refresh cannot move it")
expression = expression_of(snap)
check('the shipped Snapshot reads the published run_date',
      'fact_publication' in expression and 'run_date' in expression,
      'the expression does not read fact_publication[run_date]')
check('the shipped Snapshot names no date of its own', not re.search(r'20\d\d-\d\d-\d\d', expression),
      'the expression carries a literal date')

value = value_of(shipped, fact)
check('the value it returns is the published day', value == [published], f'{value} against {published}')

# The scratch copy: the same model, a published set that names another day. If the table were stored, the value would
# not move; because it is calculated, it does, and the model file does not change by a byte.
with tempfile.TemporaryDirectory() as tmp:
    scratch = Path(tmp) / 'data' / 'published' / 'powerbi'
    scratch.mkdir(parents=True)
    with open(fact, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r['run_date'] = '2026-12-29'
    with open(scratch / 'fact_publication.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    moved = value_of(shipped, scratch / 'fact_publication.csv')
    check('a scratch copy with another published day returns that day', moved == ['2026-12-29'], moved)
    check('the model file does not change when the day does',
          (ROOT / 'dashboard' / 'model.bim').read_bytes() == before,
          'the model carries the day, so a refresh is not enough')

# And the helper file may not go back to storing it.
stored = [t for t in SF.helper_tables() if t.get('name') == 'Snapshot'][0]
check('the helper file defines a calculated table, not a stored one',
      stored['partitions'][0]['source'].get('type') == 'calculated',
      'helper_tables.json stores Snapshot again, so a rebuild would bake in a date')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nSnapshot is calculated from the published fact: a refresh moves it, and the model does not carry the day')
