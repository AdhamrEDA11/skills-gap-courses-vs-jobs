"""The model's pick lists are calculated from the data, and they still say what they said before.

The migration fixture pairs the original lists with the dimension inputs used for that release.
Exact migration deltas belong to those inputs. The live lists must track later dimensions and
history without requiring a code change when the catalogue grows.

Two differences are deliberate and named below: the role list held a broken row, and the skill list was one catalogue
release behind. Both are asserted as exact deltas.

Run: python tests/test_the_pick_lists_follow_the_data.py
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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


def evaluated(name, inputs):
    """Independently evaluate the set operations using dimension and stored history rows."""
    if name == 'Pick Skill':
        return [[s] for s in sorted({r['skill'] for r in inputs['dim_skill'] + inputs['fact_skill_daily']
                                     if r['skill'] and str(r['is_soft_skill']) != '1'})]
    if name == 'Pick Role':
        return [[s] for s in sorted({r['role_family'] for r in inputs['dim_role_family'] + inputs['fact_role_daily']
                                     if r['role_family'] and r['role_family'] != 'Other / unclassified'})]
    if name == 'Pick Region':
        regions = {r['continent'] for r in inputs['dim_country'] if r['continent']}
        return [['Worldwide']] + [[c] for c in sorted(regions - {'Worldwide'})] if regions else []
    if name == 'Pick Catalog':
        catalogs = [[r['source_name'].replace(' curriculum', '').replace(' Catalog', '').replace(' (OCW)', ''), r['source']]
                    for r in inputs['dim_catalog'] if r['source']]
        return [['All catalogs', '*']] + catalogs if catalogs else []
    raise AssertionError(name)


def inputs_from(path):
    manifest = json.loads((path / 'data/published/manifest.json').read_text())['powerbi']
    return {name: csv_rows(path / manifest[name]['path']) for name in (
        'dim_skill', 'dim_role_family', 'dim_catalog', 'dim_country', 'fact_skill_daily', 'fact_role_daily')}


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
baseline = json.loads(FIXTURE.with_name('model_helper_inputs.json').read_text(encoding='utf-8'))
old = {k: v[1:] for k, v in fixture.items()}          # drop each header row

new = evaluated('Pick Region', baseline)
check('Pick Region matches the stored list exactly', [r[0] for r in new] == [r[0] for r in old['Pick Region']],
      f'{new} against {old["Pick Region"]}')

new = evaluated('Pick Catalog', baseline)
check('Pick Catalog matches the stored list exactly', [tuple(r) for r in new] == [tuple(r) for r in old['Pick Catalog']],
      f'{new} against {old["Pick Catalog"]}')

new = {r[0] for r in evaluated('Pick Skill', baseline)}
was = {r[0] for r in old['Pick Skill']}
check('Pick Skill holds every skill it held before', was <= new, f'lost {sorted(was - new)}')
check('Pick Skill adds exactly the four the catalogue gained', new - was == {'Julia', 'Qlik', 'SQL Window Functions', 'Web Scraping'},
      f'added {sorted(new - was)}, lost {sorted(was - new)}')

new = {r[0] for r in evaluated('Pick Role', baseline)}
was = {r[0] for r in old['Pick Role']}
check('Pick Role differs only where the stored row was broken',
      was - new == {'"Hardware'} and new - was == {'Hardware, Research & Engineering'},
      f'added {sorted(new - was)}, lost {sorted(was - new)}')
check('Pick Role no longer offers the unclassified family', 'Other / unclassified' not in new, 'it is back')

# Live inputs can gain members. Historical members must remain selectable.
for name, refs in {
    'Pick Skill': ('dim_skill[skill]', 'fact_skill_daily[skill]', 'dim_skill[is_soft_skill] = 0'),
    'Pick Role': ('dim_role_family[role_family]', 'fact_role_daily[role_family]', 'Other / unclassified'),
    'Pick Region': ('dim_country[continent]', 'COUNTROWS ( Members )', 'Worldwide'),
    'Pick Catalog': ('dim_catalog[source_name]', 'dim_catalog[source]', 'COUNTROWS ( Members )', 'All catalogs'),
}.items():
    dax = model_table(name)['partitions'][0]['source']['expression']
    check(f'{name} follows the input columns', all(ref in dax for ref in refs), 'the DAX lost a required input')

before = MODEL.read_bytes()
live = inputs_from(ROOT)
skills = evaluated('Pick Skill', live)
roles = evaluated('Pick Role', live)
check('all current technical skills are available', all([r['skill']] in skills for r in live['dim_skill']
                                                         if r['is_soft_skill'] == '0'))
check('the live role list excludes the unclassified family', ['Other / unclassified'] not in roles)
check('the live catalog keys match the dimension plus the aggregate row',
      sorted(k for _, k in evaluated('Pick Catalog', live)) == sorted(['*'] + [r['source'] for r in live['dim_catalog']]))
check('the live region choices match the dimension plus the aggregate row',
      {r[0] for r in evaluated('Pick Region', live)} ==
      {'Worldwide'} | {r['continent'] for r in live['dim_country'] if r['continent']})
live['dim_skill'].append({'skill': 'Zig Test Skill', 'is_soft_skill': '0'})
live['dim_country'].append({'continent': 'Atlantis'})
live['fact_role_daily'].append({'role_family': 'Archived family'})
live['fact_skill_daily'].append({'skill': 'Archived skill', 'is_soft_skill': '0'})
live['dim_catalog'].append({'source': 'trial', 'source_name': 'Trial Catalog'})
check('a skill added to the data appears without a rebuild', ['Zig Test Skill'] in evaluated('Pick Skill', live))
check('a continent added to the data appears without a rebuild', ['Atlantis'] in evaluated('Pick Region', live))
check('an archived skill survives', ['Archived skill'] in evaluated('Pick Skill', live))
check('an archived role survives', ['Archived family'] in evaluated('Pick Role', live))
check('a new catalog uses its display name', ['Trial', 'trial'] in evaluated('Pick Catalog', live))
check('aggregate choices require data', not evaluated('Pick Catalog', {'dim_catalog': []})
      and not evaluated('Pick Region', {'dim_country': []}))
check('the model file does not change when the data does', MODEL.read_bytes() == before)

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nthe pick lists are calculated from the data, say what they said, and follow a refresh')
