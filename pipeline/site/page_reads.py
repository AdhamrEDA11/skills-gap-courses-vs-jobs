"""Reads a dashboard page's figures for one selection, so a page can be checked on a stored day or a range.

Every figure below names where it comes from: a measure in `pipeline/model/measure_values.py` (the same definition the page is
drawn from), or a column of a stored table. Nothing here computes a figure the model does not have a definition for.

    python pipeline/site/page_reads.py                  pages 2, 5, 6, 7 and 8 at the earliest selectable day, the latest
                                                   stored day, and the range between them
    python pipeline/site/page_reads.py --page 6 --day 2026-12-05
    python pipeline/site/page_reads.py --page 6 --range 2026-12-05:2026-12-15

The earliest selectable day is the Date table's own first day: the newest first day among the history tables the model
relates to Date (dashboard/date-table.dax is generated the same way), so a day before the marts start is never offered.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_values as MV
import gate_tally as GT
import model_rels
import pandas as pd


def _first_selectable_day(root=None):
    """The Date table's FirstDate: the newest first day among the history tables the model reads."""
    root = Path(root) if root is not None else MV.ROOT
    hist = root / 'data' / 'history'
    firsts = []
    for t in list(model_rels.HISTORY_TABLES) + ['skill_daily']:
        p = hist / f'{t}.csv'
        if p.exists():
            days = MV.pd.read_csv(p, usecols=['run_date']).run_date
            if len(days):
                firsts.append(min(days))
    return max(firsts) if firsts else None


def _last_stored_day(root=None):
    root = Path(root) if root is not None else MV.ROOT
    days = MV.pd.read_csv(root / 'data' / 'history' / 'pipeline_run.csv', usecols=['run_date']).run_date
    return max(days)


def _v(fn):
    """A figure, or the reason there is none. A page read never invents a number for a selection that cannot answer."""
    try:
        return fn()
    except (MV.NotStored, MV.NotMeaningful) as e:
        return f'not defined ({e})'


def _rows(table, by, col):
    return table.groupby(by, as_index=False)[col].sum()


def _course_day(sel, name):
    """A table the archive rebuild wrote for this day, or None on a range or a day it did not cover."""
    if len(sel.days) != 1:
        return None
    day = str(sel.days[0])
    path = MV.HIST / 'course' / day / f'{name}.csv'
    return MV.read_table(path) if path.exists() else None


def _course_table(sel, name):
    """(table, reason it is not there): a course table has a value for one stored day and for no range."""
    try:
        return sel.table(name), None
    except MV.NotStored as why:
        return None, f'not defined ({why})'


def page1(sel):
    """Page 1, Market: the catalogue and the postings as one market."""
    mp, why = _course_table(sel, 'mart_course_provider')
    by_source = mp.groupby('source', as_index=False).courses.sum() if mp is not None else None
    top = by_source.sort_values('courses', ascending=False) if by_source is not None else None
    try:
        free, share = sel.free_courses(), round(sel.free_share(), 4)
    except MV.NotStored as refused:
        free = share = f'not defined ({refused})'
    biggest = f'{top.iloc[0].source}: {int(top.iloc[0].courses)}' if top is not None and len(top) else (why or 'none')
    biggest_share = (round(float(top.iloc[0].courses) / sel.courses(), 4)
                     if top is not None and len(top) else (why or 'none'))
    return [
        ('courses in the market', sel.courses() if mp is not None else why, '[Courses]'),
        ('courses with no price', free, '[Free Courses]'),
        ('free share of the catalogue', share, '[Free Share]'),
        ('course catalogues collected', sel.catalogs_collected() if mp is not None else why, '[Catalogs Collected]'),
        ('largest catalogue', biggest, '[Top Catalog Share] numerator'),
        ('largest catalogue share', biggest_share, '[Top Catalog Share]'),
        ('course-skill links stored for the day', _v(lambda: int(len(sel.fcs))), 'fact_course_skill[course_key]'),
        ('postings in the market', _v(sel.market_jobs), '[Market Jobs]'),
        ('skills tracked', _v(sel.skills_tracked), '[Skills Tracked]'),
    ]


def page3(sel):
    """Page 3, Skills and pay: which skills the postings ask for, and what the stated pay looks like.

    The page's own measures, read from the tables the model reads: [Top Skill] and [Soft Skill Share] from the skill rows
    the gap marts carry, [Skills Ranked], [Salary Stated Jobs] and [Salary Coverage %] from mart_skill_gap and
    mart_family_summary, [Demand Share] and [Supply Share] per skill, and [Family Demand Share] from
    mart_family_skill_gap. The pay-by-family and pay-by-seniority visuals read [Salary Mid USD], which divides the stated
    minimum and maximum on stg_job - the posting-level table that is never kept by day and never published - so a stored
    day cannot answer them and this read says so rather than returning a number the model does not have there. They are
    the local-run model's measures (dashboard/measures-local.dax), and the page spec marks them so.
    """
    sk = sel.SK
    total = sel.market_jobs()
    top = sk.sort_values('jobs', ascending=False).iloc[0]
    mentions = int(sk.jobs.sum())
    soft = int(sk.loc[sk.is_soft_skill == 1, 'jobs'].sum())
    # mart_family_skill_gap is a HEAVY history table too (14 days), so an older stored day can sit inside the demand
    # tables and outside this one: the cell is then refused by name rather than crashing the whole read.
    try:
        mfs = sel.table('mart_family_skill_gap')
        fam = mfs.groupby(['role_family', 'skill_family'], as_index=False).jobs.sum()
        big = fam.sort_values('jobs', ascending=False).iloc[0]
        big_text = (f'{big.role_family} x {big.skill_family}: {int(big.jobs)} postings, '
                    f'{round(int(big.jobs) / total, 4)} of the market')
    except MV.NotStored as why:
        big_text = f'not defined ({why})'
    # [Supply Share] divides [Skill Course Count] by [Courses], and a catalogue size has no value across several days, so
    # on a range the supply side is empty and says so; the demand side is a count over posting-days and still answers.
    courses_why = getattr(sel, '_courses_why', '')
    supply = ((f'not defined: [Skill Course Count] reads fact_course_skill and {courses_why}'
               if courses_why else
               'not defined: [Supply Share] divides by [Courses], which a range cannot give')
              if pd.isna(top.supply_share) else round(float(top.supply_share), 4))
    no_pay = ('not defined: it reads stg_job, which is never kept by day and never published, so a stored day cannot '
              'answer it (dashboard/measures-local.dax, the local-run model)')
    # The page hides soft skills by default (its second insight), so the ranked visuals and the card are read with that
    # filter as well as without it: [Top Skill] itself does not exclude them, and reading only the measure would report
    # "Collaboration" as the answer to a page whose own text says Python leads.
    tech = sk[sk.is_soft_skill != 1].sort_values('jobs', ascending=False)
    tech_top = tech.iloc[0] if len(tech) else top
    return [
        # what the page shows: the card sits under the page's default filter, so this is the figure a reader sees
        ('most asked skill (the card, with the page\'s soft-skill filter)',
         f'{tech_top.skill}: {int(tech_top.jobs)} postings, {round(int(tech_top.jobs) / total, 4)} of the market',
         '[Top Skill] with dim_skill[is_soft_skill] = 0'),
        ('most asked skill, no filter (the measure on its own)',
         f'{top.skill}: {int(top.jobs)} postings', '[Top Skill], from [Skill Job Count]'),
        ('its demand share', round(float(top.demand_share), 4), '[Demand Share]'),
        ('its supply share', supply, '[Supply Share]'),
        ('soft skill mentions', soft, '[Soft Skill Mentions]'),
        ('soft skill share of all skill mentions', round(soft / mentions, 4) if mentions else 'no skill mentions',
         '[Soft Skill Share]'),
        ('skills ranked (30 or more postings)', sel.skills_ranked(), '[Skills Ranked]'),
        ('postings stating pay', sel.salary_stated_jobs(), '[Salary Stated Jobs]'),
        ('pay coverage', round(sel.salary_coverage(), 4), '[Salary Coverage %]'),
        ('largest family-by-skill-family cell', big_text, '[Family Demand Share], from mart_family_skill_gap'),
        ('senior pay against entry pay', no_pay, '[Senior to Entry]'),
        ('pay by family, midpoint', no_pay, '[Salary Mid USD]'),
    ]


def page4(sel):
    """Page 4, Supply: what the catalogue teaches, and how much of it says how long it takes."""
    mp, why = _course_table(sel, 'mart_course_provider')
    hours = _course_day(sel, 'mart_course_hours')
    levels = _course_day(sel, 'mart_course_level')
    published = _course_day(sel, 'stg_course_published')
    names = ('average stated hours', 'courses stating a length', 'share of the catalogue stating a length',
             'certificate share', 'beginner share', 'median length band', 'providers in the catalogue',
             'largest provider share')
    if mp is None:
        figures = {name: why for name in names}
    else:
        courses = int(mp.courses.sum())
        stated = int(mp.hours_stated.sum())
        figures = {
            'average stated hours': _v(lambda: round(float((mp.hours_avg * mp.hours_stated).sum()) / stated, 2)
                                       if stated else 'no course states a length'),
            'courses stating a length': stated,
            'share of the catalogue stating a length': _v(lambda: round(stated / courses, 4) if courses else 0.0),
            'certificate share': _v(lambda: round(float((mp.courses * mp.certificate_share).sum()) / courses, 4)),
            # DAX compares text case-insensitively, so "Beginner" matches the stored 'beginner'. pandas does not, and a
            # case-sensitive match here reported 0.0 for a catalogue that has beginner courses.
            'beginner share': _v(lambda: round(float(levels[levels.level.str.lower() == 'beginner'].courses.sum())
                                               / courses, 4) if levels is not None
                                  else 'not defined (no rebuilt level mix for this day)'),
            'median length band': _v(lambda: _median_band(hours)),
            'providers in the catalogue': _v(lambda: int(mp.provider.nunique())),
            'largest provider share': _v(lambda: round(int(mp.courses.max()) / courses, 4)),
        }
    figures['per-course rows a reader sees'] = (int(len(published)) if published is not None
                                                else 'not defined (no rebuilt per-course table for this day)')
    return [(figure, figures[figure], source) for figure, source in (
        ('average stated hours', 'SUMX(mart_course_provider, hours_avg * hours_stated) / hours_stated'),
        ('courses stating a length', 'mart_course_provider[hours_stated]'),
        ('share of the catalogue stating a length', '[Hours Known %]'),
        ('certificate share', '[Certificate Share]'),
        ('beginner share', '[Beginner Share]'),
        ('median length band', '[Median Hours Band]'),
        ('providers in the catalogue', 'mart_course_provider[provider]'),
        ('largest provider share', '[Provider Share]'),
        ('per-course rows a reader sees', "COUNTROWS(stg_course), the publish switch's rows"))]


def _median_band(hours):
    """[Median Hours Band]: walk the histogram from the shortest band until half the courses with a stated length count."""
    if hours is None:
        return 'not defined (no rebuilt hours histogram for this day)'
    order = ['under 1', '1 to 2', '2 to 5', '5 to 10', '10 to 20', '20 to 40', '40 or more']
    total = int(hours.courses.sum())
    if not total:
        return 'no course states a length'
    seen = 0
    for band in order:
        seen += int(hours[hours.hours_bucket == band].courses.sum())
        if seen >= total / 2:
            return band
    return order[-1]


def page2(sel):
    """Page 2, Roles: which role families hold the postings, and does one board see the same market as the whole feed."""
    fs = sel.fs.groupby('role_family', as_index=False)[['jobs_all_sources', 'jobs_himalayas_feed']].sum()
    total = sel.total_jobs()
    named = fs[fs.role_family != 'Other / unclassified'].sort_values('jobs_all_sources', ascending=False)
    top, second = named.iloc[0], named.iloc[1]
    named = named.assign(gap=named.jobs_all_sources / total - named.jobs_himalayas_feed / max(int(named.jobs_himalayas_feed.sum()), 1))
    widest = named.sort_values('gap', ascending=False).iloc[0]
    mfs = sel.table('mart_family_skill_gap')
    top_skill = mfs[mfs.role_family == top.role_family].groupby(['skill_id', 'skill'], as_index=False).jobs.sum()
    top_skill = top_skill.sort_values('jobs', ascending=False).iloc[0]
    return [
        ('postings per family: largest family', top.role_family, 'mart_family_summary[role_family]'),
        ('largest family postings', int(top.jobs_all_sources), '[Family Jobs]'),
        ('largest family share of the feed', round(int(top.jobs_all_sources) / total, 4), '[Family Share of Feed]'),
        ('second family postings', int(second.jobs_all_sources), '[Family Jobs]'),
        ('second family share of the feed', round(int(second.jobs_all_sources) / total, 4), '[Family Share of Feed]'),
        ('families with postings', sel.role_families(), '[Role Families]'),
        ('unclassified share of the feed', round(sel.unassigned_share(), 4), '[Unassigned Share]'),
        ('family whose Himalayas share falls furthest below its feed share', widest.role_family,
         '[Family Share of Feed] against [Family Share of Himalayas Feed]'),
        ('that gap, feed share minus Himalayas share', round(float(widest.gap), 4), 'both shares, from mart_family_summary'),
        ('top skill of the largest family', f'{top_skill.skill}: {int(top_skill.jobs)} postings',
         'mart_family_skill_gap[jobs]'),
    ]


def page5(sel):
    """Page 5, Gap: where demand outruns supply."""
    sk = sel.SK.copy()
    unc = sel.uncovered()
    biggest = unc.sort_values('jobs', ascending=False).iloc[0] if len(unc) else None
    # [Supply Share] divides by [Courses], and a catalogue size has no value across several days, so the gap index is
    # empty on a range. Reporting 0 there would be a number the model never produces.
    defined = bool(len(sk)) and not sk.gap_index.isna().all()
    top_gap = sk.sort_values('gap_index', ascending=False).iloc[0] if defined else None
    mfs = sel.table('mart_family_skill_gap')
    thin = int(mfs.groupby(['role_family', 'skill_id'], as_index=False).thin_coverage.max().thin_coverage.sum())
    return [
        ('skills with no course (30 or more postings)', len(unc), '[Uncovered Skills]'),
        ('largest uncovered skill', f'{biggest.skill}: {int(biggest.jobs)} postings' if biggest is not None else 'none',
         'mart_skill_gap[jobs] where courses = 0'),
        ('skills ranked (30 or more postings)', sel.skills_ranked(), '[Skills Ranked]'),
        ('highest gap index', f'{top_gap.skill}: {round(float(top_gap.gap_index), 2)}' if defined
         else 'not defined: [Supply Share] divides by [Courses], which a range cannot give', '[Gap Index]'),
        ('skills with a gap index above 15 (the High signal)', int((sk.gap_index > 15).sum()) if defined
         else 'not defined: see the gap index', '[Gap Signal]'),
        ('skills supplied above demand', len(sel.over_represented()) if defined else 'not defined: see the gap index',
         'supply share against demand share'),
        ('thin coverage rows, by family and skill', thin, 'mart_family_skill_gap[thin_coverage]'),
    ]


def page6(sel):
    """Page 6, Coverage paths per role family: what a learner can actually take, family by family."""
    p = sel.table('fact_family_path')
    steps = p.groupby(['role_family', 'step'], as_index=False).agg(covered=('covered_after', 'max'), required=('required', 'max'))
    last = steps.sort_values('step').groupby('role_family', as_index=False).last()
    reached = last[last.covered >= last.required]
    longest = last.assign(n=last.groupby('role_family').size()).sort_values('step', ascending=False).iloc[0] if len(last) else None
    return [
        ('families with a coverage path', int(p.role_family.nunique()), 'fact_family_path[role_family]'),
        ('courses across the paths', int(p.course_key.nunique()), 'fact_family_path[course_key]'),
        ('path steps stored', len(p), 'fact_family_path'),
        ('families that reach their required skills', f'{len(reached)} of {len(last)}', 'covered_after against required'),
        ('family with the longest path', f'{longest.role_family}: {int(longest.step)} steps' if longest is not None else 'none',
         'fact_family_path[step]'),
    ]


def page7(sel):
    """Page 7, Trends and pipeline health: can the numbers be believed, and how do they move."""
    rd = sel.table('run_daily')
    status = rd.status.value_counts()
    tally = sel.gate_tally()
    below = int(rd.below_floor.sum()) if 'below_floor' in rd else 0
    return [
        ('sources collected', int(rd.source.nunique()), 'run_daily[source]'),
        ('sources by status', ', '.join(f'{k} {v}' for k, v in status.items()), 'run_daily[status]'),
        ('postings collected (clean records)', int(rd.records_clean.sum()), 'run_daily[records_clean]'),
        ('sources below the row floor', below, 'run_daily[below_floor]'),
        ('quality gates passed', GT.card(tally), '[Gates Passed] / [Gates Run] / [Gates Not Checked]'),
        ('what the gate figures mean', GT.note(tally), 'gate_tally.note, one line under the card'),
        ('stored days in this selection', len(sel.days), 'run_daily[run_date]'),
    ]


def page8(sel):
    """Page 8, Countries: where the postings are, and what cannot be placed."""
    return [
        ('countries placed', sel.countries_placed(), '[Countries Placed]'),
        ('postings placeable', sel.placed_jobs(), '[Placed Jobs]'),
        ('postings naming several countries', sel.several_countries_jobs(), '[Several Countries Jobs]'),
        ('postings not placeable', sel.not_placeable_jobs(), '[Not Placeable Jobs]'),
        ('top five countries share of placed postings', round(sel.top5_share(), 4), 'top five [Country Jobs] / [Placed Jobs]'),
        ('United States postings', sel.country_jobs('US'), '[Country Jobs] for US'),
        ('Germany postings', sel.country_jobs('DE'), '[Country Jobs] for DE'),
        ('United Kingdom postings', sel.country_jobs('GB'), '[Country Jobs] for GB'),
    ]


PAGES = {1: page1, 2: page2, 3: page3, 4: page4, 5: page5, 6: page6, 7: page7, 8: page8}


def read(page, sel):
    return PAGES[page](sel)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Read a dashboard page for a stored day or a range.')
    ap.add_argument('--page', type=int, action='append', choices=sorted(PAGES))
    ap.add_argument('--day')
    ap.add_argument('--range', dest='range_')
    a = ap.parse_args(argv)
    pages = a.page or sorted(PAGES)
    if a.day:
        sels = [('day ' + a.day, MV.select(a.day))]
    elif a.range_:
        s, e = a.range_.split(':')
        sels = [(f'range {s}..{e}', MV.select(s, e))]
    else:
        first, last = _first_selectable_day(), _last_stored_day()
        sels = [(f'earliest {first}', MV.select(first)), (f'latest {last}', MV.select(last)),
                (f'range {first}..{last}', MV.select(first, last))]
    for page in pages:
        print(f'\n=== Page {page} ===')
        if len(sels) > 1 or a.range_:
            print('range: additive figures are posting-days, because each stored day counts that day\'s postings and the '
                  'model sums the days under a multi-day Date filter; a figure a range cannot give says so, never 0')
        cols = [read(page, sel) for _, sel in sels]
        print(f'{"figure":62s} | ' + ' | '.join(f'{name:26s}' for name, _ in sels) + ' | source')
        for i, (figure, _, source) in enumerate(cols[0]):
            vals = [f'{str(c[i][1]):26s}' for c in cols]
            print(f'{figure:62s} | ' + ' | '.join(vals) + f' | {source}')


if __name__ == '__main__':
    main()
