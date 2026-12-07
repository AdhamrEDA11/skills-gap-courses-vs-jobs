#!/usr/bin/env python3
"""The published set: the day's aggregate and catalogue exports, written to data/published/ for the public model to read.

Two allowlists, both written out here rather than derived from data/exports, so nothing becomes public by appearing:

  * which tables are published (PUBLISHED), and which exist in data/exports and never are (NOT_PUBLISHED, with reasons);
  * which columns of each table are published (COLUMNS), with every column left out named in EXCLUDED_COLS and the reason
    it is left out. A column that is in neither list stops the table from being published, so a new column is a decision,
    not a silent leak.

The line is catalogue against content. A course's identity and its numbers may be published: course_key, title, provider,
source_url, the licence terms, price, rating, hours, level. What the catalogue wrote about the course may not: a
description, a body, a summary or any other long free-text column stays in the warehouse.

Job postings are never published at all, in any shape: the job APIs do not allow republishing them, and a posting carries
text, a company and a link.

manifest.json sits beside the files with the run date and, per table, the row count and the sha256 of the file as
published, so a reader can tell a stale day from a fresh one and a half-written file from a whole one without trusting a
commit time.

  python pipeline/publish.py            rebuild data/published/ from data/exports/
  python pipeline/publish.py --check     fail on a file the allowlist does not carry, or a file its manifest entry disagrees with

A build that cannot publish every allowlisted table writes nothing: the folder keeps the last complete day, dated by its
own manifest, rather than a partial set carrying today's date.
"""
import argparse, csv, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / 'data' / 'exports'
OUT = ROOT / 'data' / 'published'
MANIFEST = 'manifest.json'

PUBLISHED = (
    # aggregates and dimensions: counts, shares and rankings, no postings
    'dim_source', 'dim_skill', 'dim_country', 'dim_role_family', 'dim_country_region', 'dim_source_region',
    'dim_employment_type', 'dim_work_mode',
    'mart_skill_gap', 'mart_family_summary', 'mart_family_skill_gap', 'mart_country_summary', 'mart_country_skill_gap',
    'mart_country_coverage', 'mart_job_mix', 'mart_source_region', 'mart_source_family', 'mart_country_reach',
    'mart_source_family_skill', 'mart_source_country',
    'gate_results', 'pipeline_run',
    # catalogue metadata: identity, licence and numbers per course, and the keys that link courses to skills and paths
    'dim_catalog', 'dim_course', 'stg_course', 'fact_course_skill', 'fact_family_path',
)

NOT_PUBLISHED = {
    'stg_job': 'posting-level: a title, a company and a description per posting',
    'fact_job_skill': 'posting-level: the posting-to-skill rows',
    'fact_daily_snapshot': 'posting-level: the day\'s postings',
    'job_country': 'posting-level: the country resolved for each posting',
}

# Every published column, per table. A column absent from both COLUMNS and EXCLUDED_COLS stops that table from publishing.
COLUMNS = {
    'dim_source': ('source', 'kind', 'source_name', 'source_url', 'license_terms', 'access'),
    'dim_skill': ('skill_id', 'skill', 'family', 'is_soft_skill', 'origin'),
    'dim_country': ('country_iso2', 'country', 'continent', 'un_region', 'un_subregion', 'region_group'),
    'dim_role_family': ('role_family', 'is_unclassified'),
    'dim_country_region': ('region_group',),
    'dim_source_region': ('region_group',),
    'dim_employment_type': ('employment_type_std', 'label', 'sort_order'),
    'dim_work_mode': ('work_mode', 'label', 'sort_order'),
    'mart_skill_gap': ('skill_id', 'skill', 'family', 'is_soft_skill', 'jobs', 'denominator_jobs', 'demand_share',
                       'courses', 'denominator_courses', 'supply_share', 'gap_index'),
    'mart_family_summary': ('role_family', 'jobs_all_sources', 'jobs_unfiltered_feed', 'share_of_unfiltered_feed',
                            'jobs_himalayas_feed', 'share_of_himalayas_feed', 'usd_salary_jobs'),
    'mart_family_skill_gap': ('role_family', 'skill', 'skill_family', 'is_soft_skill', 'jobs', 'family_jobs',
                              'demand_share', 'courses', 'supply_share', 'gap_index', 'thin_coverage', 'skill_id'),
    'mart_country_summary': ('country_iso2', 'country', 'jobs', 'named_jobs', 'place_jobs', 'share_of_placed_jobs',
                             'share_of_all_jobs'),
    'mart_country_skill_gap': ('country_iso2', 'country', 'skill', 'skill_family', 'is_soft_skill', 'jobs',
                               'country_jobs', 'demand_share', 'courses', 'supply_share', 'gap_index', 'thin_coverage',
                               'skill_id'),
    'mart_country_coverage': ('source', 'country_method', 'unresolved_reason', 'jobs'),
    'mart_job_mix': ('source_kind', 'employment_type_std', 'work_mode', 'jobs'),
    'mart_source_region': ('source', 'source_kind', 'region_group', 'jobs'),
    'mart_source_family': ('source', 'source_kind', 'role_family', 'jobs'),
    'mart_country_reach': ('country_iso2', 'country', 'continent', 'region_group', 'single_jobs',
                           'listed_country_mentions'),
    'mart_source_family_skill': ('source', 'role_family', 'skill_id', 'jobs'),
    'mart_source_country': ('source', 'country_iso2', 'jobs'),
    'gate_results': ('run_date', 'gate', 'scope', 'passed', 'detail', 'source'),
    'pipeline_run': ('run_date', 'run_ts', 'source', 'requests', 'records_raw', 'records_clean', 'status'),
    'dim_catalog': ('source', 'source_name', 'source_url', 'license_terms', 'access'),
    'dim_course': ('course_key', 'source', 'source_id', 'title', 'provider', 'level', 'level_raw', 'is_free',
                   'language', 'source_name', 'source_url', 'first_seen_run', 'last_seen_run', 'in_current_run'),
    'stg_course': ('course_key', 'source', 'source_id', 'title', 'provider', 'level', 'level_raw', 'duration_hours',
                   'language', 'certificate', 'price_usd', 'is_free', 'rating', 'popularity', 'popularity_count',
                   'popularity_score', 'last_modified', 'year_taught', 'next_run_year', 'has_prerequisites',
                   'source_name', 'source_url', 'collected_at'),
    'fact_course_skill': ('course_key', 'skill_id'),
    'fact_family_path': ('role_family', 'step', 'course_key', 'title', 'provider', 'level', 'level_raw', 'hours',
                         'new_skills', 'covered_after', 'required', 'source_url'),
}

# Columns that exist in a published table and are left out, with the reason. Nothing else may be left out.
EXCLUDED_COLS = {
    'stg_course': {
        'description': 'the catalogue\'s own text about the course: content, not catalogue metadata',
        'instructors': 'the names of the people teaching it: no measure reads them, and a person is not catalogue metadata',
        'topics': 'free-text topics lifted from the listing: skills already arrive as fact_course_skill through the skill dictionary',
    },
}

# Never published under any table name, even if a table's allowlist were edited to include one.
CONTENT_COLS = {'description', 'body', 'summary', 'content', 'text', 'long_description', 'about', 'syllabus',
                'job_id', 'posting_id', 'company', 'apply_url'}


def run_date(env=None):
    return (env if env is not None else os.environ).get('RUN_DATE') or \
        datetime.now(timezone.utc).date().isoformat()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def header(path):
    with open(path, newline='', encoding='utf-8') as f:
        return next(csv.reader(f), [])


def rows_of(path):
    with open(path, newline='', encoding='utf-8') as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)


def unknown_columns(table, head):
    """Columns in the export that nobody has decided about: neither published nor excluded with a reason."""
    return [c for c in head if c not in COLUMNS.get(table, ()) and c not in EXCLUDED_COLS.get(table, {})]


def project(src, dest, keep):
    """Write src to dest with only the `keep` columns, in the order the table declares them. Returns the row count."""
    with open(src, newline='', encoding='utf-8') as f, open(dest, 'w', newline='', encoding='utf-8') as g:
        rd, w = csv.reader(f), csv.writer(g, lineterminator='\n')
        head = next(rd)
        idx = [head.index(c) for c in keep if c in head]
        w.writerow([head[i] for i in idx])
        n = 0
        for row in rd:
            w.writerow([row[i] if i < len(row) else '' for i in idx])
            n += 1
    return n


def build(exports=EXPORTS, out=OUT, run=None):
    """({table: {rows, sha256}}, problems). Writes nothing at all when any allowlisted table cannot be published."""
    exports, out = Path(exports), Path(out)
    problems, plan = [], {}
    for name in PUBLISHED:
        src = exports / f'{name}.csv'
        if not src.exists():
            problems.append(f'{name} is on the published list but this run did not export it')
            continue
        head = header(src)
        unknown = unknown_columns(name, head)
        if unknown:
            problems.append(f'{name} carries {unknown}, which is neither published nor excluded with a reason')
            continue
        bad = [c for c in head if c in CONTENT_COLS and c in COLUMNS.get(name, ())]
        if bad:
            problems.append(f'{name} publishes {bad}, which is content: never published')
            continue
        plan[name] = [c for c in COLUMNS[name] if c in head]
    if problems:
        return {}, problems
    out.mkdir(parents=True, exist_ok=True)
    tables = {}
    for name, keep in plan.items():
        dest = out / f'{name}.csv'
        rows = project(exports / f'{name}.csv', dest, keep)
        tables[name] = {'rows': rows, 'sha256': sha256(dest)}
    for f in sorted(out.glob('*.csv')):
        if f.stem not in PUBLISHED:
            f.unlink()
            print(f'removed {f.name}: no longer on the published list', flush=True)
    manifest = {'run_date': run or run_date(),
                'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'tables': dict(sorted(tables.items()))}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return tables, problems


def check(out=OUT):
    """Problems with the folder as committed: a file the allowlist does not carry, a manifest entry that disagrees with its
    file, a file that no longer matches its sha256, a content column, a manifest with no run date."""
    out = Path(out)
    if not out.exists():
        return [f'{out} does not exist']
    mpath = out / MANIFEST
    if not mpath.exists():
        return [f'{out / MANIFEST} is missing']
    manifest = json.loads(mpath.read_text(encoding='utf-8'))
    tables = manifest.get('tables') or {}
    problems = []
    for f in sorted(out.glob('*.csv')):
        if f.stem not in PUBLISHED:
            problems.append(f'{f.name} is in the published folder but not on the allowlist')
            continue
        entry = tables.get(f.stem)
        if not entry:
            problems.append(f'{f.name} has no manifest entry')
            continue
        if sha256(f) != entry.get('sha256'):
            problems.append(f'{f.name} does not match the sha256 in the manifest (half-written or edited since)')
        rows = rows_of(f)
        if rows != entry.get('rows'):
            problems.append(f'{f.name} holds {rows} rows, the manifest says {entry.get("rows")}')
        head = header(f)
        extra = [c for c in head if c not in COLUMNS.get(f.stem, ())]
        if extra:
            problems.append(f'{f.name} carries {extra}, which is not on its column allowlist')
        bad = [c for c in head if c in CONTENT_COLS]
        if bad:
            problems.append(f'{f.name} carries {bad}, which is content: never published')
    for name in tables:
        if name not in PUBLISHED:
            problems.append(f'the manifest lists {name}, which is not on the allowlist')
        elif not (out / f'{name}.csv').exists():
            problems.append(f'the manifest lists {name} but {name}.csv is missing')
    if not manifest.get('run_date'):
        problems.append('the manifest has no run_date')
    if not manifest.get('generated_at'):
        problems.append('the manifest has no generated_at')
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        problems = check()
        print(f'published set: {len(PUBLISHED)} tables allowed, {len(list(OUT.glob("*.csv")))} files on disk')
        for p in problems:
            print('FAIL', p, flush=True)
        return 1 if problems else 0
    tables, problems = build()
    for p in problems:
        print('::warning::' + p, flush=True)
    if problems:
        print('the published folder was not touched: it still holds the last complete day', flush=True)
        return 1
    print(f'published {len(tables)} tables, {sum(t["rows"] for t in tables.values())} rows for {run_date()}', flush=True)
    for name, t in tables.items():
        dropped = sorted(EXCLUDED_COLS.get(name, {}))
        print(f'  {name}.csv {t["rows"]} rows {t["sha256"][:12]}'
              + (f' (dropped {dropped})' if dropped else ''), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
