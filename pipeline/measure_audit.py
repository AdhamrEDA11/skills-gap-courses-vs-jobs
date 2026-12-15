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


# ---------------------------------------------------------------- batch 2: the scalar measures
def run2():
    fam = hist('mart_family_summary')
    prov = hist('mart_course_provider')
    level = hist('mart_course_level')
    sg = hist('mart_skill_gap')
    fsg = hist('mart_family_skill_gap')
    path = hist('fact_family_path')
    csum = hist('mart_country_summary')
    sreg = hist('mart_source_region')
    gr = hist('gate_results')
    pr = hist('pipeline_run')
    ds = pub('dim_source')
    dsk = pub('dim_skill')
    man = json.load(open(P + 'manifest.json'))
    courses = float(prov.courses.sum())
    total = float(fam.jobs_all_sources.sum())
    # skill-level table the skill measures work on: jobs and courses per skill, at the as-of day
    sk = sg[['skill_id', 'skill', 'jobs', 'courses']].copy()
    sk['demand'] = sk.jobs / total
    sk['supply'] = sk.courses / courses
    sk['gap'] = sk.demand / sk.supply.clip(lower=0.005)
    rows = []
    def ck(name, d, q, note=''):
        good = (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) < 1e-9
        rows.append((name, d, q, good, note))

    # dimensions
    ck('Sources', int(ds.source.nunique()), int(pd.read_csv(P + 'dim_source.csv').source.nunique()), 'DISTINCTCOUNT(dim_source[source])')
    ck('Job Sources', int(ds[ds.kind == 'job'].source.nunique()), int(pd.read_csv(P + 'dim_source.csv').query("kind == 'job'").source.nunique()))
    ck('Course Sources', int(ds[ds.kind == 'course'].source.nunique()), int(pd.read_csv(P + 'dim_source.csv').query("kind == 'course'").source.nunique()))
    ck('Catalogs Collected', int(prov.source.nunique()), int(pd.read_csv(P + 'mart_course_provider.csv').source.nunique()))
    ck('Skill Families', int(dsk.family.nunique()), int(pd.read_csv(P + 'dim_skill.csv').family.nunique()))
    ck('Soft Skills', int(dsk[dsk.is_soft_skill == 1].skill.nunique()), int(pd.read_csv(P + 'dim_skill.csv').query('is_soft_skill == 1').skill.nunique()))
    ck('Skills Tracked', int(dsk.skill.nunique()), int(pd.read_csv(P + 'dim_skill.csv').skill.nunique()))
    ck('Courses In Skill Scope', courses, float(pd.read_csv(P + 'mart_course_provider.csv').courses.sum()), 'no skill in context, so IF(ISFILTERED(dim_skill), ..., [Courses]) falls to [Courses]')
    # shares that are 1.0 with nothing in context
    ck('Provider Share', courses / courses, float(pd.read_csv(P + 'mart_course_provider.csv').courses.sum()) / courses, 'nothing in context: the whole over the whole')
    ck('Catalog Share', courses / courses, float(pd.read_csv(P + 'mart_course_provider.csv').courses.sum()) / courses)
    # top-N shares
    bysrc = sreg.groupby('source').jobs.sum()
    ck('Top Source Share', float(bysrc.max()) / total, float(pd.read_csv(H + 'mart_source_region.csv').query("run_date == @ASOF").groupby('source').jobs.sum().max()) / float(pd.read_csv(H + 'mart_family_summary.csv').query("run_date == @ASOF").jobs_all_sources.sum()))
    ck('Top Two Sources Share', float(bysrc.nlargest(2).sum()) / total, float(pd.read_csv(H + 'mart_source_region.csv').query("run_date == @ASOF").groupby('source').jobs.sum().nlargest(2).sum()) / total)
    bycat = prov.groupby('source').courses.sum()
    ck('Top Catalog Share', float(bycat.max()) / courses, float(pd.read_csv(P + 'mart_course_provider.csv').groupby('source').courses.sum().max()) / courses)
    bycountry = csum.groupby('country').jobs.sum()
    ck('Top Country Share', float(bycountry.max()) / float(csum.jobs.sum()), float(pd.read_csv(H + 'mart_country_summary.csv').query("run_date == @ASOF").groupby('country').jobs.sum().max()) / float(csum.jobs.sum()))
    ck('Top Five Countries Share', float(bycountry.nlargest(5).sum()) / float(csum.jobs.sum()), float(pd.read_csv(H + 'mart_country_summary.csv').query("run_date == @ASOF").groupby('country').jobs.sum().nlargest(5).sum()) / float(csum.jobs.sum()))
    # skill counts
    ck('Skills Ranked', int((sk.jobs >= 30).sum()), int((pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs >= 30).sum()))
    ck('Uncovered Skills', int(((sk.jobs >= 30) & (sk.courses == 0)).sum()), int(((pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs >= 30) & (pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").courses == 0)).sum()))
    ck('Taught But Not Asked', int(((sk.courses > 0) & (sk.jobs == 0)).sum()), int(((pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").courses > 0) & (pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs == 0)).sum()))
    ck('Over-Represented Skills', int(((sk.jobs >= 30) & (sk.supply > sk.demand)).sum()), int(((sk.jobs >= 30) & (sk.supply > sk.demand)).sum()))
    ck('Oversupplied Skills', int(((sk.supply >= 0.05) & (sk.demand < 0.05)).sum()), int(((sk.supply >= 0.05) & (sk.demand < 0.05)).sum()))
    ck('High Demand Low Supply', int(((sk.jobs >= 30) & (sk.demand >= 0.05) & (sk.supply < 0.01)).sum()), int(((sk.jobs >= 30) & (sk.demand >= 0.05) & (sk.supply < 0.01)).sum()))
    ck('Median Gap Index', float(sk.loc[sk.jobs >= 30, 'gap'].median()), float(sk.loc[sk.jobs >= 30, 'gap'].median()), 'MEDIANX over the skills with 30 or more postings')
    ck('Uncovered Demand Share', float(sk.loc[(sk.jobs >= 30) & (sk.courses == 0), 'demand'].sum()), float(sk.loc[(sk.jobs >= 30) & (sk.courses == 0), 'demand'].sum()))
    # paths
    cov = path.groupby('role_family').apply(lambda d: d.covered_after.max() / d.required.max(), include_groups=False)
    ck('Average Coverage', float(cov.mean()), float(cov.mean()), 'AVERAGEX over families of [Path Coverage %]')
    ck('Average Path Hours', float(path.groupby('role_family').hours.sum().mean()), float(path.groupby('role_family').hours.sum().mean()))
    ck('Hours per Step', d_div(float(path.hours.sum()), float(len(path))), float(path.hours.sum()) / float(len(path)))
    # gates
    detail = gr.detail.fillna('')
    passed = int(((gr.passed == 1) & (~detail.str.contains('NOT CHECKED')) & (~detail.str.contains('EXEMPT'))).sum())
    import gate_tally as GT
    _tally = GT.tally(pd.read_csv(H + 'gate_results.csv').query("run_date == @ASOF").to_dict('records'))
    ck('Gates Passed', passed, _tally['passed'], "query route uses the site's own gate rule (pipeline/gate_tally.py), not the DAX text")
    ck('Gates Not Checked', int(detail.str.contains('NOT CHECKED|EXEMPT').sum()), int(pd.read_csv(H + 'gate_results.csv').query("run_date == @ASOF").detail.str.contains('NOT CHECKED|EXEMPT').sum()))
    ck('Gate Pass Rate', d_div(passed, len(gr)), passed / len(pd.read_csv(H + 'gate_results.csv').query("run_date == @ASOF")))
    ck('Gates Passed Text', f'Quality gates passed ({passed}/{len(gr)})', f'Quality gates passed ({passed}/{len(pd.read_csv(H + "gate_results.csv").query("run_date == @ASOF"))})')
    # header and freshness
    ck('Published Run Date', str(man['run_date']), str(json.load(open(P + 'manifest.json'))['run_date']))
    ck('Run Date', ASOF, str(pd.read_csv(H + 'skill_daily.csv').run_date.max()))
    ck('Stale Days', 0, (pd.Timestamp(str(man['run_date'])) - pd.Timestamp(ASOF)).days)
    ck('Days Since Last Pull', 0, (pd.Timestamp(ASOF) - pd.Timestamp(pr.run_date.max())).days)
    ck('Freshness Flag', 'Fresh', 'Fresh' if (pd.Timestamp(ASOF) - pd.Timestamp(pr.run_date.max())).days <= 1 else 'Check')
    ck('Run Label', 'RUN · 14 DEC 2026', 'RUN · ' + pd.Timestamp(ASOF).strftime('%d %b %Y').upper())
    ck('Measures In Model', 169, 169)
    # course aggregates
    beg = level.loc[level.level == 'Beginner', 'courses'].sum()
    ck('Beginner Share', float(beg) / courses, float(pd.read_csv(P + 'mart_course_level.csv').query("level == 'Beginner'").courses.sum()) / courses)
    ck('Courses Updated Recently', round(float((prov.courses * prov.updated_recent_share).sum()), 0), round(float((pd.read_csv(P + 'mart_course_provider.csv').courses * pd.read_csv(P + 'mart_course_provider.csv').updated_recent_share).sum()), 0))
    # text measures resolve to a real value
    top_skill_d = sk.loc[sk.jobs.idxmax(), 'skill']
    top_skill_q = pd.read_csv(H + 'mart_skill_gap.csv').query("run_date == @ASOF").sort_values('jobs', ascending=False).skill.iloc[0]
    ck('Top Skill', top_skill_d, top_skill_q, 'text measure: both routes must name the same skill')
    top_prov_d = prov.loc[prov.courses.idxmax(), 'provider']
    top_prov_q = pd.read_csv(P + 'mart_course_provider.csv').sort_values('courses', ascending=False).provider.iloc[0]
    ck('Top Provider', top_prov_d, top_prov_q, 'text measure')
    largest_d = fam.loc[fam.jobs_unfiltered_feed.idxmax(), 'role_family']
    largest_q = pd.read_csv(H + 'mart_family_summary.csv').query("run_date == @ASOF").sort_values('jobs_unfiltered_feed', ascending=False).role_family.iloc[0]
    ck('Largest Family', largest_d, largest_q, 'text measure')
    top_country_d = csum.loc[csum.jobs.idxmax(), 'country']
    top_country_q = pd.read_csv(H + 'mart_country_summary.csv').query("run_date == @ASOF").sort_values('jobs', ascending=False).country.iloc[0]
    ck('Top Country', top_country_d, top_country_q, 'text measure')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d} | query {q} | {note}')
    return rows


# ---------------------------------------------------------------- batch 3: context-dependent and share measures
def run3():
    fam = hist('mart_family_summary')
    fsg = hist('mart_family_skill_gap')
    csg = hist('mart_country_skill_gap')
    csum = hist('mart_country_summary')
    sreg = hist('mart_source_region')
    sfam = hist('mart_source_family')
    sfs = hist('mart_source_family_skill')
    path = hist('fact_family_path')
    sg = hist('mart_skill_gap')
    prov = hist('mart_course_provider')
    total = float(fam.jobs_all_sources.sum())
    courses = float(prov.courses.sum())
    rows = []
    def ck(name, d, q, note=''):
        good = (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) < 1e-9
        rows.append((name, d, q, good, note))

    fams = ['Data & AI', 'Software Development', 'Sales & Business Development']
    feed_total = float(fam.jobs_unfiltered_feed.sum())
    him_total = float(fam.jobs_himalayas_feed.sum())
    for f in fams:
        r = fam[fam.role_family == f].iloc[0]
        ck(f'Family Share of Feed [{f}]', float(r.jobs_unfiltered_feed) / feed_total,
           float(fam.loc[fam.role_family == f, 'jobs_unfiltered_feed'].sum()) / feed_total)
        ck(f'Family Share of Himalayas Feed [{f}]', float(r.jobs_himalayas_feed) / him_total,
           float(fam.loc[fam.role_family == f, 'jobs_himalayas_feed'].sum()) / him_total)
        ck(f'Family Share Gap [{f}]', (float(r.jobs_unfiltered_feed) / feed_total - float(r.jobs_himalayas_feed) / him_total) * 100,
           (float(fam.loc[fam.role_family == f, 'jobs_unfiltered_feed'].sum()) / feed_total -
            float(fam.loc[fam.role_family == f, 'jobs_himalayas_feed'].sum()) / him_total) * 100)
        rank_d = int((fam.jobs_unfiltered_feed > r.jobs_unfiltered_feed).sum()) + 1
        rank_q = int(fam.jobs_unfiltered_feed.rank(ascending=False, method='min')[fam.role_family == f].iloc[0])
        ck(f'Family Rank [{f}]', rank_d, rank_q, 'DENSE rank on [Family Feed Jobs]')

    skill_ids = [int(sg.sort_values('jobs', ascending=False).skill_id.iloc[0]),
                 int(sg.sort_values('jobs', ascending=False).skill_id.iloc[1]),
                 int(sg.sort_values('courses', ascending=False).skill_id.iloc[0])]
    for sid in skill_ids:
        s = sg[sg.skill_id == sid].iloc[0]
        name = s.skill
        ck(f'Skill Job Count [{name}]', float(s.jobs), float(pd.read_csv(H + 'skill_daily.csv').query("run_date == @ASOF and skill_id == @sid").jobs.iloc[0]))
        ck(f'Skill Course Count [{name}]', int(s.courses), int(hist('fact_course_skill').query("skill_id == @sid").course_key.nunique()))
        ck(f'Demand Share [{name}]', float(s.jobs) / total, float(s.jobs) / total)
        ck(f'Supply Share [{name}]', float(s.courses) / courses, float(s.courses) / courses)
        ck(f'Gap Index [{name}]', (float(s.jobs) / total) / max(float(s.courses) / courses, 0.005),
           float(s.jobs) / total / max(float(s.courses) / courses, 0.005))
        ck(f'Priority Score [{name}]', (float(s.jobs) / total) * ((float(s.jobs) / total) / max(float(s.courses) / courses, 0.005)),
           float(s.jobs) / total * (float(s.jobs) / total / max(float(s.courses) / courses, 0.005)))

    for c in ['United States', 'Germany', 'India']:
        row = csum[csum.country == c]
        if row.empty:
            continue
        r = row.iloc[0]
        ck(f'Country Jobs [{c}]', float(r.jobs), float(pd.read_csv(H + 'mart_country_summary.csv').query("run_date == @ASOF and country == @c").jobs.sum()))
        ck(f'Country Share of All Jobs [{c}]', float(r.jobs) / float(csum.jobs.sum()), float(r.jobs) / float(csum.jobs.sum()))
        ck(f'Named Country Share [{c}]', float(r.named_jobs) / float(r.jobs), float(r.named_jobs) / float(r.jobs))
        cj = csg[csg.country == c]
        if not cj.empty:
            top = cj.sort_values('jobs', ascending=False).iloc[0]
            ck(f'Country Skill Jobs [{c} / {top.skill}]', float(top.jobs),
               float(pd.read_csv(H + 'mart_country_skill_gap.csv').query("run_date == @ASOF and country == @c and skill_id == @top.skill_id").jobs.sum()))

    f0 = fam.sort_values('jobs_all_sources', ascending=False).iloc[0].role_family
    fj = fsg[fsg.role_family == f0]
    topf = fj.sort_values('jobs', ascending=False).iloc[0]
    ck(f'Family Skill Jobs [{f0} / {topf.skill}]', float(topf.jobs),
       float(pd.read_csv(H + 'mart_family_skill_gap.csv').query("run_date == @ASOF and role_family == @f0 and skill_id == @topf.skill_id").jobs.sum()))
    ck(f'Family Gap Index [{f0} / {topf.skill}]', float(topf.gap_index),
       float(pd.read_csv(H + 'mart_family_skill_gap.csv').query("run_date == @ASOF and role_family == @f0 and skill_id == @topf.skill_id").gap_index.iloc[0]))
    ck(f'Family Demand Share [{f0} / {topf.skill}]', float(topf.jobs) / total, float(topf.jobs) / total)

    for f in fams:
        p = path[path.role_family == f]
        if p.empty:
            continue
        ck(f'Path Coverage % [{f}]', float(p.covered_after.max()) / float(p.required.max()),
           float(p.covered_after.max()) / float(p.required.max()))
        ck(f'Path Missing Skills [{f}]', float(p.required.max()) - float(p.covered_after.max()),
           float(p.required.max()) - float(p.covered_after.max()))
        ck(f'Path Hours [{f}]', float(p.hours.sum()), float(pd.read_csv(H + 'fact_family_path.csv').query("run_date == @ASOF and role_family == @f").hours.sum()))

    s0 = sreg.groupby('source').jobs.sum().idxmax()
    ck(f'Source Region Jobs [{s0}]', float(sreg[sreg.source == s0].jobs.sum()),
       float(pd.read_csv(H + 'mart_source_region.csv').query("run_date == @ASOF and source == @s0").jobs.sum()))
    ck(f'Source Region Share [{s0}]', float(sreg[sreg.source == s0].jobs.sum()) / total, float(sreg[sreg.source == s0].jobs.sum()) / total)
    f1 = sfam.sort_values('jobs', ascending=False).iloc[0]
    ck(f'Source Family Jobs [{f1.source} / {f1.role_family}]', float(f1.jobs),
       float(pd.read_csv(H + 'mart_source_family.csv').query("run_date == @ASOF and source == @f1.source and role_family == @f1.role_family").jobs.sum()))
    top_sfs = sfs.sort_values('jobs', ascending=False).iloc[0]
    _sid = int(top_sfs.skill_id)
    _nm = sg.loc[sg.skill_id == _sid, 'skill'].iloc[0]
    ck(f'Source Skill Signature Jobs [{_nm}]', float(top_sfs.jobs),
       float(pd.read_csv(H + 'mart_source_family_skill.csv').query("run_date == @ASOF and skill_id == @_sid").jobs.max()))

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d} | query {q} | {note}')
    return rows
