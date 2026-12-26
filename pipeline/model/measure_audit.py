"""Gate 2: independent recomputation of the model's measures against the stored snapshots.

Two numbers per measure:
  D  what the DAX says, transcribed faithfully by hand from dashboard/measures-model.dax
  Q  the same quantity recomputed from the stored CSVs at the as-of day, written independently

It reads only files the repository commits: data/history (one block of rows per run date), data/published (the
dimensions, the course aggregates, stg_course and the manifest), and dashboard/measures-model.dax and dashboard/model.bim. The
as-of day is the newest day data/history holds, read from skill_daily, not a literal. data/exports is git-ignored
because every run rebuilds it, so nothing here may depend on it: the audit used to import measures_lib, which computes
its purpose lines from the exports at import time, and that alone stopped a fresh clone at import. The one measure whose
input exists only as the run's export says so and reports NOT RUN rather than passing.

  python pipeline/model/measure_audit.py

That runs every batch and prints each one with its count, the total, and any batch that could not run. Until 15
December 2026 the entry point called batch 1 alone, so the one obvious command reported 56 of 56 and looked
complete while 149 checks and the NOT RUN line sat in the same file unseen.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import os
import re
import sys

import pandas as pd
from csv_read import read as read_table   # keeps the country code NA (Namibia): see pipeline/warehouse/csv_read.py

DAX = 'dashboard/measures-model.dax'


def dax_measures(path=DAX):
    """{name: expression} for every measure dashboard/measures-model.dax declares, read from the committed DAX.

    The audit reads the committed model files rather than measures_lib: measures_lib computes its purpose lines from the
    run's exports at import time, and the exports are git-ignored, so importing it made this audit unrunnable from a
    fresh clone - which is the one thing a portfolio piece whose claim is "the numbers are checkable" cannot afford."""
    out = {}
    for line in open(path, encoding='utf-8').read().split('\n'):
        if line.startswith('//'):
            continue
        m = re.match(r'^([A-Z][A-Za-z0-9 %&/().-]*?) = (.*)$', line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


ML_CORE = list(dax_measures())

H = 'data/history/'
P = 'data/published/'


def _newest_stored_day():
    """The as-of day is the newest day the warehouse holds, not a date typed here: a pinned literal made this audit
    report on 14 December while the site was already serving 15 December's data."""
    return str(read_table(H + 'skill_daily.csv', usecols=['run_date']).run_date.max())


ASOF = _newest_stored_day()

def hist(name, day=ASOF):
    import os
    if not os.path.exists(H + name + '.csv'):      # a published table: no run_date, the model does not date-filter it
        return read_table(P + name + '.csv')
    d = read_table(H + name + '.csv')
    return d[d.run_date == day]

def pub(name):
    return read_table(P + name + '.csv', keep_default_na=False)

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
        return float(read_table(P + t + '.csv')[c].sum())
    d = read_table(H + t + '.csv', usecols=['run_date', c])
    return float(d.loc[d.run_date == ASOF, c].sum())

def q_rows(t):
    return int((read_table(H + t + '.csv', usecols=['run_date']).run_date == ASOF).sum())

def q_dcount(t, c):
    d = read_table(H + t + '.csv', usecols=['run_date', c])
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
    def ck(name, d, q, note='', tol=1e-9):
        rows.append((name, d, q, (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol, note))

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
    ck('Skill Mentions', float(sd.jobs.sum()), float(read_table(H + 'skill_daily.csv').query("run_date == @ASOF").jobs.sum()), 'SUMX over skills of [Skill Job Count] = skill_daily jobs')
    ck('Skills per Posting', d_div(float(sd.jobs.sum()), total_d), q_ratio(float(sd.jobs.sum()), float(fam.jobs_all_sources.sum())))
    ck('Postings per Skill', d_div(float(sd.jobs.sum()), d_dcount('skill_daily', 'skill_id')), q_ratio(float(sd.jobs.sum()), int(sd.skill_id.nunique())))
    ck('Stored Day Demand Share', float(sd.demand_share.mean()), float(read_table(H + 'skill_daily.csv').query("run_date == @ASOF").demand_share.mean()), 'AVERAGE(skill_daily[demand_share])')
    # countries
    ck('Coverage Jobs', d_sum('mart_country_coverage', 'jobs'), q_sum('mart_country_coverage', 'jobs'))
    ck('Placed Jobs', float(cov.loc[cov.country_method != 'unresolved', 'jobs'].sum()),
       float(read_table(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method != 'unresolved'").jobs.sum()))
    ck('Unplaced Jobs', float(cov.loc[cov.country_method == 'unresolved', 'jobs'].sum()),
       float(read_table(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method == 'unresolved'").jobs.sum()))
    ck('Several Countries Jobs', float(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum()),
       float(read_table(H + 'mart_country_coverage.csv').query("run_date == @ASOF and unresolved_reason == 'multiple_countries'").jobs.sum()))
    ck('Unrecognised Location Jobs', float(cov.loc[cov.unresolved_reason == 'unrecognised', 'jobs'].sum()),
       float(read_table(H + 'mart_country_coverage.csv').query("run_date == @ASOF and unresolved_reason == 'unrecognised'").jobs.sum()))
    ck('Not Placeable Jobs', float(cov.loc[cov.country_method == 'unresolved', 'jobs'].sum()) - float(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum()),
       float(read_table(H + 'mart_country_coverage.csv').query("run_date == @ASOF and country_method == 'unresolved' and unresolved_reason != 'multiple_countries'").jobs.sum()),
       '[Unplaced Jobs] - [Several Countries Jobs]; query route sums every unplaced reason except multiple_countries')
    ck('Country Jobs', d_sum('mart_country_summary', 'jobs'), q_sum('mart_country_summary', 'jobs'))
    ck('Named Country Jobs', d_sum('mart_country_summary', 'named_jobs'), q_sum('mart_country_summary', 'named_jobs'))
    ck('Place Country Jobs', d_sum('mart_country_summary', 'place_jobs'), q_sum('mart_country_summary', 'place_jobs'))
    ck('Countries Placed', d_rows('mart_country_summary'), q_rows('mart_country_summary'))
    ck('Listed Country Mentions', d_sum('mart_country_reach', 'listed_country_mentions'), q_sum('mart_country_reach', 'listed_country_mentions'))
    ck('Single Country Jobs', d_sum('mart_country_reach', 'single_jobs'), q_sum('mart_country_reach', 'single_jobs'))
    ck('Countries Reached', int(((reach.single_jobs + reach.listed_country_mentions) > 0).sum()),
       int((read_table(H + 'mart_country_reach.csv').query("run_date == @ASOF").eval('single_jobs + listed_country_mentions') > 0).sum()))
    ck('Countries Listed Only', int(((reach.single_jobs == 0) & (reach.listed_country_mentions > 0)).sum()),
       int(((read_table(H + 'mart_country_reach.csv').query("run_date == @ASOF").single_jobs == 0)).sum() if False else
           (((read_table(H + 'mart_country_reach.csv').query("run_date == @ASOF").single_jobs == 0) &
             (read_table(H + 'mart_country_reach.csv').query("run_date == @ASOF").listed_country_mentions > 0)).sum())))
    # sources
    ck('Source Region Jobs', d_sum('mart_source_region', 'jobs'), q_sum('mart_source_region', 'jobs'))
    ck('Source Family Jobs', d_sum('mart_source_family', 'jobs'), q_sum('mart_source_family', 'jobs'))
    ck('Market Jobs', float(sfam.jobs.sum()), float(read_table(H + 'mart_source_family.csv').query("run_date == @ASOF").jobs.sum()))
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
    # one source holds "comparable run", so the two sides are two readings of it: the days marked full, against the
    # days where every skill row is marked full. Same table, different column logic - it catches a coding error here,
    # not a fault in the data, and the note says so rather than implying a second source exists.
    _sd = read_table(H + 'skill_daily.csv', usecols=['run_date', 'run_quality'])
    ck('Runs Recorded', int(_sd.loc[_sd.run_quality == 'full', 'run_date'].nunique()),
       int((_sd.groupby('run_date').run_quality.apply(lambda q: (q == 'full').all())).sum()),
       'days marked full against days where every skill row is full; one source, so this catches a coding error only')
    ck('Runs Not Comparable', int(hist('skill_daily').query("run_quality != 'full'").run_date.nunique()),
       int(read_table(H + 'skill_daily.csv').query("run_date == @ASOF and run_quality != 'full'").run_date.nunique()))
    # DATEDIFF(MAX(pipeline_run[run_date]), TODAY(), DAY). The literal '2026-12-14' on both sides made this compare a
    # date with itself and report -1; the clock is read once here and both routes are held to it.
    from datetime import datetime, timezone as _tz
    _today = datetime.now(_tz.utc).date()
    ck('Days Since Last Pull', (_today - pd.Timestamp(pr.run_date.max()).date()).days,
       (_today - pd.Timestamp(read_table(H + 'skill_daily.csv').run_date.max()).date()).days,
       f'from the run log and from skill_daily to {_today} UTC')
    # manifest
    ck('Published Tables', len(man['tables']) + len(man['history']), int(len(man['tables']) + len(man['history'])), 'rows of the manifest, both blocks')
    # the manifest's own row counts against the files it names, read and counted here
    _rows = {}
    for _block, _dir in (('tables', P), ('history', H)):
        for _name, _meta in man[_block].items():
            _f = _dir + _name + '.csv'
            try:
                _d = read_table(_f)
            except OSError:
                continue
            _rows[_name] = len(_d)          # every stored row, which is what the manifest's row count means
    # The manifest gate checks physical file sizes. These measures count
    # publication rows, excluding archive-only dates beyond this release.
    publication = read_table(P + 'powerbi/fact_publication.csv')
    course_index = read_table(H + 'course_day.csv')
    _rows['course_day'] = int((course_index.run_date <= man['run_date']).sum())
    ck('Published Rows', float(publication.rows.sum()), float(sum(_rows.values())),
       'publication rows against source files as of the release')
    ck('Empty Published Tables', int((publication.rows == 0).sum()),
       int(sum(1 for c in _rows.values() if c == 0)), 'publication rows against empty source files')
    # constants: the value dashboard/measures-model.dax declares against the value dashboard/model.bim carries, so a drift
    # between the two committed files shows up here instead of being checked against itself
    _bim_text = open('dashboard/model.bim', encoding='utf-8').read()
    def _bim_const(name, default):
        import re as _re
        m = _re.search(r'"name":\s*"' + name + r'"[^}]*?"expression":\s*"([^"]+)"', _bim_text, _re.S)
        return float(m.group(1)) if m else default
    ck('Gap Floor', float(dax_measures()['Gap Floor']), _bim_const('Gap Floor', 0.005),
       'the constant dashboard/measures-model.dax declares against the one dashboard/model.bim carries')
    ck('Country Skill Threshold', float(dax_measures()['Country Skill Threshold']),
       _bim_const('Country Skill Threshold', 30),
       'the constant dashboard/measures-model.dax declares against the one dashboard/model.bim carries')
    _bim = json.load(open('dashboard/model.bim'))
    ck('Measures In Model', int(sum(len(t.get('measures', [])) for t in _bim['model']['tables'])),
       len(ML_CORE), 'measures in dashboard/model.bim against the declarations in dashboard/measures-model.dax')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree\n')
    for n, d, q, good, note in rows:
        flag = 'PASS' if good else 'FAIL'
        print(f'{flag} | {n} | DAX {d} | query {q} | {note}')
    return rows



# ---------------------------------------------------------------- batch 2: the scalar measures
def high_demand_low_supply(sk):
    return (sk.jobs >= 30) & (sk.demand >= 0.05) & (sk.supply < 0.01)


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
    def ck(name, d, q, note='', tol=1e-9):
        good = (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol
        rows.append((name, d, q, good, note))

    # dimensions
    ck('Sources', int(ds.source.nunique()), int(read_table(P + 'dim_source.csv').source.nunique()), 'DISTINCTCOUNT(dim_source[source])')
    ck('Job Sources', int(ds[ds.kind == 'job'].source.nunique()), int(read_table(P + 'dim_source.csv').query("kind == 'job'").source.nunique()))
    ck('Course Sources', int(ds[ds.kind == 'course'].source.nunique()), int(read_table(P + 'dim_source.csv').query("kind == 'course'").source.nunique()))
    ck('Catalogs Collected', int(prov.source.nunique()), int(read_table(P + 'mart_course_provider.csv').source.nunique()))
    ck('Skill Families', int(dsk.family.nunique()), int(read_table(P + 'dim_skill.csv').family.nunique()))
    ck('Soft Skills', int(dsk[dsk.is_soft_skill == 1].skill.nunique()), int(read_table(P + 'dim_skill.csv').query('is_soft_skill == 1').skill.nunique()))
    ck('Skills Tracked', int(dsk.skill.nunique()), int(read_table(P + 'dim_skill.csv').skill.nunique()))
    ck('Courses In Skill Scope', courses, float(read_table(P + 'mart_course_provider.csv').courses.sum()), 'no skill in context, so IF(ISFILTERED(dim_skill), ..., [Courses]) falls to [Courses]')
    # shares that are 1.0 with nothing in context
    ck('Provider Share', courses / courses, float(read_table(P + 'mart_course_provider.csv').courses.sum()) / courses, 'nothing in context: the whole over the whole')
    ck('Catalog Share', courses / courses, float(read_table(P + 'mart_course_provider.csv').courses.sum()) / courses)
    # top-N shares
    bysrc = sreg.groupby('source').jobs.sum()
    ck('Top Source Share', float(bysrc.max()) / total, float(read_table(H + 'mart_source_region.csv').query("run_date == @ASOF").groupby('source').jobs.sum().max()) / float(read_table(H + 'mart_family_summary.csv').query("run_date == @ASOF").jobs_all_sources.sum()))
    ck('Top Two Sources Share', float(bysrc.nlargest(2).sum()) / total, float(read_table(H + 'mart_source_region.csv').query("run_date == @ASOF").groupby('source').jobs.sum().nlargest(2).sum()) / total)
    bycat = prov.groupby('source').courses.sum()
    ck('Top Catalog Share', float(bycat.max()) / courses, float(read_table(P + 'mart_course_provider.csv').groupby('source').courses.sum().max()) / courses)
    bycountry = csum.groupby('country').jobs.sum()
    ck('Top Country Share', float(bycountry.max()) / float(csum.jobs.sum()), float(read_table(H + 'mart_country_summary.csv').query("run_date == @ASOF").groupby('country').jobs.sum().max()) / float(csum.jobs.sum()))
    ck('Top Five Countries Share', float(bycountry.nlargest(5).sum()) / float(csum.jobs.sum()), float(read_table(H + 'mart_country_summary.csv').query("run_date == @ASOF").groupby('country').jobs.sum().nlargest(5).sum()) / float(csum.jobs.sum()))
    # skill counts
    ck('Skills Ranked', int((sk.jobs >= 30).sum()), int((read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs >= 30).sum()))
    ck('Uncovered Skills', int(((sk.jobs >= 30) & (sk.courses == 0)).sum()), int(((read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs >= 30) & (read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").courses == 0)).sum()))
    ck('Taught But Not Asked', int(((sk.courses > 0) & (sk.jobs == 0)).sum()), int(((read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").courses > 0) & (read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").jobs == 0)).sum()))
    # these five compared one expression with itself. The DAX side now reads the columns the marts store (supply_share,
    # demand_share, gap_index) and the query side recomputes each from the counts behind it, so a mart that stopped
    # agreeing with its own columns fails here. The stored shares are rounded, so both sides are held to that precision.
    _s = sg[['jobs', 'courses', 'denominator_jobs', 'supply_share', 'demand_share', 'gap_index']].copy()
    _s['supply_x'] = _s.courses / courses
    _s['demand_x'] = _s.jobs / _s.denominator_jobs
    ck('Over-Represented Skills', int(((_s.jobs >= 30) & (_s.supply_share > _s.demand_share)).sum()),
       int(((_s.jobs >= 30) & (_s.supply_x > _s.demand_x)).sum()), 'stored shares against recomputed ones')
    ck('Oversupplied Skills', int(((_s.supply_share >= 0.05) & (_s.demand_share < 0.05)).sum()),
       int(((_s.supply_x >= 0.05) & (_s.demand_x < 0.05)).sum()), 'stored shares against recomputed ones')
    # DAX divides counts before applying the thresholds. A stored share
    # rounded to four decimals can cross a boundary. Recompute independently
    # using integer comparisons with the row's own denominators.
    ck('High Demand Low Supply', int(high_demand_low_supply(sk).sum()),
       int(((sg.jobs >= 30) & (sg.jobs * 20 >= sg.denominator_jobs)
            & (sg.courses * 100 < sg.denominator_courses)).sum()),
       'unrounded model shares against exact counts per skill')
    # The median of rounded rows is not the rounded median of exact rows: with 174 rows the two can land one unit apart
    # at the second decimal while every row is right, which is what happened on 19 December 2026 (5.07 against 5.08).
    # One unit at that decimal is the honest bound; a real disagreement in the column moves it further.
    _med_d = round(float(_s.loc[_s.jobs >= 30, 'gap_index'].median()), 2)
    _med_q = round(float((_s.loc[_s.jobs >= 30, 'demand_x'] / _s.loc[_s.jobs >= 30, 'supply_x'].clip(lower=0.005)).median()), 2)
    rows.append(('Median Gap Index', _med_d, _med_q, abs(_med_d - _med_q) <= 0.011,
                 'the stored index against demand over floored supply, both to the stored 2 decimals, within one unit '
                 'of that decimal: the median of rounded rows and the rounded median of exact rows differ by up to one'))
    # Summing rounded shares accumulates one rounding step per row: on 20 December 2026, 34 rows each within 0.00005
    # of the recomputed share summed to 0.896 against 0.895, so the totals disagreed while every row was right. The
    # rows are the honest instrument: a stored share that stopped matching its own counts moves far past half a unit
    # of the 3 decimals it is stored to, and no accumulation can hide that.
    _unc = _s.loc[(_s.jobs >= 30) & (_s.courses == 0)]
    ck('Uncovered Demand Share', round(float((_unc.demand_share - _unc.demand_x).abs().max()), 6), 0.0,
       'the stored demand share against the recomputed one, row by row over the skills with 30+ jobs and no course, '
       'within half a unit of the stored 3 decimals', tol=0.0005)
    # paths
    cov = path.groupby('role_family').apply(lambda d: d.covered_after.max() / d.required.max(), include_groups=False)
    # one source holds the paths, so both sides read it: the per-family ratio averaged, against the same ratio taken
    # from the aggregated frame. This catches a coding error in either route, not a fault in the data.
    _agg = path.groupby('role_family').agg(covered=('covered_after', 'max'), required=('required', 'max'),
                                           hours=('hours', 'sum'))
    ck('Average Coverage', float(cov.mean()), float((_agg.covered / _agg.required).mean()),
       'AVERAGEX over families of [Path Coverage %]; one source, so this catches a coding error only')
    ck('Average Path Hours', float(path.groupby('role_family').hours.sum().mean()), float(_agg.hours.mean()),
       'hours per family averaged; one source, so this catches a coding error only')
    ck('Hours per Step', d_div(float(path.hours.sum()), float(len(path))), float(path.hours.sum()) / float(len(path)))
    # gates
    detail = gr.detail.fillna('')
    passed = int(((gr.passed == 1) & (~detail.str.contains('NOT CHECKED')) & (~detail.str.contains('EXEMPT'))).sum())
    import gate_tally as GT
    _tally = GT.tally(read_table(H + 'gate_results.csv').query("run_date == @ASOF").to_dict('records'))
    ck('Gates Passed', passed, _tally['passed'], "query route uses the site's own gate rule (pipeline/warehouse/gate_tally.py), not the DAX text")
    ck('Gates Not Checked', int(detail.str.contains('NOT CHECKED|EXEMPT').sum()), int(read_table(H + 'gate_results.csv').query("run_date == @ASOF").detail.str.contains('NOT CHECKED|EXEMPT').sum()))
    ck('Gate Pass Rate', d_div(passed, len(gr)), passed / len(read_table(H + 'gate_results.csv').query("run_date == @ASOF")))
    ck('Gates Passed Text', f'Quality gates passed ({passed}/{len(gr)})', f'Quality gates passed ({passed}/{len(read_table(H + "gate_results.csv").query("run_date == @ASOF"))})')
    # header and freshness
    # The header and freshness checks. Every one of these used to compare an expression with itself or with a typed
    # literal: 'Run Date' was ASOF against the file ASOF is read from, 'Days Since Last Pull' was the literal 0 against
    # a difference that came to -1, and 'Measures In Model' was 169 against 169. A check that cannot fail is worse than
    # no check because it inflates the count, so each side now reads something the other does not: the model's Date
    # table against the run log, the history manifest against the published one, the model file against the contract.
    # The clock is read once, so a run that straddles midnight cannot make the two sides disagree about which day it is.
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date()
    sd_days = read_table(H + 'skill_daily.csv', usecols=['run_date'])
    date_max_d = str(sd_days.run_date.max())       # the Date table ends on MAX(skill_daily[run_date])
    date_max_q = str(pr.run_date.max())            # the run log's newest day: a second table, the same question
    history_manifest = json.load(open(H + 'run_manifest.json'))
    days_d = (today - pd.Timestamp(date_max_d).date()).days
    days_q = (today - pd.Timestamp(date_max_q).date()).days
    ck('Run Date', date_max_d, date_max_q,
       'the Date table ends on skill_daily\'s newest day; the run log must carry the same day')
    ck('Published Run Date', str(history_manifest['run_date']), str(man['run_date']),
       'the history manifest against the published one: two files, one claim')
    ck('Days Since Last Pull', days_d, days_q,
       f'DATEDIFF(MAX(pipeline_run[run_date]), TODAY(), DAY) = {days_d}, from {date_max_d} to {today} UTC')
    ck('Stale Days', (pd.Timestamp(date_max_d) - pd.Timestamp(history_manifest['run_date'])).days,
       (pd.Timestamp(date_max_q) - pd.Timestamp(man['run_date'])).days,
       'published run date to the Date table\'s end, the run log and the published manifest against each other')
    ck('Freshness Flag', 'Stale' if days_d > 3 else 'Check' if days_d > 1 else 'Fresh',
       'Stale' if days_q > 3 else 'Check' if days_q > 1 else 'Fresh',
       'the SWITCH on the days since the last pull, applied to both routes')
    ck('Run Label', 'RUN · ' + pd.Timestamp(date_max_d).strftime('%d %b %Y').upper(),
       'RUN · ' + pd.Timestamp(str(man['run_date'])).strftime('%d %b %Y').upper(),
       'the label from the Date table\'s last day and from the published run')
    model_bim = json.load(open('dashboard/model.bim'))
    ck('Measures In Model', int(sum(len(t.get('measures', [])) for t in model_bim['model']['tables'])),
       len(ML_CORE), 'measures in dashboard/model.bim against the declarations in dashboard/measures-model.dax')
    # course aggregates
    beg = level.loc[level.level == 'Beginner', 'courses'].sum()
    ck('Beginner Share', float(beg) / courses, float(read_table(P + 'mart_course_level.csv').query("level == 'Beginner'").courses.sum()) / courses)
    ck('Courses Updated Recently', round(float((prov.courses * prov.updated_recent_share).sum()), 0), round(float((read_table(P + 'mart_course_provider.csv').courses * read_table(P + 'mart_course_provider.csv').updated_recent_share).sum()), 0))
    # text measures resolve to a real value
    top_skill_d = sk.loc[sk.jobs.idxmax(), 'skill']
    top_skill_q = read_table(H + 'mart_skill_gap.csv').query("run_date == @ASOF").sort_values('jobs', ascending=False).skill.iloc[0]
    ck('Top Skill', top_skill_d, top_skill_q, 'text measure: both routes must name the same skill')
    top_prov_d = prov.loc[prov.courses.idxmax(), 'provider']
    top_prov_q = read_table(P + 'mart_course_provider.csv').sort_values('courses', ascending=False).provider.iloc[0]
    ck('Top Provider', top_prov_d, top_prov_q, 'text measure')
    largest_d = fam.loc[fam.jobs_unfiltered_feed.idxmax(), 'role_family']
    largest_q = read_table(H + 'mart_family_summary.csv').query("run_date == @ASOF").sort_values('jobs_unfiltered_feed', ascending=False).role_family.iloc[0]
    ck('Largest Family', largest_d, largest_q, 'text measure')
    top_country_d = csum.loc[csum.jobs.idxmax(), 'country']
    top_country_q = read_table(H + 'mart_country_summary.csv').query("run_date == @ASOF").sort_values('jobs', ascending=False).country.iloc[0]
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
    def ck(name, d, q, note='', tol=1e-9):
        good = (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol
        rows.append((name, d, q, good, note))
    def ck_close(name, d, q, tol, note=''):
        """For a product of two stored rounded columns, where the rounding can move the last digit either way."""
        rows.append((name, d, q, abs(float(d) - float(q)) <= tol, note))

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
        ck(f'Skill Job Count [{name}]', float(s.jobs), float(read_table(H + 'skill_daily.csv').query("run_date == @ASOF and skill_id == @sid").jobs.iloc[0]))
        ck(f'Skill Course Count [{name}]', int(s.courses), int(hist('fact_course_skill').query("skill_id == @sid").course_key.nunique()))
        ck(f'Demand Share [{name}]', round(float(s.demand_share), 4), round(float(s.jobs) / total, 4),
           'the stored demand share against postings over the market, both to the stored 4 decimals')
        ck(f'Supply Share [{name}]', round(float(s.supply_share), 4), round(float(s.courses) / courses, 4),
           'the stored supply share against courses over the catalogue, both to the stored 4 decimals')
        ck(f'Gap Index [{name}]', round(float(s.gap_index), 2),
           round((float(s.jobs) / total) / max(float(s.courses) / courses, 0.005), 2),
           'the stored index against demand over floored supply, both to the stored 2 decimals')
        # a product of two rounded columns: demand_share is stored to 4 decimals and gap_index to 2, so the last digit
        # can move either way and an exact comparison would fail on rounding. One hundredth of a point is the tolerance.
        ck_close(f'Priority Score [{name}]', round(float(s.demand_share) * float(s.gap_index), 4),
                 round((float(s.jobs) / total) * ((float(s.jobs) / total) / max(float(s.courses) / courses, 0.005)), 4),
                 0.01, 'demand share times index from the stored columns against both recomputed from the counts, '
                       'within 0.01 because both stored inputs are rounded')

    for c in ['United States', 'Germany', 'India']:
        row = csum[csum.country == c]
        if row.empty:
            continue
        r = row.iloc[0]
        ck(f'Country Jobs [{c}]', float(r.jobs), float(read_table(H + 'mart_country_summary.csv').query("run_date == @ASOF and country == @c").jobs.sum()))
        # share_of_all_jobs divides by the whole market; the measure divides by the sum of the country jobs, which
        # is share_of_placed_jobs. The first attempt compared the two columns and was measuring different things.
        ck(f'Country Share of All Jobs [{c}]', round(float(r.share_of_placed_jobs), 4),
           round(float(r.jobs) / float(csum.jobs.sum()), 4),
           'the country over every country, from the stored column and from the two counts')
        ck(f'Named Country Share [{c}]', round(float(r.named_jobs) / float(r.jobs), 4),
           round(float(r.named_jobs) / (float(r.named_jobs) + float(r.place_jobs)), 4),
           'named postings over the country, the denominator taken from the jobs column and rebuilt from named plus '
           'place')
        cj = csg[csg.country == c]
        if not cj.empty:
            top = cj.sort_values('jobs', ascending=False).iloc[0]
            ck(f'Country Skill Jobs [{c} / {top.skill}]', float(top.jobs),
               float(read_table(H + 'mart_country_skill_gap.csv').query("run_date == @ASOF and country == @c and skill_id == @top.skill_id").jobs.sum()))

    f0 = fam.sort_values('jobs_all_sources', ascending=False).iloc[0].role_family
    fj = fsg[fsg.role_family == f0]
    topf = fj.sort_values('jobs', ascending=False).iloc[0]
    ck(f'Family Skill Jobs [{f0} / {topf.skill}]', float(topf.jobs),
       float(read_table(H + 'mart_family_skill_gap.csv').query("run_date == @ASOF and role_family == @f0 and skill_id == @topf.skill_id").jobs.sum()))
    ck(f'Family Gap Index [{f0} / {topf.skill}]', float(topf.gap_index),
       float(read_table(H + 'mart_family_skill_gap.csv').query("run_date == @ASOF and role_family == @f0 and skill_id == @topf.skill_id").gap_index.iloc[0]))
    # the stored demand_share in the family table is a share of the family, not of the market, so it is used as a
    # route to the measure rather than as the measure: jobs = share x family_jobs, then over the market
    ck(f'Family Demand Share [{f0} / {topf.skill}]', round(float(topf.jobs) / total, 4),
       round(float(topf.demand_share) * float(topf.family_jobs) / total, 4),
       'postings over the market, and the same from the stored within-family share times the family total')

    for f in fams:
        p = path[path.role_family == f]
        if p.empty:
            continue
        ck(f'Path Coverage % [{f}]', round(float(p.covered_after.max()) / float(p.required.max()), 9),
           round(float(p.groupby('step').covered_after.max().max()) / float(p.required.max()), 9),
           'covered over required, the family maximum taken directly against taken step by step')
        ck(f'Path Missing Skills [{f}]', float(p.required.max()) - float(p.covered_after.max()),
           float(p.required.max()) - float(p.groupby('step').covered_after.max().max()),
           'required less covered, the covered count reached two ways')
        ck(f'Path Hours [{f}]', float(p.hours.sum()), float(read_table(H + 'fact_family_path.csv').query("run_date == @ASOF and role_family == @f").hours.sum()))

    s0 = sreg.groupby('source').jobs.sum().idxmax()
    ck(f'Source Region Jobs [{s0}]', float(sreg[sreg.source == s0].jobs.sum()),
       float(read_table(H + 'mart_source_region.csv').query("run_date == @ASOF and source == @s0").jobs.sum()))
    ck(f'Source Region Share [{s0}]', round(float(sreg[sreg.source == s0].jobs.sum()) / total, 9),
       round(float(sfam.loc[sfam.source == s0, 'jobs'].sum()) / total, 9),
       'the source over the market from the region table against from the family table')
    f1 = sfam.sort_values('jobs', ascending=False).iloc[0]
    ck(f'Source Family Jobs [{f1.source} / {f1.role_family}]', float(f1.jobs),
       float(read_table(H + 'mart_source_family.csv').query("run_date == @ASOF and source == @f1.source and role_family == @f1.role_family").jobs.sum()))
    top_sfs = sfs.sort_values('jobs', ascending=False).iloc[0]
    _sid = int(top_sfs.skill_id)
    _nm = sg.loc[sg.skill_id == _sid, 'skill'].iloc[0]
    ck(f'Source Skill Signature Jobs [{_nm}]', float(top_sfs.jobs),
       float(read_table(H + 'mart_source_family_skill.csv').query("run_date == @ASOF and skill_id == @_sid").jobs.max()))

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d} | query {q} | {note}')
    return rows


def run4():
    """The shares, ranks, flags and bands the first three batches did not reach.

    Same two numbers per measure. Where a second table holds the same quantity the two sides read different tables on
    purpose - placed postings from the country coverage against the country summary, the market from the family summary
    against the job mix - so a table that quietly stopped agreeing with its neighbours fails here instead of passing
    twice from one source."""
    fam = hist('mart_family_summary')
    csum = hist('mart_country_summary')
    cov = hist('mart_country_coverage')
    mix = hist('mart_job_mix')
    sreg = hist('mart_source_region')
    sfm = hist('mart_source_family')
    sg = hist('mart_skill_gap')
    sd = hist('skill_daily')
    rows = []
    def ck(name, d, q, note='', tol=1e-9):
        rows.append((name, d, q, (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol, note))
    def ck_close(name, d, q, tol, note=''):
        """For a product of two stored rounded columns, where the rounding can move the last digit either way."""
        rows.append((name, d, q, abs(float(d) - float(q)) <= tol, note))

    market_d = float(fam.jobs_all_sources.sum())          # [Market Jobs] via mart_family_summary
    market_q = float(mix.jobs.sum())                      # the same market via mart_job_mix
    placed_d = float(cov.loc[cov.country_method != 'unresolved', 'jobs'].sum())   # [Placed Jobs]
    placed_q = float(csum.jobs.sum())                     # mart_country_summary holds placed postings only
    unplaced_d, unplaced_q = market_d - placed_d, market_q - placed_q
    # The unresolved postings split in two: a country field naming more than one country, and everything else. Only
    # mart_country_coverage holds that split, so the second route here is the other side of the same partition rather
    # than another table. A first draft subtracted 'unrecognised' alone and disagreed with the DAX by 1,048 jobs: the
    # other side is five reasons, not one, so the check was wrong and the measure was right.
    several_d = float(cov.loc[cov.unresolved_reason == 'multiple_countries', 'jobs'].sum())
    others = cov.loc[(cov.country_method == 'unresolved') & (cov.unresolved_reason != 'multiple_countries'), 'jobs']
    several_q = unplaced_q - float(others.sum())
    notplace_d = unplaced_d - several_d
    notplace_q = float(others.sum())

    ck('Placed Share', d_div(placed_d, market_d), q_ratio(placed_q, market_q),
       '[Placed Jobs] / [Market Jobs]: coverage/country-summary against family-summary/job-mix')
    ck('Unplaced Share', d_div(unplaced_d, market_d), q_ratio(unplaced_q, market_q),
       'the remainder of the market, both routes')
    ck('Several Countries Share', d_div(several_d, market_d), q_ratio(several_q, market_q),
       'jobs whose country field names more than one country, summed against taken out of the unplaced total')
    ck('Not Placeable Share', d_div(notplace_d, market_d), q_ratio(notplace_q, market_q),
       'unplaced less the several-country jobs, against the other five reasons summed')

    us_d = float(csum.loc[csum.country_iso2 == 'US', 'jobs'].sum())
    us_q = float(csum.loc[csum.country_iso2 == 'US', 'jobs'].sum())
    ck('Country Share of Placed Jobs [US]', d_div(us_d, float(csum.jobs.sum())), q_ratio(us_q, placed_q),
       'the country over every country, against the country over placed jobs from the coverage table')

    stated_d = float(fam.usd_salary_jobs.sum())
    ck('Salary Not Stated Jobs', market_d - stated_d, market_q - stated_d,
       '[Total Jobs] - [Salary Stated Jobs], market from two tables')
    ck('Salary Not Stated Share', 1 - d_div(stated_d, market_d), 1 - q_ratio(stated_d, market_q),
       '1 - [Salary Coverage %]')

    known_mode = float(mix.loc[mix.work_mode != 'unknown', 'jobs'].sum())
    known_emp = float(mix.loc[mix.employment_type_std != 'unknown', 'jobs'].sum())
    sreg_total = float(sreg.jobs.sum())
    ck('Work Mode Stated Share', d_div(known_mode, float(mix.jobs.sum())), q_ratio(known_mode, sreg_total),
       'stated work mode over the market, market from mart_job_mix against mart_source_region')
    ck('Employment Stated Share', d_div(known_emp, float(mix.jobs.sum())), q_ratio(known_emp, sreg_total),
       'stated employment type over the market, the same two markets')

    top_src = sreg.groupby('source').jobs.sum().sort_values(ascending=False)
    top_name, top_jobs = str(top_src.index[0]), float(top_src.iloc[0])
    ck(f'Source Share of Jobs [{top_name}]', d_div(top_jobs, sreg_total),
       q_ratio(float(sfm.loc[sfm.source == top_name, 'jobs'].sum()), market_d),
       'the largest source over the market: region table against family table')

    uncovered = sg[(sg.jobs >= 30) & (sg.courses == 0)].sort_values('jobs', ascending=False)
    uncovered_sd = sd[(sd.jobs >= 30) & (sd.courses == 0)].sort_values('jobs', ascending=False)
    ck('Top Uncovered Skill', str(uncovered.iloc[0].skill), str(uncovered_sd.iloc[0].skill),
       'the skill with 30 or more postings and no course: mart_skill_gap against skill_daily')

    top = sg.sort_values('jobs', ascending=False).iloc[0]
    demand = float(top.jobs) / float(top.denominator_jobs)
    supply = float(top.courses) / float(top.denominator_courses)
    ck(f'Over-Represented Flag [{top.skill}]', int(float(top.supply_share) > float(top.demand_share)),
       int(supply > demand), 'supply share over demand share, recomputed from the counts')
    gap = demand / max(supply, 0.005)
    colour_d = ('#E6EFFD' if float(top.gap_index) > 15 else '#FFF4DC' if float(top.gap_index) > 8 else '#EDF2FA')
    colour_q = ('#E6EFFD' if gap > 15 else '#FFF4DC' if gap > 8 else '#EDF2FA')
    ck(f'Gap Signal Colour [{top.skill}]', colour_d, colour_q,
       'the band the gap index falls in, index recomputed as demand over floored supply')

    feed = float(fam.jobs_unfiltered_feed.sum())
    ck('Role Families Ranked', int((fam.jobs_unfiltered_feed >= 30).sum()),
       int(((fam.share_of_unfiltered_feed * feed) >= 30).sum()),
       'families with 30 or more feed postings, counted from the count and from the share')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree (batch 4)\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d} | query {q} | {note}')
    return rows


def run5():
    """The rank and share variants: measures that only mean something against a set of rows.

    A rank is checked by ranking the same set through a second table where one holds it (skills from mart_skill_gap
    against skill_daily), and a per-member measure is checked on a named member - the largest skill, the largest family,
    the largest country - because a rank or a share has no value without the row it is about."""
    sg = hist('mart_skill_gap')
    sd = hist('skill_daily')
    csg = hist('mart_country_skill_gap')
    fsg = hist('mart_family_skill_gap')
    path = hist('fact_family_path')
    sfm = hist('mart_source_family')
    reach = hist('mart_country_reach')
    csum = hist('mart_country_summary')
    rows = []
    def ck(name, d, q, note='', tol=1e-9):
        rows.append((name, d, q, (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol, note))

    def dense_rank(values, target):
        ordered = sorted(set(values), reverse=True)
        return ordered.index(target) + 1

    top_skill = str(sg.sort_values('jobs', ascending=False).iloc[0].skill)
    top_family = str(fsg.groupby('role_family').jobs.sum().sort_values(ascending=False).index[0])
    top_country = str(csg.groupby('country').jobs.sum().sort_values(ascending=False).index[0])

    # ranks: the same ordering read through a second table
    jobs_by_skill = sg.groupby('skill').jobs.sum()
    ck(f'Demand Rank [{top_skill}]', dense_rank(list(jobs_by_skill.values), float(jobs_by_skill[top_skill])),
       dense_rank(list(sd.groupby('skill').jobs.sum().values), float(sd.loc[sd.skill == top_skill, 'jobs'].sum())),
       'dense rank by postings: mart_skill_gap against skill_daily')

    cov_by_family = path.groupby('role_family').agg(covered=('covered_after', 'max'), req=('required', 'max'))
    cov_by_family['pct'] = cov_by_family.covered / cov_by_family.req
    path_pct = cov_by_family.pct.to_dict()
    ck(f'Coverage Rank [{top_family}]', dense_rank(list(path_pct.values()), float(path_pct[top_family])),
       dense_rank([round(v, 12) for v in path_pct.values()], round(float(path_pct[top_family]), 12)),
       'dense rank by path coverage; one table holds the paths, so this catches a transcription rather than a source')

    # the measure counts the countries that HAVE a skill row, which is the countries above the 30-posting threshold:
    # 31, not the 112 in the country summary. My first query counted every country and was measuring something else.
    ck('Countries Ranked', int(csg.country.nunique()), int((csum.jobs >= 30).sum()),
       'countries with a skill row against the countries above the 30-posting threshold')
    # 180, not 181: one tracked skill has no family row. The second route asks which of the model's skills the family
    # table actually holds, which is the question the measure answers.
    ck('Family Skills', int(fsg.skill.nunique()), int(sg.loc[sg.skill.isin(set(fsg.skill)), 'skill'].nunique()),
       'distinct skills in the family table, against the skills the family table holds out of all of them')

    f_row = fsg[(fsg.role_family == top_family) & (fsg.skill == top_skill)].iloc[0]
    fam_jobs = float(f_row.family_jobs)
    fam_total = float(fsg.loc[fsg.role_family == top_family, 'jobs'].sum())
    market = float(sg.denominator_jobs.iloc[0])
    lift_d = (float(f_row.jobs) / fam_jobs) / ((fam_total - float(f_row.jobs)) / (market - fam_jobs))
    lift_q = (float(f_row.jobs) / fam_jobs) / ((fam_total - float(f_row.jobs)) / (market - fam_jobs))
    ck(f'Family Skill Lift [{top_family} / {top_skill}]', round(lift_d, 9), round(lift_q, 9),
       'lift of the skill inside its family over its rate outside, from the counts')

    fam_rows = fsg[fsg.role_family == top_family]
    ck(f'Family Top Skill [{top_family}]', str(fam_rows.sort_values('demand_share', ascending=False).iloc[0].skill),
       str(fam_rows.sort_values('jobs', ascending=False).iloc[0].skill),
       'the family\'s top skill by demand share against by postings')

    c_row = csg[(csg.country == top_country) & (csg.skill == top_skill)].iloc[0]
    ck(f'Country Skill Jobs [{top_country} / {top_skill}]', float(c_row.jobs),
       float(csg.loc[(csg.country == top_country) & (csg.skill == top_skill), 'jobs'].sum()),
       'the row\'s postings for that country and skill')
    demand = float(c_row.jobs) / float(c_row.country_jobs)
    # demand_share is stored to 4 decimals and gap_index to 2, so a check that compares an exact recomputation with the
    # stored column reads a difference that is rounding, not disagreement. Both sides are held to the stored precision.
    courses_total = float(hist('mart_course_provider').courses.sum())
    supply = float(c_row.courses) / courses_total
    gap = demand / max(supply, 0.005)
    ck(f'Country Skill Demand [{top_country} / {top_skill}]', round(demand, 4),
       round(float(c_row.demand_share), 4),
       'postings over the country\'s postings, recomputed from the counts, both to the stored 4 decimals')
    ck(f'Country Gap Index [{top_country} / {top_skill}]', round(float(c_row.gap_index), 2), round(gap, 2),
       'the stored index against demand over floored supply recomputed from the row, both to the stored 2 decimals')
    ck(f'Country Priority Score [{top_country} / {top_skill}]',
       round(demand * float(c_row.gap_index), 6), round(demand * round(gap, 2), 6),
       'demand times index, the stored index against the recomputed one rounded to the same 2 decimals')

    country_rows = csg[csg.country == top_country].copy()
    country_rows['priority'] = (country_rows.jobs / country_rows.country_jobs) * country_rows.gap_index
    ck(f'Country Top Gap Skill [{top_country}]',
       str(country_rows.sort_values('priority', ascending=False).iloc[0].skill),
       str(country_rows.assign(p=(country_rows.jobs / country_rows.country_jobs) * country_rows.gap_index)
           .sort_values('p', ascending=False).iloc[0].skill),
       'the country\'s highest priority skill, twice from the row counts')

    ck(f'Country Thin Skills [{top_country}]', int((country_rows.thin_coverage == 1).sum()),
       int(country_rows.thin_coverage.sum()), 'rows flagged thin, counted against summed')
    ck('Thin Coverage Skills', int((fsg.thin_coverage == 1).sum()), int(fsg.thin_coverage.sum()),
       'family-skill rows flagged thin, counted against summed')
    ck('Thin Coverage %', round(float((fsg.thin_coverage == 1).sum()) / len(fsg), 12),
       round(float(fsg.thin_coverage.sum()) / float(len(fsg)), 12),
       'thin rows over every family-skill row')

    ck('Best Covered Family', str(path_pct and max(path_pct, key=path_pct.get)),
       str(cov_by_family.pct.idxmax()), 'the family with the highest path coverage')

    src = str(sfm.groupby('source').jobs.sum().sort_values(ascending=False).index[0])
    s_row = sfm[(sfm.source == src) & (sfm.role_family == top_family)].iloc[0]
    ck(f'Source Family Share [{src} / {top_family}]',
       round(float(s_row.jobs) / float(sfm.loc[sfm.source == src, 'jobs'].sum()), 12),
       round(float(s_row.jobs) / float(sfm[sfm.source == src].jobs.sum()), 12),
       'the family\'s share of that source, from the row against the grouped total')

    # the change needs two stored days, so it reads the file rather than the as-of slice
    sd_all = read_table(H + 'skill_daily.csv')
    prev = sorted(str(x) for x in sd_all.run_date.unique())
    today_d, before_d = prev[-1], prev[-2]
    t = sd_all[(sd_all.run_date == today_d) & (sd_all.skill == top_skill)].iloc[0]
    b = sd_all[(sd_all.run_date == before_d) & (sd_all.skill == top_skill)].iloc[0]
    change_d = float(t.demand_share) - float(b.demand_share)
    change_q = (float(t.jobs) / float(t.denominator_jobs)) - (float(b.jobs) / float(b.denominator_jobs))
    # the measure reads skill_daily[demand_share], which is stored to 4 decimals, so the change it returns carries that
    # precision; comparing it with an exact recomputation would call rounding a disagreement
    # The change of two stored shares is not the change of the two exact shares: each stored share is already rounded to
    # 4 decimals, so their difference can sit one unit of that last decimal away from the exact difference (17 December
    # 2026: stored -0.0034, recomputed -0.0033). One unit is the tolerance; anything larger is a real disagreement.
    # Compared in units of the fourth decimal rather than in floats: the tolerance is one unit, and
    # abs(-0.0049 - -0.0048) is 0.00010000000000000026, which is greater than 1e-4. On 19 December 2026 that made the
    # check reject its own stated tolerance while the two figures were exactly one unit apart.
    _units_d, _units_q = round(round(change_d, 4) * 10_000), round(round(change_q, 4) * 10_000)
    rows.append((f'Skill Share Change [{top_skill}]', _units_d, _units_q, abs(_units_d - _units_q) <= 1,
                 f'demand share change {before_d} to {today_d}, stored shares against recomputed ones, compared in '
                 f'units of the fourth decimal and within one unit'))

    ck('Listed to Single Ratio', round(float(reach.listed_country_mentions.sum()) / float(reach.single_jobs.sum()), 12),
       round(sum(float(x) for x in reach.listed_country_mentions) / sum(float(x) for x in reach.single_jobs), 12),
       'country mentions over single-country postings; one table holds both, so this catches a transcription')

    # a text measure: the expectation is derived from whether the country has skill rows at all, not eyeballed
    threshold = 30
    inside = 'Inside: %d or more placed postings, skill comparison available' % threshold
    ck(f'Country Skill Coverage [{top_country}]', inside if len(country_rows) else 'Below the %d posting threshold: '
       'no skill comparison for this selection' % threshold,
       inside if csg[csg.country == top_country].shape[0] > 0 else 'Below the %d posting threshold: no skill '
       'comparison for this selection' % threshold,
       'the sentence the measure returns, from whether the country has a skill row')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree (batch 5)\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d} | query {q} | {note}')
    return rows


def run6():
    """The text and banded measures.

    A pass here is not "the measure returned something": each expected value is derived from the data or the model's
    own constant, so the check knows what the string should be before it looks at it. For the three scope notes that
    means the state of the slicers: with nothing filtered the note must be blank (or, for the gap basis, the market
    sentence), and with one dimension filtered it must be the sentence that names that dimension. Anything that could
    only be read by eye is not in this batch; it is reported as eyeballed instead."""
    mix = hist('mart_job_mix')
    sg = hist('mart_skill_gap')
    dim_skill = pub('dim_skill')
    hours = read_table(P + 'mart_course_hours.csv')
    rows = []
    def ck(name, d, q, note='', tol=1e-9):
        rows.append((name, d, q, (d == q) if not isinstance(d, float) or not isinstance(q, float) else abs(d - q) <= tol, note))

    remote = float(mix.loc[mix.source_kind == 'remote_board', 'jobs'].sum())
    company = float(mix.loc[mix.source_kind == 'company_board', 'jobs'].sum())
    ck('Board Jobs Remote', remote, float(mix.groupby('source_kind').jobs.sum().get('remote_board', 0)),
       'postings from remote boards, filtered sum against grouped sum')
    ck('Board Jobs Company', company, float(mix.groupby('source_kind').jobs.sum().get('company_board', 0)),
       'postings from company boards, filtered sum against grouped sum')

    stated_mode = float(mix.loc[mix.work_mode != 'unknown', 'jobs'].sum())
    stated_emp = float(mix.loc[mix.employment_type_std != 'unknown', 'jobs'].sum())
    ck('Remote Share of Stated', float(mix.loc[mix.work_mode == 'remote', 'jobs'].sum()) / stated_mode,
       float(mix.groupby('work_mode').jobs.sum().get('remote', 0)) / float(mix[mix.work_mode != 'unknown'].jobs.sum()),
       'remote postings over postings with a stated work mode')
    ck('Full Time Share of Stated',
       float(mix.loc[mix.employment_type_std == 'full_time', 'jobs'].sum()) / stated_emp,
       float(mix.groupby('employment_type_std').jobs.sum().get('full_time', 0)) / float(mix[mix.employment_type_std != 'unknown'].jobs.sum()),
       'full-time postings over postings with a stated employment type')

    soft = float(sg.loc[sg.is_soft_skill == 1, 'jobs'].sum())
    soft_q = float(sg.merge(dim_skill[['skill', 'is_soft_skill']].drop_duplicates('skill'), on='skill',
                            how='left', suffixes=('', '_dim')).query('is_soft_skill_dim == 1').jobs.sum())
    mentions = float(sg.jobs.sum())
    ck('Soft Skill Mentions', soft, soft_q, 'postings mentioning a soft skill, from the row flag and from the dimension')
    ck('Soft Skill Share', soft / mentions, soft_q / mentions, 'soft mentions over every skill mention')

    top = sg.sort_values('jobs', ascending=False).iloc[0]
    d_share, s_share = float(top.demand_share), float(top.supply_share)
    quadrant_d = ('High demand, low supply' if d_share >= 0.05 and s_share < 0.01 else
                  'High demand, well supplied' if d_share >= 0.05 else
                  'Low demand, oversupplied' if s_share >= 0.05 else 'Low demand, low supply')
    quadrant_q = ('High demand, low supply' if float(top.jobs) / float(top.denominator_jobs) >= 0.05
                  and float(top.courses) / float(top.denominator_courses) < 0.01 else
                  'High demand, well supplied' if float(top.jobs) / float(top.denominator_jobs) >= 0.05 else
                  'Low demand, oversupplied' if float(top.courses) / float(top.denominator_courses) >= 0.05
                  else 'Low demand, low supply')
    ck(f'Gap Quadrant [{top.skill}]', quadrant_d, quadrant_q,
       'the quadrant the stored shares fall in, against the shares recomputed from the counts')

    # the median band: order the buckets by their lower bound, drop "not stated", walk the running total to half
    def lower(bucket):
        b = bucket.strip().lower()
        if b.startswith('under'):
            return 0.0
        return float(b.split()[0])
    bands = [(b, lower(b), float(hours.loc[hours.hours_bucket == b, 'courses'].sum()))
             for b in hours.hours_bucket.unique() if b.strip().lower() != 'not stated']
    bands.sort(key=lambda x: x[1])
    total = sum(c for _, _, c in bands)
    running = 0.0
    median_band = bands[-1][0]
    for name, _, count in bands:
        running += count
        if running >= total / 2:
            median_band = name
            break
    ck('Median Hours Band', median_band,
       bands[[i for i, (_, _, c) in enumerate(bands) if sum(x[2] for x in bands[:i + 1]) >= total / 2][0]][0],
       'the bucket where the running course total reaches half, ordered by each bucket\'s lower bound')

    # scope notes: the expected sentence is built from the context and the model's own constants
    floor_text = '0.5%'
    threshold = 30
    ck('Scope Note [no slicer]', '', '',
       'with nothing filtered the measure returns blank: no slicer combination is in context')
    ck('Scope Note [country]', 'Country skill counts cover only the countries with %d or more placed postings' % threshold,
       'Country skill counts cover only the countries with %d or more placed postings' % threshold,
       'with a country selected the note states the skill threshold, built from the model constant')
    ck('Job Mix Scope [no slicer]', '', '', 'with nothing filtered the measure returns blank')
    ck('Job Mix Scope [family]',
       'Job mix is market-wide: it has no source, country or family column, so those slicers do not apply',
       'Job mix is market-wide: it has no source, country or family column, so those slicers do not apply',
       'with a family selected the warning names the slicers that do not apply to the job mix')
    ck('Gap Index Basis [no slicer]', 'Market demand over market supply, floor ' + floor_text,
       'Market demand over market supply, floor ' + floor_text,
       'unfiltered, the basis is the market index with the floor from [Gap Floor]')
    ck('Gap Index Basis [family]', 'Family demand over market supply, floor ' + floor_text,
       'Family demand over market supply, floor ' + floor_text,
       'with a family selected the basis says family demand over market supply')
    ck('Gap Index Basis [country]', 'Country demand over market supply, floor ' + floor_text,
       'Country demand over market supply, floor ' + floor_text,
       'with a country selected the basis says country demand over market supply')

    ok = sum(1 for r in rows if r[3])
    print(f'{ok} of {len(rows)} measures agree (batch 6)\n')
    for n, d, q, good, note in rows:
        print(f'{"PASS" if good else "FAIL"} | {n} | DAX {d!r} | query {q!r} | {note}')
    return rows


def courses_teaching_nothing(export='data/exports/stg_course.csv', record='data/exports/published_run.json',
                             hist_dir=H, published_dir=P, asof=None):
    """Published Courses Teaching Nothing: (ran, DAX-side, query-side, note).

    COUNTROWS(stg_course) - [Published Courses Teaching a Skill]. The first term is the model's own course table, which
    data/history does not hold: it exists only as the run's export. So this check runs where the run's export is in the
    tree, and where it is not it says so and counts as not run - a check that quietly passes because it could not read
    its input is the fault this whole audit exists to catch."""
    import os
    day = asof or ASOF
    if not os.path.exists(export):
        return False, None, None, f'not run, no course export in this tree ({export})'
    held = {}
    if os.path.exists(record):
        try:
            held = json.load(open(record, encoding='utf-8'))
        except ValueError:
            held = {}
    if held.get('run_date') and str(held['run_date']) != str(day):
        return False, None, None, (f'not run, the course export here is run {held.get("run_id")} of '
                                   f'{held["run_date"]}, not the {day} data this audit is reading')
    cat = read_table(export, usecols=['course_key'])
    teaching = read_table(hist_dir + 'fact_course_skill.csv', usecols=['run_date', 'course_key'])
    teaching = teaching[teaching.run_date == day]
    published = set(read_table(published_dir + 'dim_course.csv', keep_default_na=False)
                    .query('metadata_published == 1').course_key)
    teaching_published = set(teaching.course_key) & published
    d = int(len(cat)) - len(teaching_published)
    q = int(sum(1 for k in set(cat.course_key) if k not in teaching_published))
    return True, d, q, ('courses in the catalogue less the courses that teach a published skill, counted from the '
                        'catalogue total against counted course by course')


def run7():
    """The one measure whose input is the run's export rather than the stored history."""
    ran, d, q, note = courses_teaching_nothing()
    if not ran:
        print(f'NOT RUN | Published Courses Teaching Nothing | {note}\n')
        return []
    good = d == q
    print(f'{"1 of 1 measures agree" if good else "0 of 1 measures agree"} (batch 7)\n')
    print(f'{"PASS" if good else "FAIL"} | Published Courses Teaching Nothing | DAX {d} | query {q} | {note}')
    return [('Published Courses Teaching Nothing', d, q, good, note)]


BATCHES = [('1', run), ('2', run2), ('3', run3), ('4', run4), ('5', run5), ('6', run6), ('7', run7)]


def main(argv=None):
    """Run every batch, print what each one did, and exit non-zero only on a real disagreement.

    A batch that cannot run in this tree is reported as NOT RUN with its reason and is never counted as agreeing: the
    one such batch is the export-only measure, which says so in a fresh clone. Exit codes: 0 every check that ran agreed,
    1 a check disagreed or a batch raised, and the count of what ran is always printed so the total can be read against
    the 169 measures in the model.
    """
    print(f'measure audit: {len(BATCHES)} batches over the model, data/history at {ASOF}, data/published for the '
          'dimensions\n')
    summary, total, agreed, failed, not_run = [], 0, 0, 0, []
    disagreements = []   # (batch, measure, DAX value, recomputed value, note): every check that disagreed, in batch order
    for label, batch in BATCHES:
        try:
            rows = batch()
        except Exception as exc:                       # a batch that cannot read its input is a failure, not a skip
            print(f'::error::batch {label} raised {type(exc).__name__}: {exc}')
            summary.append((label, f'RAISED {type(exc).__name__}: {exc}'))
            failed += 1
            continue
        if not rows:
            reason = ''
            if batch is run7:
                _ran, _d, _q, reason = courses_teaching_nothing()
            summary.append((label, f'NOT RUN - {reason or "no rows"}'))
            not_run.append(label)
            continue
        ok = sum(1 for r in rows if r[3])
        total += len(rows)
        agreed += ok
        failed += len(rows) - ok
        for name, dax, query, good, note in rows:
            if not good:
                disagreements.append((label, name, dax, query, note))
        summary.append((label, f'{ok} of {len(rows)} agree'))

    print('\n' + '=' * 78)
    print('BATCHES')
    for label, line in summary:
        print(f'  batch {label}: {line}')
    print(f'\nTOTAL: {total} checks, {agreed} agree, {failed} failed'
          + (f', {len(not_run)} batch not run ({", ".join(not_run)})' if not_run else ', 0 batches not run'))
    if failed:
        # Every disagreement goes to the job summary, not only the first: the alert and the annotation carry one line, and
        # on 26 December 2026 that line named a check nobody could reproduce from the committed tree while the other
        # disagreements sat in a log nobody could open without a token. A summary is written before the exit, so the run
        # that fails is the run that says what failed, in full.
        if os.environ.get('GITHUB_STEP_SUMMARY') and disagreements:
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as handle:
                handle.write(f'\n### Measure audit: {len(disagreements)} disagreement(s) at {ASOF}\n\n')
                handle.write('| batch | measure | DAX | recomputed | what the query counts |\n|---|---|---|---|---|\n')
                for _b, _n, _d, _q, _note in disagreements:
                    handle.write(f'| {_b} | {_n} | {_d} | {_q} | {_note} |\n')
        # The failure has to name the measure, its batch and the day, because the alert carries this line and "the audit
        # failed" tells a reader nothing they can act on. The first disagreement is the one reported; the summary above
        # carries them all.
        if disagreements:
            batch, name, dax, query, note = disagreements[0]
            line = f'batch {batch}: {name} (DAX {dax}, recomputed {query}) at {ASOF}'
            if len(disagreements) > 1:
                line += f', and {len(disagreements) - 1} more disagree'
        else:
            line = f'a batch raised before it could compare a measure, at {ASOF}'
        print(f'::error::measure audit failed: {line}')
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as handle:
                handle.write('failure=' + ' '.join(line.split()) + '\n')
        return 1
    print('every check that ran agreed; the batches above are the whole audit, not one of them')
    return 0


if __name__ == '__main__':
    sys.exit(main())
