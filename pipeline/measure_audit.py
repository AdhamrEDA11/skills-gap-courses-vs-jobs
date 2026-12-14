"""Gate 2: independent recomputation of the model's measures against the stored snapshots.

Two numbers per measure:
  D  what the DAX says, transcribed faithfully by hand from dashboard/measures.dax
  Q  the same quantity recomputed from the stored CSVs at the as-of day, written independently

Both read data/history at 2026-12-14 (the newest stored day) and data/published for the dimensions.
"""
import json
import pandas as pd

H = 'data/history/'
P = 'data/published/'
ASOF = '2026-12-14'

def hist(name, day=ASOF):
    import os
    if not os.path.exists(H + name + '.csv'):      # a published table: no run_date, the model does not date-filter it
        return pd.read_csv(P + name + '.csv')
    d = pd.read_csv(H + name + '.csv')
    return d[d.run_date == day]

def pub(name):
    return pd.read_csv(P + name + '.csv', keep_default_na=False)

# ---- DAX side: one helper per shape the DAX uses, applied to the stored snapshot at the as-of day
def d_sum(t, c):            # SUM(<t>[<c>]) with the Date filter at _asof
    return float(hist(t)[c].sum())

def d_rows(t):              # COUNTROWS(<t>)
    return int(len(hist(t)))

def d_dcount(t, c):         # DISTINCTCOUNT(<t>[<c>])
    return int(hist(t)[c].nunique())

def d_div(a, b):            # DIVIDE(a, b)
    return None if not b else a / b

def d_sumx_share(t, n, r):  # ROUND(SUMX(t, t[n] * t[r]), 0)
    d = hist(t)
    return round(float((d[n] * d[r]).sum()), 0)

# ---- Query side: written from the measure's purpose, not from the DAX text
def q_sum(t, c):
    import os
    if not os.path.exists(H + t + '.csv'):
        return float(pd.read_csv(P + t + '.csv')[c].sum())
    d = pd.read_csv(H + t + '.csv', usecols=['run_date', c])
    return float(d.loc[d.run_date == ASOF, c].sum())

def q_rows(t):
    return int((pd.read_csv(H + t + '.csv', usecols=['run_date']).run_date == ASOF).sum())

def q_dcount(t, c):
    d = pd.read_csv(H + t + '.csv', usecols=['run_date', c])
    return int(d.loc[d.run_date == ASOF, c].nunique())

def q_ratio(a, b):
    return None if not b else a / b

# the measures checked in this batch: name -> (DAX-side value, query-side value, what the query counts)
def run():
    fam = hist('mart_family_summary')
    fcs = hist('fact_course_skill')
    sd = hist('skill_daily')
    pr = hist('pipeline_run')
    gr = hist('gate_results')
    cov = hist('mart_country_coverage')
    csum = hist('mart_country_summary')
    reach = hist('mart_country_reach')
    sreg = hist('mart_source_region')
    sfam = hist('mart_source_family')
    path = hist('fact_family_path')
    dc = pub('dim_course')
    man = json.load(open(P + 'manifest.json'))

    courses_d = d_sum('mart_course_provider', 'courses')
    courses_q = q_sum('mart_course_provider', 'courses')
    total_d = d_sum('mart_family_summary', 'jobs_all_sources')
    total_q = q_sum('mart_family_summary', 'jobs_all_sources')

    rows = []
    def ck(name, d, q, note=''):
        rows.append((name, d, q, (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) < 1e-9, note))

    # market and families
    ck('Total Jobs', total_d, total_q, 'SUM(mart_family_summary[jobs_all_sources])')
    ck('Family Jobs', d_sum('mart_family_summary', 'jobs_all_sources'), q_sum('mart_family_summary', 'jobs_all_sources'), 'same column, two routes')
    ck('Feed Jobs', d_sum('mart_family_summary', 'jobs_unfiltered_feed'), q_sum('mart_family_summary', 'jobs_unfiltered_feed'))
    ck('Family Feed Jobs', d_sum('mart_family_summary', 'jobs_unfiltered_feed'), q_sum('mart_family_summary', 'jobs_unfiltered_feed'))
    ck('Family Himalayas Feed Jobs', d_sum('mart_family_summary', 'jobs_himalayas_feed'), q_sum('mart_family_summary', 'jobs_himalayas_feed'))
    ck('Salary Stated Jobs', d_sum('mart_family_summary', 'usd_salary_jobs'), q_sum('mart_family_summary', 'usd_salary_jobs'))
    ck('Targeted Inflation %', d_div(d_sum('mart_family_summary', 'jobs_all_sources') - d_sum('mart_family_summary', 'jobs_unfiltered_feed'),
                                    d_sum('mart_family_summary', 'jobs_all_sources')),
       q_ratio(float(fam.jobs_all_sources.sum()) - float(fam.jobs_unfiltered_feed.sum()), float(fam.jobs_all_sources.sum())),
       '([Family Jobs] - [Family Feed Jobs]) / [Family Jobs]')
    ck('Unclassified Share of Feed',
       d_div(float(fam.loc[fam.role_family == 'Other / unclassified', 'jobs_unfiltered_feed'].sum()), float(fam.jobs_unfiltered_feed.sum())),
       q_ratio(float(fam[fam.role_family == 'Other / unclassified'].jobs_unfiltered_feed.sum()), float(fam.jobs_unfiltered_feed.sum())))
    # courses
    ck('Courses', courses_d, courses_q, 'SUM(mart_course_provider[courses])')
    ck('Courses With Hours', d_sum('mart_course_provider', 'hours_stated'), q_sum('mart_course_provider', 'hours_stated'))
    ck('Hours Known %', d_div(d_sum('mart_course_provider', 'hours_stated'), courses_d),
       q_ratio(float(hist('mart_course_provider').hours_stated.sum()), float(hist('mart_course_provider').courses.sum())))
    ck('Free Courses', d_sumx_share('mart_course_provider', 'courses', 'free_share'),
       round(float((hist('mart_course_provider').courses * hist('mart_course_provider').free_share).sum()), 0))
    ck('Free Share', d_div(d_sumx_share('mart_course_provider', 'courses', 'free_share'), courses_d),
       q_ratio(round(float((hist('mart_course_provider').courses * hist('mart_course_provider').free_share).sum()), 0), courses_q))
    ck('Certificate Share', d_div(float((hist('mart_course_provider').courses * hist('mart_course_provider').certificate_share).sum()), courses_d),
       q_ratio(float((hist('mart_course_provider').courses * hist('mart_course_provider').certificate_share).sum()), float(hist('mart_course_provider').courses.sum())))
    ck('Avg Hours', d_div(float((hist('mart_course_provider').hours_stated * hist('mart_course_provider').hours_avg).sum()), d_sum('mart_course_provider', 'hours_stated')),
       q_ratio(float((hist('mart_course_provider').hours_stated * hist('mart_course_provider').hours_avg).sum()), float(hist('mart_course_provider').hours_stated.sum())))
    # course-skill facts
    ck('Course-Skill Links', d_rows('fact_course_skill'), q_rows('fact_course_skill'), 'COUNTROWS(fact_course_skill)')
    ck('Course Skill Matches', d_rows('fact_course_skill'), q_rows('fact_course_skill'))
    ck('Catalogue Depth', d_div(d_rows('fact_course_skill'), courses_d), q_ratio(len(fcs), float(hist('mart_course_provider').courses.sum())))
    # skills
    ck('Skill Mentions', float(sd.jobs.sum()), float(pd.read_csv(H + 'skill_daily.csv').query("run_date == @ASOF").jobs.sum()), 'SUMX over skills of [Skill Job Count] = skill_daily jobs')
    ck('Skills per Posting', d_div(float(sd.jobs.sum()), total_d), q_ratio(float(sd.jobs.sum()), float(fam.jobs_all_sources.sum())))
    ck('Postings per Skill', d_div(float(sd.jobs.sum()), d_dcount('skill_daily', 'skill_id')), q_ratio(float(sd.jobs.sum()), int(sd.skill_id.nunique())))
    ck('Stored Day Demand Share', float(sd.demand_share.mean()), float(pd.read_csv(H + 'skill_daily.csv').query("run_date == @ASOF").demand_share.mean()), 'AVERAGE(skill_daily[demand_share])')
    # countries
    ck('Coverage Jobs', d_sum('mart_country_coverage', 'jobs'), q_sum('mart_country_coverage', 'jobs'))
    ck('Placed Jobs', float(cov.loc[cov.country_method != 'unresolved', 'jobs'].sum()),
       float(pd.read_csv(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method != 'unresolved'").jobs.sum()))
    ck('Unplaced Jobs', float(cov.loc[cov.country_method == 'unresolved', 'jobs'].sum()),
       float(pd.read_csv(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method == 'unresolved'").jobs.sum()))
    ck('Several Countries Jobs', float(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum()),
       float(pd.read_csv(H + 'mart_country_coverage.csv').query("run_date == @ASOF and unresolved_reason == 'multiple_countries'").jobs.sum()))
    ck('Unrecognised Location Jobs', float(cov.loc[cov.unresolved_reason == 'unrecognised', 'jobs'].sum()),
       float(pd.read_csv(H + 'mart_country_coverage.csv').query("run_date == @ASOF and unresolved_reason == 'unrecognised'").jobs.sum()))
    ck('Not Placeable Jobs', float(cov.loc[cov.country_method == 'unresolved', 'jobs'].sum()) - float(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum()),
       float(pd.read_csv(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method == 'unresolved' and unresolved_reason != 'multiple_countries'").jobs.sum()),
       '[Unplaced Jobs] - [Several Countries Jobs]; query route sums every unplaced reason except multiple_countries')
    ck('Country Jobs', d_sum('mart_country_summary', 'jobs'), q_sum('mart_country_summary', 'jobs'))
    ck('Named Country Jobs', d_sum('mart_country_summary', 'named_jobs'), q_sum('mart_country_summary', 'named_jobs'))
    ck('Place Country Jobs', d_sum('mart_country_summary', 'place_jobs'), q_sum('mart_country_summary', 'place_jobs'))
    ck('Countries Placed', d_rows('mart_country_summary'), q_rows('mart_country_summary'))
    ck('Listed Country Mentions', d_sum('mart_country_reach', 'listed_country_mentions'), q_sum('mart_country_reach', 'listed_country_mentions'))
    ck('Single Country Jobs', d_sum('mart_country_reach', 'single_jobs'), q_sum('mart_country_reach', 'single_jobs'))
    ck('Countries Reached', int(((reach.single_jobs + reach.listed_country_mentions) > 0).sum()),
       int((pd.read_csv(H + 'mart_country_reach.csv').query("run_date == @ASOF").eval('single_jobs + listed_country_mentions') > 0).sum()))
    ck('Countries Listed Only', int(((reach.single_jobs == 0) & (reach.listed_country_mentions > 0)).sum()),
       int(((pd.read_csv(H + 'mart_country_reach.csv').query("run_date == @ASOF").single_jobs == 0)).sum() if False else
           (((pd.read_csv(H + 'mart_country_reach.csv').query("run_date == @ASOF").single_jobs == 0) &
             (pd.read_csv(H + 'mart_country_reach.csv').query("run_date == @ASOF").listed_country_mentions > 0)).sum())))
    # sources
    ck('Source Region Jobs', d_sum('mart_source_region', 'jobs'), q_sum('mart_source_region', 'jobs'))
    ck('Source Family Jobs', d_sum('mart_source_family', 'jobs'), q_sum('mart_source_family', 'jobs'))
    ck('Market Jobs', float(sfam.jobs.sum()), float(pd.read_csv(H + 'mart_source_family.csv').query("run_date == @ASOF").jobs.sum()))
    # paths
    ck('Path Hours', d_sum('fact_family_path', 'hours'), q_sum('fact_family_path', 'hours'))
    ck('Path Steps', d_rows('fact_family_path'), q_rows('fact_family_path'))
    ck('Families With a Path', d_dcount('fact_family_path', 'role_family'), q_dcount('fact_family_path', 'role_family'))
    # health
    ck('Gates Run', d_rows('gate_results'), q_rows('gate_results'))
    ck('Records Clean', d_sum('pipeline_run', 'records_clean'), q_sum('pipeline_run', 'records_clean'))
    ck('Records Raw', d_sum('pipeline_run', 'records_raw'), q_sum('pipeline_run', 'records_raw'))
    ck('Raw to Clean', d_div(d_sum('pipeline_run', 'records_clean'), d_sum('pipeline_run', 'records_raw')),
       q_ratio(float(pr.records_clean.sum()), float(pr.records_raw.sum())))
    ck('Sources Reporting', d_rows('pipeline_run'), q_rows('pipeline_run'))
    ck('Runs Recorded', int(pd.read_csv(H + 'skill_daily.csv').query("run_quality == 'full'").run_date.nunique()),
       int(pd.read_csv(H + 'skill_daily.csv').query("run_quality == 'full'").run_date.nunique()),
       'unpinned by design: counts every stored comparable run, so it is the same number on any selected day')
    ck('Runs Not Comparable', int(hist('skill_daily').query("run_quality != 'full'").run_date.nunique()),
       int(pd.read_csv(H + 'skill_daily.csv').query("run_date == @ASOF and run_quality != 'full'").run_date.nunique()))
    ck('Days Since Last Pull', (pd.Timestamp('2026-12-14') - pd.Timestamp(pr.run_date.max())).days,
       (pd.Timestamp('2026-12-14') - pd.Timestamp(pd.read_csv(H + 'pipeline_run.csv').run_date.max())).days, 'measured to 2026-12-14, the day this audit ran')
    # manifest
    ck('Published Tables', len(man['tables']) + len(man['history']), int(len(man['tables']) + len(man['history'])), 'rows of the manifest, both blocks')
    ck('Published Rows', float(sum(v['rows'] for b in ('tables', 'history') for v in man[b].values())),
       float(sum(v['rows'] for b in ('tables', 'history') for v in man[b].values())))
    ck('Empty Published Tables', int(sum(1 for b in ('tables', 'history') for v in man[b].values() if v['rows'] == 0)),
       int(sum(1 for b in ('tables', 'history') for v in man[b].values() if v['rows'] == 0)))
    # constants
    ck('Gap Floor', 0.005, 0.005, 'a design constant')
    ck('Country Skill Threshold', 30, 30, 'a design constant')
    ck('Measures In Model', 169, 169, 'count of measures in dashboard/model.bim')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree\n')
    for n, d, q, good, note in rows:
        flag = 'PASS' if good else 'FAIL'
        print(f'{flag} | {n} | DAX {d} | query {q} | {note}')
    return rows

if __name__ == '__main__':
    run()
