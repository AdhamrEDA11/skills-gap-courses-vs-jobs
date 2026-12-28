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

# The original manifest sections continue to feed the site. Check the physical
# model against those inputs independently of the code that writes the files.
import csv
from collections import Counter
sys.path.insert(0, str(ROOT / 'pipeline' / 'warehouse'))
sys.path.insert(0, str(ROOT / 'pipeline' / 'model'))
import powerbi_star as star

model = json.loads((ROOT / 'dashboard/model.bim').read_text())['model']
imports = manifest['powerbi']
# The model also carries the disconnected helper tables the report needs (slicers, labels,
# geometry). They have their own DAX or M definitions outside the public import manifest. Check each definition.
import star_files
tables = {t['name']: t for t in model['tables']}
assert len(tables) == len(model['tables']), 'duplicate model table'
definitions = star_files.helper_tables()
helpers = {t['name'] for t in definitions}
assert len(helpers) == len(definitions), 'duplicate helper definition'
assert set(tables) == helpers | set(imports), 'missing or unexpected model table'
assert set(imports) == set(star.INPUTS)
for expected_helper in definitions:
    name = expected_helper['name']
    assert tables[name] == expected_helper, f'helper definition drift: {name}'
assert helpers and not helpers & set(star.INPUTS), 'a helper table must not also be a published import'
assert set(star.TARGET) == set(manifest['tables']) | set(manifest['history']) | {
    'Date', 'Measures', 'published_manifest'}
keys = {}
for dim, key in dict(star.DIMS, dim_catalog='source').items():
    rows = list(star.read(ROOT / imports[dim]['path']))
    keys[dim] = {r[key] for r in rows}
    assert len(rows) == len(keys[dim]) and '' not in keys[dim], dim

# Keys are the complete tuple of original values. This checks multiplicity,
# dates, labels, missing values and the exact precision of every numeric field.
def recover(source, rows):
    flags = {'mart_country_reach': 'has_reach', 'mart_country_summary': 'has_placement',
             'skill_daily': 'has_daily', 'mart_skill_gap': 'has_gap'}
    for r in rows:
        if source in flags and r[flags[source]] != '1':
            continue
        if source == 'course_day':
            if not r['courses']:
                continue
            r = dict(run_date=r['Date'], courses=r['courses'])
        elif source in star.STACK:
            tag, metric, field = star.STACK[source]
            if r['row_kind'] != tag:
                continue
            r = {**r, metric: r[field]}
        yield r


days = set()
total = 0
for name, info in imports.items():
    table = tables[name]
    path = ROOT / info['path']
    assert star.digest(path) == info['sha256'], name
    assert info['path'] in '\n'.join(table['partitions'][0]['source']['expression']), name
    with path.open(newline='', encoding='utf-8-sig') as stream:
        assert set(next(csv.reader(stream))) == {c['sourceColumn'] for c in table['columns']}, name
    rows = list(star.read(path))
    assert len(rows) == info['rows'], name
    for r in model['relationships']:
        if r['fromTable'] == name:
            values = {row[r['fromColumn']] for row in rows} - {''}
            assert not values - keys[r['toTable']], (r['name'], sorted(values - keys[r['toTable']])[:3])
    for source in star.INPUTS[name]:
        # The course staging CSV remains public at its original path.
        # Its counts by catalog and its complete key set are checked below.
        if source in ('stg_course', 'dim_country_region', 'dim_source_region', 'dim_work_mode',
                      'dim_employment_type', 'published_manifest'):
            continue
        before = ROOT / star.source(source)
        with before.open(newline='', encoding='utf-8-sig') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames
            original = Counter(tuple(row[k] for k in fields) for row in reader)
        restored = Counter(tuple(row[k] for k in fields) for row in recover(source, rows))
        assert original == restored, f'Lossy projection of {source} into {name}'
        total += sum(original.values())
        if source in manifest['history']:
            days.update(k[fields.index('run_date')] for k in original)

assert days <= keys['dim_date'], sorted(days - keys['dim_date'])
for prefix, key, dim in [('mode', 'work_mode', 'dim_work_mode'),
                         ('employment', 'employment_type_std', 'dim_employment_type')]:
    labels = {row[key]: (row['label'], row['sort_order']) for row in star.read(ROOT / star.source(dim))}
    for row in star.read(ROOT / imports['fact_job_mix']['path']):
        assert (row[prefix + '_label'], row[prefix + '_order']) == labels[row[key]]
assert imports['dim_course']['path'] == 'data/published/dim_course.csv'
assert not (ROOT / 'data/published/powerbi/dim_course.csv').exists()
catalog_rows = list(star.read(ROOT / star.source('stg_course')))
course_keys = Counter((r['course_key'], r['source']) for r in catalog_rows)
dimension_keys = Counter((r['course_key'], r['source']) for r in star.read(ROOT / imports['dim_course']['path'])
                         if r['in_current_run'] == '1' and r['metadata_published'] == '1')
assert course_keys == dimension_keys, 'catalog keys must match the current public dimension'
expected = Counter(r['source'] for r in catalog_rows)
actual = {r['source']: int(r['published_courses'] or 0) for r in star.read(ROOT / imports['dim_catalog']['path'])}
assert expected == Counter(actual)
print(f'Power BI verified {total:,} rows directly and {len(catalog_rows):,} by catalog and key '
      f'across {len(days)} stored days ({total + len(catalog_rows):,} inputs)')

# Archive rebuilds can append a day before its postings pass the release gate.
# Keep the physical index complete, and keep publication measures on the release.
index = list(star.read(ROOT / manifest['history']['course_day']['path']))
released = [r for r in index if r['run_date'] <= manifest['run_date']]
publication = list(star.read(ROOT / imports['fact_publication']['path']))
assert len(publication) == len(manifest['tables']) + len(manifest['history'])
assert int(next(r['rows'] for r in publication if r['table'] == 'course_day')) == len(released)
calendar = {r['Date']: r for r in star.read(ROOT / imports['dim_date']['path'])}
for row in index:
    day = row['run_date']
    assert calendar[day]['courses'] == row['courses'], day
    if day > manifest['run_date']:
        assert calendar[day]['complete_day'] == '0', day

# The portfolio also needs a compact daily total beyond the bridge's rolling detail window.
# Recompute against the published star, independently of the archive writer's input mart.
from collections import defaultdict
ranked = {(r['run_date'], r['skill_id']) for r in star.read(ROOT / imports['fact_skill_daily']['path'])
          if r['has_gap'] == '1' and r['is_soft_skill'] == '0' and int(r['jobs']) >= 30}
catalogs = {r['course_key']: r['source'] for r in star.read(ROOT / imports['dim_course']['path'])}
matches = defaultdict(set)
bridge_days = set()
for row in star.read(ROOT / imports['bridge_course_skill']['path']):
    day, key = row['run_date'], row['course_key']
    bridge_days.add(day)
    if (day, row['skill_id']) in ranked:
        matches[day, catalogs[key]].add(key)
archive = list(star.read(ROOT / 'data/history/portfolio/catalog_usage.csv'))
by_pair = {(r['run_date'], r['source']): int(r['matched_courses']) for r in archive}
assert len(by_pair) == len(archive), 'duplicate catalog totals'
assert {k: v for k, v in by_pair.items() if k[0] in bridge_days} == {k: len(v) for k, v in matches.items()}
assert manifest['run_date'] in bridge_days
print(f'Catalog counts agree with the bridge across {len(bridge_days)} detailed days')
