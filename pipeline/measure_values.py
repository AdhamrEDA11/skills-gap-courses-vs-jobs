"""Evaluates the page 1 measures on the exported tables, in pandas, one function per measure.

Power BI Desktop is not available where the pipeline runs, so the DAX in dashboard/measures.dax cannot be executed here.
Each function below is the same definition written in pandas, named like the measure, so the page is drawn from the measure
definitions and not from separate arithmetic. docs/Page1-Numbers.md lists every figure on the page with its measure.
Run `python pipeline/measure_values.py` to print every value and the cross-checks.
"""
from pathlib import Path
import pandas as pd
import gate_tally as GT

EX = Path(__file__).resolve().parents[1] / 'data' / 'exports'
HIST = Path(__file__).resolve().parents[1] / 'data' / 'history'
_t = {n: pd.read_csv(EX / f'{n}.csv') for n in ['mart_family_summary', 'mart_skill_gap', 'mart_family_skill_gap', 'stg_course',
      'fact_course_skill', 'mart_source_region', 'mart_country_coverage', 'mart_country_summary', 'mart_country_skill_gap',
      'dim_skill', 'dim_source', 'pipeline_run', 'gate_results']}
fs, sg, sc, fcs = _t['mart_family_summary'], _t['mart_skill_gap'], _t['stg_course'], _t['fact_course_skill']

# The course-skill fact is read twice, and the two are not the same set. `data/exports` carries only the pairs the publish
# switch allows a provider's rows into (Microsoft Learn's per-course rows are withheld by its terms); `data/history` keeps
# every pair, which is what the marts count and what the model's fact_course_skill reads. A check that compared the export
# with a mart total compared a published-row count with a market-wide one and reported a one-row fault that was not there:
# on 14 December 2026, course ms_learn:learn-bizapps.dragon-nurse-leaders-welcome for skill 167 Clinical / Patient Care,
# 7,523 export rows against 7,524 stored and 7,524 in mart_skill_gap. Market-wide figures come from the stored set.
_fcs_hist = pd.read_csv(HIST / 'fact_course_skill.csv')
_fcs_hist = _fcs_hist[_fcs_hist.run_date == _fcs_hist.run_date.max()]
sreg, cov, csum, pr, gr = _t['mart_source_region'], _t['mart_country_coverage'], _t['mart_country_summary'], _t['pipeline_run'], _t['gate_results']
def _table(name):
    """A table loaded on first use. Page 8's figures read two tables page 1 does not, and a missing export should name
    itself rather than break every measure above it."""
    if name not in _t:
        _t[name] = pd.read_csv(EX / f'{name}.csv')
    return _t[name]


FLOOR = 0.005                                                                   # [Gap Floor]

# ---- model
def total_jobs(): return int(fs.jobs_all_sources.sum())                         # SUM(mart_family_summary[jobs_all_sources])
def market_jobs(): return total_jobs()                                          # same, role family filter removed
def courses(): return int(sc.course_key.nunique())                              # DISTINCTCOUNT(stg_course[course_key])
def free_share(): return float((sc.is_free == 1).sum() / courses())             # [Free Courses] / [Courses]
def skills_tracked(): return int(_t['dim_skill'].skill.nunique())               # DISTINCTCOUNT(dim_skill[skill])
def role_families(): return int(((fs.jobs_all_sources > 0) & (fs.role_family != 'Other / unclassified')).sum())
                                                                               # named families only: the unclassified bucket is
                                                                               # counted by [Unassigned Share], not here
def last_run_date(): return str(pr.run_date.max())                              # MAX(pipeline_run[run_date])
def catalogs_collected(): return int(sc.source.nunique())                       # DISTINCTCOUNT(stg_course[source])
def unassigned_share(): return float(fs.loc[fs.role_family == 'Other / unclassified', 'jobs_all_sources'].sum() / market_jobs())
def unassigned_jobs(): return int(fs.loc[fs.role_family == 'Other / unclassified', 'jobs_all_sources'].sum())
def salary_stated_jobs(): return int(fs.usd_salary_jobs.sum())                  # SUM(mart_family_summary[usd_salary_jobs])
def salary_coverage(): return salary_stated_jobs() / total_jobs()               # [Salary Stated Jobs] / [Total Jobs]

# ---- skills (one skill in context)
def skill_job_count(skill): return int(sg.loc[sg.skill == skill, 'jobs'].iloc[0])        # IF(HASONEVALUE(skill_id), SUM(jobs))
def skill_course_count(skill_id):                                               # DISTINCTCOUNT(fact_course_skill[course_key])
    return int(_fcs_hist.loc[_fcs_hist.skill_id == skill_id, 'course_key'].nunique())   # the stored set, market-wide
def _skill_rows():
    d = sg[['skill_id', 'skill', 'is_soft_skill']].copy()
    d['jobs'] = d.skill.map(lambda s: skill_job_count(s)); d['courses'] = d.skill_id.map(skill_course_count)
    d['demand_share'] = d.jobs / market_jobs(); d['supply_share'] = d.courses / courses()
    d['gap_index'] = d.demand_share / d.supply_share.clip(lower=FLOOR)           # DIVIDE([Demand Share], MAX([Supply Share], [Gap Floor]))
    return d
SK = _skill_rows()
def skills_ranked(): return int((SK.jobs >= 30).sum())
def uncovered(): return SK[(SK.jobs >= 30) & (SK.courses == 0)]
def over_represented(): return SK[(SK.jobs >= 30) & (SK.supply_share > SK.demand_share)]
def gap_signal(r):
    return 'No mentions' if r.courses == 0 else 'High' if r.gap_index > 15 else 'Medium' if r.gap_index > 8 else 'Low'

# ---- sources and countries
def source_jobs(): return sreg.groupby('source').jobs.sum().sort_values(ascending=False)   # [Source Region Jobs] by source
def placed_jobs(): return int(cov.loc[cov.country_method != 'unresolved', 'jobs'].sum())
def unplaced_jobs(): return int(cov.loc[cov.country_method == 'unresolved', 'jobs'].sum())
def several_countries_jobs(): return int(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum())
def not_placeable_jobs(): return unplaced_jobs() - several_countries_jobs()
def unrecognised_jobs(): return int(cov.loc[cov.unresolved_reason == 'unrecognised', 'jobs'].sum())
def countries_placed(): return len(csum)
def country_jobs(iso2): return int(csum.loc[csum.country_iso2 == iso2, 'jobs'].sum())
def country_share(iso2): return country_jobs(iso2) / placed_jobs()               # [Country Jobs] for <iso> / [Placed Jobs]
def top5_share(): return float(csum.nlargest(5, 'jobs').jobs.sum() / placed_jobs())   # the five biggest countries over [Placed Jobs]
def countries_only_multi():                                                     # countries that appear only in postings naming several
    r = _table('mart_country_reach')
    return int(((r.single_jobs == 0) & (r.listed_country_mentions > 0)).sum())
def unknown_share(col):                                                         # the "Not stated" member over every posting
    m = _table('mart_job_mix')
    return float(m.loc[m[col] == 'unknown', 'jobs'].sum() / m.jobs.sum())
def work_mode_stated(): return 1 - unknown_share('work_mode')
def employment_stated(): return 1 - unknown_share('employment_type_std')
def gates():
    """Passed and run, by the site's rule: a gate that was not checked is not a pass (pipeline/gate_tally.py)."""
    t = GT.tally(gr.to_dict('records'))
    return t['passed'], t['total']
def sources_in_error(): return list(pr.loc[pr.status.str.contains('error'), 'source'])
def sources_partial(): return list(pr.loc[pr.status.str.contains('partial'), 'source'])


def checks():
    """Cross-checks that must hold: each total reached by two routes agrees."""
    out = []
    ok = lambda name, a, b: out.append((name, a, b, a == b))
    ok('Total Jobs = Coverage Jobs (mart_country_coverage)', total_jobs(), int(cov.jobs.sum()))
    ok('Total Jobs = Source Region Jobs (mart_source_region)', total_jobs(), int(sreg.jobs.sum()))
    ok('Total Jobs = denominator_jobs in mart_skill_gap', total_jobs(), int(sg.denominator_jobs.iloc[0]))
    ok('Total Jobs = sum of family_jobs, one value per family (mart_family_skill_gap)', total_jobs(), int(_t['mart_family_skill_gap'].drop_duplicates('role_family').family_jobs.sum()))
    ok('Placed Jobs = mart_country_summary jobs', placed_jobs(), int(csum.jobs.sum()))
    ok('Courses = denominator_courses in mart_skill_gap', courses(), int(sg.denominator_courses.iloc[0]))
    ok('Courses = stg_course rows', courses(), len(sc))
    ok('skill job counts equal mart_skill_gap[jobs] (measure mirror vs column)', int(SK.jobs.sum()), int(sg.jobs.sum()))
    ok('skill course counts equal mart_skill_gap[courses]', int(SK.courses.sum()), int(sg.courses.sum()))
    # The published set is a subset of the stored one, and the only pairs it drops are courses whose metadata the provider
    # terms keep out. Checked as a pair, so the withheld row stays visible instead of being read as a fault in the model.
    _pub = set(map(tuple, fcs[['skill_id', 'course_key']].values))
    _sto = set(map(tuple, _fcs_hist[['skill_id', 'course_key']].values))
    ok('every published course-skill pair is in the stored set', True, _pub <= _sto)
    _dc = pd.read_csv(Path(__file__).resolve().parents[1] / 'data' / 'published' / 'dim_course.csv')
    _unpub = set(_dc.loc[_dc.metadata_published == 0, 'course_key'])
    ok('the pairs the export withholds are courses whose metadata is not published',
       True, all(c in _unpub for _, c in (_sto - _pub)))
    ok('Gap Index equals mart_skill_gap[gap_index] to 2 decimals on every skill', int(((SK.gap_index.round(2) - sg.gap_index).abs() < 0.011).sum()), len(sg))
    mfs = _t['mart_family_skill_gap']; fsx = mfs.merge(fs[['role_family', 'jobs_all_sources']], on='role_family')
    ok('family_jobs = jobs_all_sources for every family row', int((fsx.family_jobs == fsx.jobs_all_sources).sum()), len(fsx))
    return out


if __name__ == '__main__':
    print('Total Jobs', total_jobs(), '| Courses', courses(), '| Skills', skills_tracked(), '| Families', role_families(),
          '| Unassigned', f'{unassigned_share():.4f}', '| Placed', placed_jobs(), '| Gates', gates())
    for n, a, b, k in checks(): print('PASS' if k else 'FAIL', n, a, b)
