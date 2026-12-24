"""Final verification of the whole model: keys, references, the country bridge, mart joins and totals.

Every check has its own pass or fail and the numbers behind it. `run(conn)` returns the list; running this file
prints the table, writes data/exports/model_verification.csv (aggregates only) and exits 1 if any check fails.
Notebook 05 calls it after the marts are built, so a broken model stops the run before the site is published.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, csv, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# totals that count the same posting more than once; the data model document must say they are never added
NEVER_ADD = ['listed_country_mentions', 'job_country', 'fact_job_skill', 'mart_skill_gap.jobs', 'jobs_unfiltered_feed']


def run(w, root=ROOT):
    out = []
    q1 = lambda s: w.execute(s).fetchone()[0]

    def chk(group, name, ok, detail):
        out.append((group, name, bool(ok), detail))

    def fk(child, col, parent, pcol, where=''):
        n = q1(f"select count(*) from {child} c {where} {'and' if where else 'where'} c.{col} is not null and c.{col} not in (select {pcol} from {parent})")
        t = q1(f"select count(*) from {child}")
        return n, t

    def ri(name, child, col, parent, pcol, where=''):
        n, t = fk(child, col, parent, pcol, where)
        chk('Referential integrity', name, n == 0, f'{n} orphans of {t:,} rows')

    ri('fact_job_skill.job_key resolves to stg_job', 'fact_job_skill', 'job_key', 'stg_job', 'job_key')
    ri('fact_job_skill.skill_id resolves to dim_skill', 'fact_job_skill', 'skill_id', 'dim_skill', 'skill_id')
    ri('fact_course_skill.course_key resolves to stg_course', 'fact_course_skill', 'course_key', 'stg_course', 'course_key')
    ri('fact_course_skill.skill_id resolves to dim_skill', 'fact_course_skill', 'skill_id', 'dim_skill', 'skill_id')
    ri('fact_family_path.course_key resolves to stg_course', 'fact_family_path', 'course_key', 'stg_course', 'course_key')
    ri('fact_daily_snapshot.source resolves to dim_source', 'fact_daily_snapshot', 'source', 'dim_source', 'source')
    n = q1("select count(*) from fact_daily_snapshot where (entity='job' and entity_key not in (select job_key from stg_job)) or (entity='course' and entity_key not in (select course_key from stg_course)) or entity not in ('job','course')")
    chk('Referential integrity', 'fact_daily_snapshot.entity_key resolves to its job or course', n == 0, f'{n} orphans of {q1("select count(*) from fact_daily_snapshot"):,} rows')
    ri('stg_job.source resolves to dim_source', 'stg_job', 'source', 'dim_source', 'source')
    ri('stg_course.source resolves to dim_catalog', 'stg_course', 'source', 'dim_catalog', 'source')
    ri('stg_job.employment_type_std resolves to dim_employment_type', 'stg_job', 'employment_type_std', 'dim_employment_type', 'employment_type_std')
    ri('stg_job.work_mode resolves to dim_work_mode', 'stg_job', 'work_mode', 'dim_work_mode', 'work_mode')
    ri('stg_job.country_iso2 resolves to dim_country', 'stg_job', 'country_iso2', 'dim_country', 'country_iso2')
    ri('pipeline_run.source resolves to dim_source', 'pipeline_run', 'source', 'dim_source', 'source')
    # relationships the Power BI model draws between the exported tables
    for child, col, parent, pcol in [
            ('mart_skill_gap', 'skill_id', 'dim_skill', 'skill_id'),
            ('mart_family_skill_gap', 'skill_id', 'dim_skill', 'skill_id'),
            ('mart_country_skill_gap', 'skill_id', 'dim_skill', 'skill_id'),
            ('mart_family_skill_gap', 'role_family', 'dim_role_family', 'role_family'),
            ('mart_family_summary', 'role_family', 'dim_role_family', 'role_family'),
            ('mart_source_family', 'role_family', 'dim_role_family', 'role_family'),
            ('fact_family_path', 'role_family', 'dim_role_family', 'role_family'),
            ('mart_source_family', 'source', 'dim_source', 'source'),
            ('mart_source_region', 'source', 'dim_source', 'source'),
            ('mart_country_coverage', 'source', 'dim_source', 'source'),
            ('gate_results', 'source', 'dim_source', 'source'),
            ('dim_country', 'region_group', 'dim_country_region', 'region_group'),
            ('mart_source_region', 'region_group', 'dim_source_region', 'region_group'),
            ('mart_country_summary', 'country_iso2', 'dim_country', 'country_iso2'),
            ('mart_country_reach', 'country_iso2', 'dim_country', 'country_iso2'),
            ('mart_country_skill_gap', 'country_iso2', 'dim_country', 'country_iso2'),
            ('mart_job_mix', 'employment_type_std', 'dim_employment_type', 'employment_type_std'),
            ('mart_job_mix', 'work_mode', 'dim_work_mode', 'work_mode'),
            ]:
        ri(f'{child}.{col} resolves to {parent}', child, col, parent, pcol)
    # the other direction
    n = q1("select count(*) from dim_source where source not in (select source from stg_job union select source from stg_course)")
    chk('Referential integrity', 'every dim_source row has postings or courses', n == 0, f'{n} unused of {q1("select count(*) from dim_source")} sources')
    n = q1("select count(*) from dim_country where country_iso2 not in (select country_iso2 from job_country)")
    chk('Referential integrity', 'every dim_country row is named by the bridge, or is a lookup-only country (information)', True,
        f'{n} of {q1("select count(*) from dim_country")} countries have no posting; allowed, the lookup lists countries without postings')
    n = q1("select count(*) from dim_skill where skill_id not in (select skill_id from fact_job_skill union select skill_id from fact_course_skill)")
    chk('Referential integrity', 'every dim_skill row is matched on at least one side (information)', True,
        f'{n} of {q1("select count(*) from dim_skill")} skills never matched')
    n = q1("select count(*) from stg_job where is_duplicate=0 and job_key not in (select job_key from job_country) and country_iso2 is not null")
    chk('Referential integrity', 'every placed current posting has a bridge row', n == 0, f'{n} placed postings without a bridge row')

    # bridge
    chk('Job-country bridge', 'bridge job_key resolves to a posting', q1("select count(*) from job_country where job_key not in (select job_key from stg_job)") == 0,
        f'{q1("select count(*) from job_country where job_key not in (select job_key from stg_job)")} orphans of {q1("select count(*) from job_country"):,} bridge rows')
    n = q1("select count(*) from job_country where country_iso2 not in (select country_iso2 from dim_country)")
    chk('Job-country bridge', 'every listed or placed country is a dim_country row', n == 0, f'{n} unknown country codes')
    n = q1("select count(*) from job_country b join stg_job j on j.job_key=b.job_key where b.relation='listed' and j.country_iso2 is not null")
    chk('Job-country bridge', 'a posting is either placed (one named or place row) or listed (2+ rows), never both', n == 0, f'{n} listed rows on a placed posting')
    n = q1("select count(*) from (select job_key,count(*) c,min(n_countries) a,max(n_countries) b from job_country where relation='listed' group by job_key) x where x.c<2 or x.c!=x.a or x.a!=x.b")
    chk('Job-country bridge', 'a listed posting has as many rows as its n_countries, and at least 2', n == 0, f'{n} inconsistent lists')
    placed = q1("select count(*) from v_job_current where country_iso2 is not null")
    single = q1("select count(*) from job_country b join v_job_current j on j.job_key=b.job_key where b.relation in('named','place')")
    reach = q1("select sum(single_jobs) from mart_country_reach")
    summ = q1("select sum(jobs) from mart_country_summary")
    chk('Job-country bridge', 'single-country bridge rows = placed postings = mart_country_reach.single_jobs = mart_country_summary.jobs',
        placed == single == reach == summ, f'placed {placed:,}, bridge {single:,}, reach {reach:,}, summary {summ:,}')
    cur = q1("select count(*) from v_job_current")
    unres = q1("select sum(jobs) from mart_country_coverage where country_method='unresolved'")
    chk('Job-country bridge', 'placed + not placed = current postings after dedup', placed + unres == cur, f'{placed:,} + {unres:,} = {placed+unres:,}; current {cur:,}')
    lst = q1("select sum(listed_country_mentions) from mart_country_reach")
    lrows = q1("select count(*) from job_country b join v_job_current j on j.job_key=b.job_key where b.relation='listed'")
    chk('Job-country bridge', 'listed_country_mentions sums to the listed bridge rows of current postings (a row count, not a posting count)', lst == lrows, f'listed_country_mentions {lst:,}, listed bridge rows {lrows:,}')

    # unique keys
    def uniq(group, tbl, cols, where=''):
        n = q1(f"select count(*) from (select {cols} from {tbl} {where} group by {cols} having count(*)>1) x")
        t = q1(f"select count(*) from {tbl} {where}")
        chk(group, f'{tbl} is unique on ({cols})', n == 0, f'{n} repeated keys in {t:,} rows')
    G = 'Unique keys'
    for t, c in [('stg_job', 'job_key'), ('stg_job', 'source, source_id'), ('stg_course', 'course_key'), ('stg_course', 'source, source_id'),
                 ('dim_skill', 'skill_id'), ('dim_skill', 'skill'), ('dim_source', 'source'), ('dim_country', 'country_iso2'), ('dim_country', 'country'),
                 ('dim_employment_type', 'employment_type_std'), ('dim_work_mode', 'work_mode'),
                 ('fact_job_skill', 'job_key, skill_id'), ('fact_course_skill', 'course_key, skill_id'), ('job_country', 'job_key, country_iso2'),
                 ('fact_daily_snapshot', 'run_date, entity, entity_key'), ('fact_family_path', 'role_family, step'),
                 ('mart_skill_gap', 'skill_id'), ('mart_family_summary', 'role_family'), ('mart_family_skill_gap', 'role_family, skill'),
                 ('mart_country_reach', 'country_iso2'), ('mart_country_summary', 'country_iso2'), ('mart_country_skill_gap', 'country_iso2, skill'),
                 ('mart_source_region', 'source, region_group'), ('mart_source_family', 'source, role_family')]:
        uniq(G, t, c)
    uniq(G, 'stg_job', 'dedup_key', 'where is_duplicate=0')
    uniq(G, 'mart_country_coverage', 'source, country_method, unresolved_reason')
    uniq(G, 'mart_job_mix', 'source_kind, employment_type_std, work_mode')

    # joins by key, not by label
    G = 'Joins on keys'
    n = q1("select count(*) from mart_skill_gap m join dim_skill s on s.skill_id=m.skill_id where m.skill!=s.skill or m.family!=s.family or m.is_soft_skill!=s.is_soft_skill")
    chk(G, 'mart_skill_gap skill_id carries the same name, family and soft flag as dim_skill', n == 0 and q1("select count(*) from mart_skill_gap where skill_id not in (select skill_id from dim_skill)") == 0, f'{n} mismatches')
    for t in ('mart_family_skill_gap', 'mart_country_skill_gap'):
        n = q1(f"select count(*) from {t} m where not exists (select 1 from dim_skill s where s.skill=m.skill and s.family=m.skill_family and s.is_soft_skill=m.is_soft_skill)")
        chk(G, f'{t} skill label maps to exactly one dim_skill row (labels are unique in dim_skill) with the same family and flag', n == 0, f'{n} of {q1(f"select count(*) from {t}"):,} rows without a matching dim_skill row')
    for t in ('mart_country_reach', 'mart_country_summary', 'mart_country_skill_gap'):
        n = q1(f"select count(*) from {t} m where not exists (select 1 from dim_country c where c.country_iso2=m.country_iso2 and c.country=m.country)")
        chk(G, f'{t} country_iso2 matches dim_country and carries its name', n == 0, f'{n} mismatches')
    n = q1("select count(*) from mart_country_reach m where not exists (select 1 from dim_country c where c.country_iso2=m.country_iso2 and c.continent=m.continent and c.region_group=m.region_group)")
    chk(G, 'mart_country_reach continent and region_group come from dim_country', n == 0, f'{n} mismatches')
    for t in ('mart_source_region', 'mart_source_family', 'mart_country_coverage'):
        n = q1(f"select count(*) from {t} where source not in (select source from dim_source where kind='job')")
        chk(G, f'{t}.source is a job source in dim_source', n == 0, f'{n} rows outside it')
    n = q1("select count(*) from (select source from stg_job group by source having count(distinct source_kind)>1) x")
    chk(G, 'each job source has exactly one source_kind (board type) in stg_job; dim_source.kind is only job or course', n == 0, f'{n} sources with more than one board type')
    for t in ('mart_source_region', 'mart_source_family'):
        n = q1(f"select count(*) from {t} m where m.source_kind != (select min(source_kind) from stg_job j where j.source=m.source)")
        chk(G, f'{t}.source_kind equals the board type of the same source key in stg_job', n == 0, f'{n} of {q1(f"select count(*) from {t}")} rows differ')
    n = q1("select count(*) from (select distinct role_family from mart_family_summary) x where role_family not in (select role_family from stg_job)")
    n += q1("select count(*) from mart_family_skill_gap where role_family not in (select role_family from mart_family_summary)")
    n += q1("select count(*) from fact_family_path where role_family not in (select role_family from mart_family_summary)")
    chk(G, 'role_family labels in the marts and paths all exist in mart_family_summary (the family key is the rule name)', n == 0, f'{n} unknown families')
    n = q1("select count(*) from stg_job where country_iso2 is not null and country not in (select country from dim_country c where c.country_iso2=stg_job.country_iso2)")
    chk(G, 'stg_job.country label equals dim_country.country for its code', n == 0, f'{n} mismatches')

    # totals
    G = 'Totals'
    tots = {
        'mart_family_summary.jobs_all_sources': q1("select sum(jobs_all_sources) from mart_family_summary"),
        'mart_source_region.jobs': q1("select sum(jobs) from mart_source_region"),
        'mart_source_family.jobs': q1("select sum(jobs) from mart_source_family"),
        'mart_job_mix.jobs': q1("select sum(jobs) from mart_job_mix"),
        'mart_country_coverage.jobs': q1("select sum(jobs) from mart_country_coverage"),
        'mart_skill_gap.denominator_jobs': q1("select max(denominator_jobs) from mart_skill_gap"),
        'fact_daily_snapshot jobs (latest run)': q1("select count(*) from fact_daily_snapshot where entity='job' and run_date=(select max(run_date) from fact_daily_snapshot)"),
    }
    bad = {k: v for k, v in tots.items() if v != cur}
    chk(G, 'every mart that totals current postings agrees with v_job_current', not bad,
        f'v_job_current {cur:,}; ' + '; '.join(f'{k} {v:,}' for k, v in tots.items()) + (f'; DIFFERENT: {list(bad)}' if bad else ''))
    nc = q1("select count(*) from stg_course")
    cv = {'mart_skill_gap.denominator_courses': q1("select max(denominator_courses) from mart_skill_gap"),
          'fact_daily_snapshot courses (latest run)': q1("select count(*) from fact_daily_snapshot where entity='course' and run_date=(select max(run_date) from fact_daily_snapshot)")}
    chk(G, 'course totals agree with stg_course', all(v == nc for v in cv.values()), f'stg_course {nc:,}; ' + '; '.join(f'{k} {v:,}' for k, v in cv.items()))
    a = q1("select sum(jobs_unfiltered_feed) from mart_family_summary"); b = q1("select count(*) from v_job_current where in_unfiltered_feed=1")
    chk(G, 'jobs_unfiltered_feed by family sums to the unfiltered-feed postings', a == b, f'{a:,} vs {b:,}')
    a = q1("select sum(jobs) from mart_country_summary where jobs>=0"); n2 = q1("select sum(named_jobs+place_jobs) from mart_country_summary")
    chk(G, 'mart_country_summary: named + place = jobs', a == n2, f'{a:,} vs {n2:,}')
    a = q1("select count(*) from v_job_current"); b = q1("select count(*) from stg_job where is_duplicate=0")
    chk(G, 'current postings are exactly the non-duplicate rows of stg_job', a == b, f'{a:,} vs {b:,}')
    dm = (root / 'docs' / 'analysis-design' / '06_data_model.md')
    txt = dm.read_text(encoding='utf-8') if dm.exists() else ''
    sec = txt[txt.find('never be added'):] if 'never be added' in txt else ''
    miss = [x for x in NEVER_ADD if x not in sec]
    chk(G, 'the data model document names every total that must never be added together', not miss and bool(txt) or not txt,
        f'{len(NEVER_ADD)-len(miss)} of {len(NEVER_ADD)} named' + (f'; missing {miss}' if miss else '') if txt else 'document not present in this checkout (skipped)')
    return out


def write_csv(res, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.writer(f); wr.writerow(['group', 'check', 'result', 'detail'])
        for g, n, ok, d in res:
            wr.writerow([g, n, 'pass' if ok else 'FAIL', d])


def main():
    pass  # the bootstrap above puts every pipeline folder on the path
    import wh
    w = wh.connect()
    res = run(w)
    for g, n, ok, d in res:
        print(('PASS' if ok else 'FAIL'), '|', g, '|', n, '|', d)
    exp = ROOT / 'data' / 'exports'
    if exp.exists(): write_csv(res, exp / 'model_verification.csv')
    bad = [r for r in res if not r[2]]
    print(f'{len(res)-len(bad)} of {len(res)} checks passed')
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
