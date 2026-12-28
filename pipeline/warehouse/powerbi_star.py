"""Public Power BI projection. Only read allowlisted, already published material.

Single-source tables reuse the existing file. Merges, date attributes, profile
buckets, flags and sort orders are materialized here, before Power BI imports.
"""
import csv
import hashlib
import json
import os
import tempfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Separate axes stay separate. In particular, catalog filters must not filter job
# sources, and a source selection must not hide any rows of the pipeline log.
INPUTS = {
    'dim_date': ('course_day',),
    'dim_skill': ('dim_skill',),
    'dim_role_family': ('dim_role_family',),
    'dim_country': ('dim_country', 'dim_country_region'),
    'dim_source': ('dim_source',),
    # Only the published course count is needed from staging. Use the
    # original public dimension for all keys and permitted metadata.
    'dim_catalog': ('dim_catalog', 'stg_course'),
    'dim_course': ('dim_course',),
    'salary_by_family': ('salary_by_family',),
    'fact_skill_daily': ('skill_daily', 'mart_skill_gap'),
    'fact_role_daily': ('mart_family_summary',),
    'fact_role_skill': ('mart_family_skill_gap',),
    'fact_country_daily': ('mart_country_reach', 'mart_country_summary'),
    'fact_country_skill': ('mart_country_skill_gap',),
    'fact_source_role': ('mart_source_family', 'mart_source_family_skill'),
    'fact_source_location': ('mart_source_country', 'mart_source_region',
                             'mart_country_coverage', 'dim_source_region'),
    'fact_job_mix': ('mart_job_mix', 'dim_employment_type', 'dim_work_mode'),
    'fact_learning_path': ('fact_family_path',),
    'bridge_course_skill': ('fact_course_skill',),
    'fact_gate': ('gate_results',),
    'fact_run': ('pipeline_run',),
    'fact_provider': ('mart_course_provider',),
    'fact_course_profile': ('mart_course_level', 'mart_course_hours'),
    'bridge_provider_skill': ('mart_course_provider_skill',),
    'fact_publication': ('published_manifest',),
}
TARGET = {n: t for t, inputs in INPUTS.items() for n in inputs}
TARGET.update(Date='dim_date', Measures='fact_publication')
DIMS = {'dim_skill': 'skill_id', 'dim_source': 'source', 'dim_country': 'country_iso2',
        'dim_role_family': 'role_family', 'dim_course': 'course_key', 'dim_date': 'Date'}
# A stacked profile is a tagged union. Its metrics get distinct names so the two
# grains cannot accidentally be added together. No detail rows are multiplied.
STACK = {
    'mart_source_family': ('role', 'jobs', 'role_jobs'),
    'mart_source_family_skill': ('skill', 'jobs', 'skill_jobs'),
    'mart_source_country': ('country', 'jobs', 'country_jobs'),
    'mart_source_region': ('region', 'jobs', 'region_jobs'),
    'mart_country_coverage': ('method', 'jobs', 'coverage_jobs'),
    'mart_course_level': ('level', 'courses', 'level_courses'),
    'mart_course_hours': ('hours', 'courses', 'hours_courses'),
}
HOURS = ('under 1', '1 to 2', '2 to 5', '5 to 10', '10 to 20', '20 to 40', '40 or more', 'not stated')
ORDER = {label: i for i, label in enumerate(HOURS, 1)}
SORT = {'fact_job_mix': {'employment_label': 'employment_order', 'mode_label': 'mode_order'},
        'fact_course_profile': {'hours_bucket': 'hours_order'}}
SINGLE = {t for t, ns in INPUTS.items() if len(ns) == 1} - {'dim_date', 'dim_catalog', 'fact_publication'}
PUBLISHED = 'data/published/'
STAR = PUBLISHED + 'powerbi/'


def spec(root=ROOT):
    contract = json.loads((root / 'reference/model_contract.json').read_text())
    src = {n: v['columns'] for n, v in
           {**contract['tables'], **contract['published_aggregates']}.items()}
    result = {t: dict(src[ns[0]]) for t, ns in INPUTS.items() if t not in ('fact_publication', 'dim_date')}
    result['dim_date'] = dict(Date='date', Year='int', Quarter='int', Month='int',
                              **{'Month Name': 'text', 'Month Year': 'date', 'Day Name': 'text',
                                 'Day of Week': 'int', 'Week': 'int', 'Week Start': 'date',
                                 'Is Weekend': 'bool'}, courses='int', complete_day='int')
    result['dim_catalog'].update(published_courses='int')
    result['fact_country_daily'].update(src['mart_country_summary'], has_placement='int', has_reach='int')
    result['fact_skill_daily'].update(src['mart_skill_gap'], has_daily='int', has_gap='int')
    result['fact_job_mix'].update(employment_label='text', employment_order='int',
                                  mode_label='text', mode_order='int')
    for n, (_, old, new) in STACK.items():
        cols = result[TARGET[n]]
        cols.update(src[n])
        cols[new] = cols.pop(old)
        cols['row_kind'] = 'text'
    result['fact_course_profile']['hours_order'] = 'int'
    result['fact_publication'] = dict(folder='text', table='text', rows='int', sha256='text',
                                      run_date='date', generated_at='text')
    return {t: result[t] for t in INPUTS}


def relations(root=ROOT):
    for fact, cols in spec(root).items():
        if fact.startswith('dim_') or fact == 'fact_publication':
            continue
        for dim, key in DIMS.items():
            col = 'run_date' if dim == 'dim_date' else key
            if col in cols and not (dim == 'dim_source' and fact == 'fact_run'):
                yield dim, key, fact, col, '*'


def source(n, root=ROOT):
    folder = 'history' if (root / f'data/history/{n}.csv').is_file() else 'published'
    return f'data/{folder}/{n}.csv'


def path(t, root=ROOT):
    return source(INPUTS[t][0], root) if t in SINGLE else STAR + t + '.csv'


def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def unique(rows, keys):
    found = {}
    for r in rows:
        k = tuple(r[x] for x in keys)
        if not all(k) or k in found:
            raise ValueError(f'Invalid key {keys} {k}')
        found[k] = r
    return found


def join(left, right, keys, flags):
    """Full join with distinct presence flags. A missing count is never a zero."""
    a, b = unique(left, keys), unique(right, keys)
    for k in sorted(a.keys() | b.keys()):
        x, y = a.get(k, {}), b.get(k, {})
        for col in x.keys() & y.keys():
            if x[col] != y[col]:
                raise ValueError(f'Conflicting {col} at {k}')
        yield {**x, **y, **{flag: int(present) for flag, present in
                           zip(flags, (k in a, k in b)) if flag}}


def calendar(inputs, history):
    dates = [{r['run_date'] for r in inputs(n)} for n in history]
    observed = set.union(*dates)
    common = set.intersection(*dates)
    courses = unique(inputs('course_day'), ('run_date',))
    day, end = map(date.fromisoformat, (min(observed), max(observed)))
    while day <= end:
        key = day.isoformat()
        yield dict(Date=key, Year=day.year, Quarter=(day.month-1)//3+1, Month=day.month,
                   **{'Month Name': day.strftime('%B'), 'Month Year': day.replace(day=1),
                      'Day Name': day.strftime('%A'), 'Day of Week': day.isoweekday(),
                      'Week': day.isocalendar().week, 'Week Start': day - timedelta(days=day.weekday()),
                      'Is Weekend': day.weekday() >= 5},
                   courses=courses.get((key,), {}).get('courses', ''), complete_day=int(key in common))
        day += timedelta(days=1)


def project(t, inputs, manifest):
    ns = INPUTS[t]
    if t == 'dim_date':
        yield from calendar(inputs, manifest['history'])
    elif t == 'fact_publication':
        for block in ('tables', 'history'):
            for n, ent in sorted(manifest[block].items()):
                snapshot = ent.get('as_published', ent)
                yield dict(folder=block, table=n, rows=snapshot['rows'], sha256=snapshot['sha256'],
                           run_date=manifest['run_date'], generated_at=manifest['generated_at'])
    elif t == 'dim_catalog':
        counts = Counter(r['source'] for r in inputs('stg_course'))
        for r in inputs('dim_catalog'):
            yield dict(r, published_courses=counts.pop(r['source'], ''))
        if counts:
            raise ValueError('Orphaned course catalogs')
    elif t == 'fact_country_daily':
        yield from join(*(inputs(n) for n in ns), ('run_date', 'country_iso2'), ('has_reach', 'has_placement'))
    elif t == 'fact_skill_daily':
        yield from join(*(inputs(n) for n in ns), ('run_date', 'skill_id'), ('has_daily', 'has_gap'))
    elif t == 'fact_job_mix':
        labels = [('employment', 'employment_type_std', ns[1]), ('mode', 'work_mode', ns[2])]
        lookups = {pre: unique(inputs(n), (key,)) for pre, key, n in labels}
        for row in inputs(ns[0]):
            for pre, key, n in labels:
                attr = lookups[pre][row[key],]
                row[pre + '_label'], row[pre + '_order'] = attr['label'], attr['sort_order']
            yield row
    elif t == 'dim_country':
        groups = unique(inputs(ns[1]), ('region_group',))
        for row in inputs(ns[0]):
            if (row['region_group'],) not in groups:
                raise ValueError('Unknown country region')
            yield row
    elif ns[0] in STACK:
        regions = unique(inputs('dim_source_region'), ('region_group',))
        for n in ns:
            if n not in STACK:
                continue
            kind, old, new = STACK[n]
            for r in inputs(n):
                r.update(row_kind=kind)
                r[new] = r.pop(old)
                if kind == 'hours':
                    r['hours_order'] = ORDER.get(r['hours_bucket'], 99)
                if kind == 'region' and (r['region_group'],) not in regions:
                    raise ValueError('Unknown source region')
                yield r
    else:
        raise ValueError(t)


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def materialize(root, stage, manifest):
    expected = set(TARGET) - {'published_manifest', 'Date', 'Measures'}
    if expected != manifest['tables'].keys() | manifest['history'].keys():
        raise ValueError('Unmapped or missing public inputs')
    def inputs(n):
        return read(root / source(n, root))
    cols = spec(root)
    metadata = {}
    for t in INPUTS:
        rel = path(t, root)
        if t in SINGLE:
            p = root / rel
            n = INPUTS[t][0]
            count = (manifest['history'].get(n) or manifest['tables'][n])['rows']
        else:
            p = stage / (t + '.csv')
            count = 0
            with p.open('w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, list(cols[t]), lineterminator='\n')
                writer.writeheader()
                for row in project(t, inputs, manifest):
                    writer.writerow(row)
                    count += 1
        metadata[t] = dict(path=rel, rows=count, sha256=digest(p), inputs=sorted(
            n for n, name in TARGET.items() if name == t))
    return metadata


def publish(root=ROOT, check=False):
    pub = root / PUBLISHED
    dest = root / STAR
    manifest = json.loads((pub / 'manifest.json').read_text())
    with tempfile.TemporaryDirectory(dir=pub.parent) as temp:
        stage = Path(temp)
        expected = materialize(root, stage, manifest)
        if check:
            if expected != manifest.get('powerbi'):
                raise ValueError('Stale Power BI manifest or changed input')
            if {x.name for x in stage.glob('*.csv')} != {x.name for x in dest.glob('*.csv')}:
                raise ValueError('Missing or extra Power BI file')
            for name, info in expected.items():
                p = root / info['path']
                if digest(p) != info['sha256']:
                    raise ValueError(f'Incorrect Power BI content in {name}')
            return
        dest.mkdir(exist_ok=True)
        for f in stage.iterdir():
            os.replace(f, dest / f.name)
        manifest['powerbi'] = expected
        new = stage / 'manifest.json'
        new.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
        os.replace(new, pub / 'manifest.json')
