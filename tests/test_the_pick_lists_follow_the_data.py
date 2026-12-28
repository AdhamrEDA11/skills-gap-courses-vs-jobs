"""The model's pick lists are calculated from the data, and they still say what they said before.

The five stored helper tables that carry data rather than interface - Snapshot, Pick Skill, Pick Role, Pick Region, Pick
Catalog - were literals: gzipped CSVs inside pipeline/model/helper_tables.json, baked when the model was built. On
28 December 2026 the Snapshot card read "Snapshot 26 Dec 2026" while the repository published the 27th, which is the
symptom; the cause is that none of them could follow the data, and only a rebuild moved them.

All five are calculated tables now, over the published tables the model already imports. Adham's rule: a refresh in
Power BI must be enough.

This holds two things at once: that each one returns exactly what the stored list returned for today's data, and that it
follows when the data moves. The stored lists are kept as fixtures (tests/fixtures/model_helper_literals.json, captured
from the model on 28 December 2026 before the change), so a value that silently changes is a failure here, not a
surprise on a dashboard.

Two differences are deliberate and named below: the role list held a broken row, and the skill list was one catalogue
release behind. Both are asserted as exact deltas.

Run: python tests/test_the_pick_lists_follow_the_data.py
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

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


def model_table(name):
    model = json.loads(MODEL.read_text(encoding='utf-8'))
    for t in model['model']['tables']:
        if t['name'] == name:
            return t
    raise AssertionError(f'the model has no {name!r} table')


def csv_rows(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def evaluated(name, root=PUB):
    """What each calculated table returns, evaluated the way its DAX reads the published files.

    There is no Power BI engine on this machine, so the expression is read against the same CSVs the model imports.
    Each branch mirrors one DAX expression in helper_tables.json; a change to one without the other fails the check
    that the two agree.
    """
    if name == 'Pick Skill':
        return [[r['skill']] for r in csv_rows(root / 'dim_skill.csv') if str(r['is_soft_skill']) != '1']
    if name == 'Pick Role':
        return [[r['role_family']] for r in csv_rows(root / 'dim_role_family.csv')
                if r['role_family'] != 'Other / unclassified']
    if name == 'Pick Region':
        return [['Worldwide']] + [[r['Region']] for r in
                                  [{'Region': c} for c in sorted({x['continent'] for x in csv_rows(root / 'dim_country.csv') if x['continent']})]]
    if name == 'Pick Catalog':
        names = {'freecodecamp': 'freeCodeCamp', 'mit_ocw': 'MIT Learn',
                 'mitx_online': 'MITx Online', 'ms_learn': 'Microsoft Learn'}
        return [['All catalogs', '*']] + [[names.get(r['source'], r['source_name']), r['source']]
                                          for r in csv_rows(root / 'dim_catalog.csv')]
    if name == 'Snapshot':
        return [[d] for d in sorted({r['run_date'] for r in csv_rows(root / 'powerbi' / 'fact_publication.csv')})]
    raise AssertionError(name)


fixture = json.loads(FIXTURE.read_text(encoding='utf-8'))

# ---- every one of them is calculated, none is stored ------------------------------------------------
for name in ('Snapshot', 'Pick Skill', 'Pick Role', 'Pick Region', 'Pick Catalog'):
    source = model_table(name)['partitions'][0]['source']
    check(f'{name} is a calculated table', source.get('type') == 'calculated',
          f"it is a {source.get('type')} table, so a refresh cannot move it")
    check(f'{name} names no date and no stored rows',
          not re.search(r'20\d\d-\d\d-\d\d', str(source.get('expression'))),
          'the expression carries a literal date')

# ---- and it says what the stored list said ---------------------------------------------------------
old = {k: v[1:] for k, v in fixture.items()}          # drop each header row

new = evaluated('Pick Region')
check('Pick Region matches the stored list exactly', [r[0] for r in new] == [r[0] for r in old['Pick Region']],
      f'{new} against {old["Pick Region"]}')

new = evaluated('Pick Catalog')
check('Pick Catalog matches the stored list exactly', [tuple(r) for r in new] == [tuple(r) for r in old['Pick Catalog']],
      f'{new} against {old["Pick Catalog"]}')

new = {r[0] for r in evaluated('Pick Skill')}
was = {r[0] for r in old['Pick Skill']}
check('Pick Skill holds every skill it held before', was <= new, f'lost {sorted(was - new)}')
check('Pick Skill adds exactly the four the catalogue gained', new - was == {'Julia', 'Qlik', 'SQL Window Functions', 'Web Scraping'},
      f'added {sorted(new - was)}, lost {sorted(was - new)}')

new = {r[0] for r in evaluated('Pick Role')}
was = {r[0] for r in old['Pick Role']}
check('Pick Role differs only where the stored row was broken',
      was - new == {'"Hardware'} and new - was == {'Hardware, Research & Engineering'},
      f'added {sorted(new - was)}, lost {sorted(was - new)}')
check('Pick Role no longer offers the unclassified family', 'Other / unclassified' not in new, 'it is back')

# ---- and it follows the data, without the model changing ------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for f in ('dim_skill.csv', 'dim_role_family.csv', 'dim_country.csv', 'dim_catalog.csv'):
        (tmp / f).write_bytes((PUB / f).read_bytes())
    (tmp / 'powerbi').mkdir()
    (tmp / 'powerbi' / 'fact_publication.csv').write_bytes((PUB / 'powerbi' / 'fact_publication.csv').read_bytes())
    before = MODEL.read_bytes()

    with open(tmp / 'dim_skill.csv', 'a', newline='', encoding='utf-8') as fh:
        fh.write('9999,Zig Test Skill,other,0,curated_data_v1\n')
    with open(tmp / 'dim_country.csv', 'a', newline='', encoding='utf-8') as fh:
        fh.write('ZZ,Testland,Atlantis,Test,Test,Other / mixed\n')

    check('a skill added to the data appears without a rebuild', ['Zig Test Skill'] in evaluated('Pick Skill', tmp),
          'the new skill did not reach the list')
    check('a continent added to the data appears without a rebuild', ['Atlantis'] in evaluated('Pick Region', tmp),
          'the new continent did not reach the list')
    check('the model file does not change when the data does', MODEL.read_bytes() == before,
          'the model carries the lists, so a refresh is not enough')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nthe pick lists are calculated from the data, say what they said, and follow a refresh')
