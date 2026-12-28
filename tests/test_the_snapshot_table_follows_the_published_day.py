"""Refresh the publication anchor, retain historical choices and reject embedded data.

Run the shipped definition against two sets of source dates without regenerating the model.
This test checks the DAX contract and independently evaluates its date-set operations in Python.
"""
import csv
import json
import re
from datetime import date, timedelta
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


def dates_of(model, published_csv, history_csv):
    """Mirror the publication cap and history union in the calculated table."""
    expression = ' '.join(expression_of(snapshot_of(model)).split())
    for fragment in ("MAX ( 'fact_publication'[run_date] )", "DISTINCT ( 'fact_run'[run_date] )",
                     'ROW ( "RunDay", PublishedDay )', 'FILTER ( DISTINCT ( RunDays )',
                     'NOT ISBLANK ( [RunDay] ) && [RunDay] <= PublishedDay', '"Day", [RunDay]'):
        check('history contract ' + fragment, fragment in expression, 'missing from Snapshot')
    with published_csv.open(newline='', encoding='utf-8') as fh:
        cutoff = max(r['run_date'] for r in csv.DictReader(fh) if r['run_date'])
    with history_csv.open(newline='', encoding='utf-8') as fh:
        days = {r['run_date'] for r in csv.DictReader(fh) if r['run_date']}
    return sorted({d for d in days if d <= cutoff} | {cutoff})


manifest = json.loads((ROOT / 'data/published/manifest.json').read_text(encoding='utf-8'))
published = manifest['run_date']
fact = ROOT / manifest['powerbi']['fact_publication']['path']
history = ROOT / manifest['powerbi']['fact_run']['path']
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

definition = shipped['model']
base_url = next(e for e in definition['expressions'] if e['name'] == 'PublicBase')
check('the live data source follows main', json.loads(''.join(base_url['expression'])) ==
      'https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/')
check('the model contains no fixed day', not re.search(r'\b20\d\d-\d\d-\d\d\b', before.decode()))
helpers = {t['name']: t for t in SF.helper_tables()}
live = {'Pay summary': 'site/Dashboard/salary_by_family.csv',
        'Directory': 'dashboard/model.bim', 'Joins': 'dashboard/model.bim'}
for table in definition['tables']:
    name = table['name']
    source = table['partitions'][0]['source']
    expr = expression_of(table)
    check(f'{name} has no embedded rows', not re.search(r'Binary\.(Decompress|FromText)|#table\s*\(|DATATABLE\s*\(', expr, re.I))
    if name in helpers:
        check(f'{name} matches its generator', helpers[name] == table)
    if name in helpers and name not in live:
        check(f'{name} is calculated', source['type'] == 'calculated')
    else:
        path = live[name] if name in live else manifest['powerbi'][name]['path']
        check(f'{name} reads its published source', source['type'] == 'm'
              and 'Web.Contents(PublicBase' in expr and f'"{path}"' in expr and 'https://' not in expr)

days = dates_of(shipped, fact, history)
check('the value it returns is the published day', days[-1] == published, days[-1])
with history.open(newline='', encoding='utf-8') as fh:
    expected = {r['run_date'] for r in csv.DictReader(fh) if r['run_date'] and r['run_date'] <= published}
check('all published historical choices survive', set(days) == expected | {published})
with tempfile.TemporaryDirectory() as tmp:
    scratch = Path(tmp)
    tomorrow = (date.fromisoformat(published) + timedelta(days=1)).isoformat()
    later = (date.fromisoformat(tomorrow) + timedelta(days=1)).isoformat()
    staged = scratch / history.name
    with staged.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh)
        writer.writerow(['run_date'])
        writer.writerows([d] for d in days + [tomorrow, tomorrow, later, ''])
    check('staged data cannot advance the published snapshot', dates_of(shipped, fact, staged) == days)
    with fact.open(newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row['run_date'] = tomorrow
    moved = scratch / fact.name
    with moved.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    check('refresh advances once and retains every earlier date',
          dates_of(shipped, moved, staged) == days + [tomorrow])
    check('the model file does not change when the day does',
          (ROOT / 'dashboard/model.bim').read_bytes() == before)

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
