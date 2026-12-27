"""Build the public data feed in the Pages staging directory only.

No SQL credentials, posting rows, raw responses or executable page markup
are copied into the feed. The browser computes the filtered figures.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
from datetime import date, datetime
import html
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

import interactive_model

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / 'data/history'
PUBLISHED = ROOT / 'data/published'
SITE = ROOT / 'site'
TARGET = SITE / 'Dashboard'
FIELDS = {
    'mart_skill_gap': 'skill jobs courses is_soft_skill gap_index denominator_jobs denominator_courses',
    'mart_family_summary': 'role_family jobs_all_sources jobs_unfiltered_feed usd_salary_jobs',
    'mart_country_summary': 'country_iso2 country jobs named_jobs place_jobs',
    'mart_source_family': 'source source_kind role_family jobs',
    'fact_family_path': 'role_family step title new_skills source_url covered_after required',
    'run_daily': 'source kind requests records_raw records_clean status',
}
CATALOG = {
    'mart_course_provider': 'source courses free_share',
    'mart_course_hours': 'source hours_bucket courses',
    'mart_course_level': 'source level courses',
}
NUMERIC = set('jobs courses is_soft_skill gap_index denominator_jobs denominator_courses jobs_all_sources '
              'jobs_unfiltered_feed usd_salary_jobs named_jobs place_jobs step covered_after required '
              'requests records_raw records_clean free_share'.split())


def read_rows(directory, name):
    with (directory / (name + '.csv')).open(encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def select(row, fields):
    return {key: float(row[key] or 0) if key in NUMERIC else row[key] for key in fields.split()}


def dataset():
    pub = json.loads((PUBLISHED / 'manifest.json').read_text())
    run = json.loads((HISTORY / 'run_manifest.json').read_text())
    latest = date.fromisoformat(pub['run_date'])
    published = datetime.fromisoformat(pub['generated_at'].replace('Z', '+00:00'))
    if run['run_date'] != pub['run_date'] or published.tzinfo is None or run['gates_failed_blocking']:
        raise ValueError('Incomplete publication, keeping the last deployed dashboard')
    by_day = {}
    for table, fields in FIELDS.items():
        for row in read_rows(HISTORY, table):
            key = row['run_date']
            # Let the calendar expose every complete date still in history.
            if date.fromisoformat(key) <= latest:
                by_day.setdefault(key, {}).setdefault(table, []).append(select(row, fields))
    # Comparisons use matching calendar dates. Never fill missing days with zeros.
    days = {}
    for key, tables in sorted(by_day.items()):
        if not FIELDS.keys() <= tables.keys():
            continue
        skills = tables['mart_skill_gap']
        jobs, courses = skills[0]['denominator_jobs'], skills[0]['denominator_courses']
        if jobs <= 0 or courses <= 0:
            continue
        if any(r['denominator_jobs'] != jobs or r['denominator_courses'] != courses for r in skills):
            continue
        if sum(r['jobs_all_sources'] for r in tables['mart_family_summary']) != jobs:
            continue
        if sum(r['jobs'] for r in tables['mart_source_family']) != jobs:
            continue
        if sum(r['records_clean'] for r in tables['run_daily'] if r['kind'] == 'course') != courses:
            continue
        for r in skills:
            del r['denominator_jobs'], r['denominator_courses']
        days[key] = dict(jobs=jobs, courses=courses, **tables)
    current = days.get(pub['run_date'])
    if not current or (current['jobs'], current['courses']) != (run['postings'], run['courses']):
        raise ValueError('Published totals do not match the latest complete day')
    catalog = {k: [select(row, v) for row in read_rows(PUBLISHED, k)] for k, v in CATALOG.items()}
    if any(sum(r['courses'] for r in rows) != run['courses'] for rows in catalog.values()):
        raise ValueError('Catalog totals disagree with publication')
    regions = {r['country_iso2']: r['continent'] for r in read_rows(HISTORY, 'mart_country_reach')}
    salaries = []
    salary_csv = TARGET / 'salary_by_family.csv'
    if not salary_csv.exists():
        raise ValueError('salary_by_family.csv is missing: the daily run writes it from the same rows the pay page '
                         'prints and commits it with the pages, and the dashboard no longer reads that page')
    for row in read_rows(TARGET, 'salary_by_family'):
        values = [int(row[k]) for k in ('postings', 'median', 'p25', 'p75')]
        if values[0] >= 10:
            salaries.append([row['role_family'], *values])
    if any(r['country_iso2'] not in regions for r in current['mart_country_summary']):
        raise ValueError('Missing region for a country in the current snapshot')
    if any(r['named_jobs'] + r['place_jobs'] != r['jobs'] for r in current['mart_country_summary']):
        raise ValueError('Country assignment totals disagree')
    if sum(r['jobs'] for r in current['mart_country_summary']) > run['postings']:
        raise ValueError('Too many located jobs')
    return dict(schema=1, latest=pub['run_date'], published=pub['generated_at'], days=days,
                regions=regions, catalog=catalog, salaries=salaries,
                gates={k: run['gates_' + k] for k in ['passed','failed_blocking','failed_advisory','not_checked']})


def geography():
    """The world map's shapes, built from the reference geometry instead of the countries page.

    p8.html used to be the only place the projected paths existed, so this module read the page. The paths are a pure
    function of reference/world_countries.json and the same window the page draws (lon -180..180, lat -58..84, k 2.7),
    so they are rebuilt here: the page and the dashboard can no longer disagree, and the dashboard survives the page.
    """
    world = json.loads((ROOT / 'reference' / 'world_countries.json').read_text(encoding='utf-8'))['countries']
    lon0, lon1, lat0, lat1, k = -180, 180, -58, 84, 2.7
    px = lambda lo, la: f'{(lo - lon0) * k:.1f},{(lat1 - la) * k:.1f}'
    aliases = {
        'Dominican Rep.':'Dominican Republic','Turks and Caicos Is.':'Turks and Caicos Islands',
        'Dem. Rep. Congo':'Congo (Democratic Republic)','St. Vin. and Gren.':'Saint Vincent and the Grenadines',
        'British Virgin Is.':'British Virgin Islands','United States of America':'United States',
        'Cayman Is.':'Cayman Islands','Antigua and Barb.':'Antigua and Barbuda',
        'St. Kitts and Nevis':'Saint Kitts and Nevis','Bosnia and Herz.':'Bosnia and Herzegovina'}
    shapes = []
    for country in world:
        d = ''
        for poly in country['polys']:
            for ring in poly:
                if (max(x for x, _ in ring) < lon0 or min(x for x, _ in ring) > lon1
                        or max(y for _, y in ring) < lat0 or min(y for _, y in ring) > lat1):
                    continue
                d += 'M' + 'L'.join(px(x, y) for x, y in ring) + 'Z'
        if d:
            shapes.append([aliases.get(country['name'], country['name']), d])
    if len(shapes) < 150:
        raise ValueError('Missing map geometry')
    return shapes


if __name__ == '__main__':
    data = dataset()
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, payload in [('live', data), ('world', geography())]:
        (TARGET / (name + '.json')).write_text(
            json.dumps(payload, separators=(',', ':'), ensure_ascii=False, allow_nan=False), encoding='utf-8')
    model = interactive_model.render(date.fromisoformat(data['latest']).strftime('%d %b %Y'))
    (TARGET / 'model.svg').write_text(model, encoding='utf-8')
    print('Snapshots', len(data['days']), 'latest', data['latest'], 'published',
          datetime.fromisoformat(data['published'].replace('Z','+00:00')).astimezone(ZoneInfo('Africa/Cairo')))
