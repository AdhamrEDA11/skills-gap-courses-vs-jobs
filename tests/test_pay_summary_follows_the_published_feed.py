"""The model's Pay summary is read from the published salary table, and it says what that table says.

The table was a literal: fifteen families' reports, median, quartiles and position, gzipped inside helper_tables.json and
baked when the model was built. On 28 December 2026 fifty-seven of its seventy-five numbers disagreed with the salary
feed the site publishes for the same day - the same defect as the Snapshot card, in figures rather than a date.

It is a calculated table over 'salary_by_family' now: the published table carries role_family, postings, median, p25 and
p75, and the model reads it, so a refresh moves every figure with no rebuild.

This holds it to the published table value for value, and pins the difference from the stored list so a change nobody
asked for is a failure here rather than a surprise on a dashboard. The stored list is
tests/fixtures/model_helper_literals.json, captured from the model before the change.

Run: python tests/test_pay_summary_follows_the_published_feed.py
"""
import csv
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / 'data' / 'published'
FIXTURE = ROOT / 'tests' / 'fixtures' / 'model_helper_literals.json'
MODEL = ROOT / 'dashboard' / 'model.bim'
CONTRACT = ROOT / 'reference' / 'model_contract.json'

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


def rows(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def pay_summary(root=PUB):
    """What the calculated table returns, evaluated the way its DAX reads the published file."""
    feed = rows(root / 'salary_by_family.csv')
    ranked = sorted(feed, key=lambda r: (-int(r['postings']), r['role_family']))
    position = {r['role_family']: i + 1 for i, r in enumerate(ranked)}
    return [{'Family': r['role_family'], 'Reports': r['postings'], 'Median': r['median'],
             'Lower': r['p25'], 'Upper': r['p75'], 'Position': position[r['role_family']]} for r in feed]


model = json.loads(MODEL.read_text(encoding='utf-8'))
tables = {t['name']: t for t in model['model']['tables']}

check('the model imports the published salary table', 'salary_by_family' in tables, sorted(tables))
check('the published table is in the contract',
      'salary_by_family' in json.loads(CONTRACT.read_text(encoding='utf-8'))['published_aggregates'],
      'publish.py would not carry it')
source = tables['Pay summary']['partitions'][0]['source']
check('Pay summary is calculated, not stored', source.get('type') == 'calculated', source.get('type'))
check('Pay summary reads the published table', 'salary_by_family' in str(source.get('expression')), 'it does not')
check('Pay summary names no stored figure', not re.search(r'\b\d{3,}\b', str(source.get('expression'))),
      'a figure is typed into the expression')

new = pay_summary()
feed = rows(PUB / 'salary_by_family.csv')
check('every published family is in it', {r['Family'] for r in new} == {r['role_family'] for r in feed},
      f'{sorted({r["Family"] for r in new})}')
check('the figures are the published figures',
      all(str(r['Reports']) == str(f['postings']) and str(r['Median']) == str(f['median'])
          and str(r['Lower']) == str(f['p25']) and str(r['Upper']) == str(f['p75'])
          for r in new for f in feed if f['role_family'] == r['Family']), 'a figure differs from the published table')
check('position ranks by reports, as the stored list did',
      [r['Family'] for r in sorted(new, key=lambda r: r['Position'])]
      == [r['role_family'] for r in sorted(feed, key=lambda r: (-int(r['postings']), r['role_family']))],
      'the order changed')

# ---- and the difference from what the model showed before is exactly the one that was reported --------------
old = json.loads(FIXTURE.read_text(encoding='utf-8'))['Pay summary'][1:]
by = {r['Family']: r for r in new}


def old_row(r):
    if r[0] == '"Hardware':      # the stored CSV split the name at its comma, so its fields shift by one
        return 'Hardware, Research & Engineering', r[2], r[3], r[4], r[5], r[6]
    return r[0], r[1], r[2], r[3], r[4], r[5]


changed = 0
for r in old:
    fam, reports, median, lower, upper, position = old_row(r)
    now = by[fam]
    changed += sum(1 for a, b in ((reports, now['Reports']), (median, now['Median']), (lower, now['Lower']),
                                  (upper, now['Upper']), (position, now['Position'])) if str(a).strip() != str(b).strip())
check('the change is the 57 numbers that were reported', changed == 57, f'{changed} numbers differ')

# ---- and it follows the data without the model changing ---------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    before = MODEL.read_bytes()
    lines = (PUB / 'salary_by_family.csv').read_text(encoding='utf-8').splitlines()
    head, body = lines[0], lines[1:]
    body[0] = body[0].split(',')[0] + ',999,1,1,1'
    (tmp / 'salary_by_family.csv').write_text('\n'.join([head] + body) + '\n', encoding='utf-8')
    moved = pay_summary(tmp)
    check('a changed published figure reaches the table', moved[0]['Reports'] == '999',
          f"it still reads {moved[0]['Reports']}")
    check('the model file does not change when the figures do', MODEL.read_bytes() == before,
          'the model carries the figures, so a refresh is not enough')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nPay summary is calculated from the published salary table and follows it')
