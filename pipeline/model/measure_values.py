"""Evaluates the page measures on stored tables, in pandas, one function per measure, for this run or for a stored day.

Power BI Desktop is not available where the pipeline runs, so the DAX in dashboard/measures-model.dax cannot be executed here.
Each measure below is the same definition written in pandas, named like the measure, so a page is drawn from the measure
definitions and not from separate arithmetic. docs/Page1-Numbers.md lists every figure on page 1 with its measure.

Three ways in, one definition per measure:

    MV.total_jobs()                          this run's exports (data/exports), the newest stored run
    MV.select('2026-12-05').total_jobs()      one stored day, read from data/history, dimensions from data/published
    MV.select('2026-12-05', '2026-12-15')     a range: additive measures sum the days and ratios are recomputed from the
                                              sums, which is what the model does when Date holds more than one day

A measure whose source table is kept only as a snapshot cannot answer for an earlier day. stg_course and stg_job are
written once per run and never stored by day, so `select` raises NotStored naming the table and the day instead of
returning the newest run's number under an older date. That is a limit of what is kept, not of the measure.

Run `python pipeline/model/measure_values.py` to print every value and the cross-checks for this run's exports.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from pathlib import Path
import pandas as pd
import gate_tally as GT
# Every table is read through csv_read, which keeps the ISO code NA (Namibia) a country code: pandas turns it into a
# missing value, groupby drops a missing key, and the country measures came out one short on 16 December 2026. That
# fix is one read away from being lost, and was lost once already in this file when a measure was repaired here.
from csv_read import read as read_table

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'data' / 'exports'
HIST = ROOT / 'data' / 'history'
PUB = ROOT / 'data' / 'published'
FLOOR = 0.005                                                                   # [Gap Floor]

EXPORT_TABLES = ['mart_family_summary', 'mart_skill_gap', 'mart_family_skill_gap', 'stg_course', 'fact_course_skill',
                 'mart_source_region', 'mart_country_coverage', 'mart_country_summary', 'mart_country_skill_gap',
                 'dim_skill', 'dim_source', 'pipeline_run', 'gate_results']
# Written once per run, never stored by day: a date before this run cannot read them.
SNAPSHOT_ONLY = ('dim_skill', 'dim_source', 'dim_role_family', 'dim_country', 'dim_country_region', 'dim_source_region',
                 'dim_employment_type', 'dim_work_mode')
# Written once per run and never kept by day. data/published holds a filtered catalogue for the site, not the run's
# stg_course, so a stored day cannot read them either: the day's rows are gone, and the site's copy would answer a
# different question under the same name.
NEVER_STORED = ('stg_course', 'stg_job', 'dim_course', 'dim_catalog')
# The course tables that are date-sensitive: a day's own copy, rebuilt from that day's archived landing store, or no
# answer at all. They must never fall back to the published snapshot, which holds the newest day: answering an older day
# with the newest day's catalogue is the fault this whole path exists to remove.
COURSE_BY_DAY = ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill')


class NotStored(Exception):
    """The source table this measure reads is not kept for this selection, so there is no number to give."""

    def __init__(self, table, selection, why):
        self.table, self.selection, self.why = table, selection, why
        super().__init__(f'{table} has no rows for {selection}: {why}')


class NotMeaningful(Exception):
    """The measure has no value across several days, so summing it would invent one."""


class Eval:
    """One selection (this run's exports, or a stored day or range) with every measure defined once, here."""

    def __init__(self, load, days, label, published_pairs=False):
        self._load, self._t = load, {}
        self.days = list(days)
        self.label = label
        self._published_pairs = published_pairs
        self.exported_pairs = None      # this run's fact_course_skill export, the published subset, when there is one
        self._sk = None

    def table(self, name):
        if name not in self._t:
            self._t[name] = self._load(name)
        return self._t[name]

    # The course-skill fact is read twice, and the two are not the same set. `data/exports` carries only the pairs the
    # publish switch allows a provider's rows into (Microsoft Learn's per-course rows are withheld by its terms);
    # `data/history` keeps every pair, which is what the marts count and what the model's fact_course_skill reads. A check
    # that compared the export with a mart total compared a published-row count with a market-wide one and reported a
    # one-row fault that was not there: on 14 December 2026, course ms_learn:learn-bizapps.dragon-nurse-leaders-welcome
    # for skill 167 Clinical / Patient Care, 7,523 export rows against 7,524 stored and 7,524 in mart_skill_gap.
    # Market-wide figures come from the stored set, which on a stored day is the day's own rows.
    @property
    def fs(self): return self.table('mart_family_summary')
    @property
    def sg(self): return self.table('mart_skill_gap')
    @property
    def sc(self): return self.table('stg_course')
    @property
    def fcs(self): return self.table('fact_course_skill')
    @property
    def sreg(self): return self.table('mart_source_region')
    @property
    def cov(self): return self.table('mart_country_coverage')
    @property
    def csum(self): return self.table('mart_country_summary')
    @property
    def pr(self): return self.table('pipeline_run')
    @property
    def gr(self): return self.table('gate_results')

    @property
    def single(self):
        return len(self.days) == 1

    # ---- model
    def total_jobs(self): return int(self.fs.jobs_all_sources.sum())            # SUM(mart_family_summary[jobs_all_sources])
    def market_jobs(self): return self.total_jobs()                             # same, role family filter removed

    def courses(self):
        """DISTINCTCOUNT(stg_course[course_key]) on this run's exports. A stored day has no stg_course, so it answers with
        the day's own denominator_courses, which the run wrote from the same table; the cross-check below proves the two
        agree on a run. A catalogue size has no value across several days: the model would sum the days' sizes, counting a
        course once per day, so this refuses rather than report that number as the catalogue."""
        if not self.single:
            raise NotMeaningful(f'{self.label}: Courses sums the days\' catalogue sizes, which counts a course once per day')
        try:
            return int(self.sc.course_key.nunique())
        except NotStored:
            return int(self.sg.denominator_courses.iloc[0])

    def free_courses(self):
        """[Free Courses]: each provider's free share applied to its own course count, then added up.

        The model says ROUND(SUMX(mart_course_provider, courses * free_share), 0). This read stg_course instead, whose
        per-course rows are the publish switch's providers only, so it counted MIT's free courses and divided them by the
        whole market: a filtered numerator over a market denominator, which is the shape of a wrong number with a
        right-looking label. Over the exports it came out at the same 96.9% by arithmetic coincidence on this catalogue;
        over a stored day it could not answer at all."""
        mp = self.table('mart_course_provider')
        return int(round(float((mp.courses * mp.free_share).sum())))

    def free_share(self): return float(self.free_courses() / self.courses())            # [Free Share]
    def skills_tracked(self): return int(self.table('dim_skill').skill.nunique())       # DISTINCTCOUNT(dim_skill[skill])
    def role_families(self):
        fs = self.fs
        named = fs.loc[(fs.jobs_all_sources > 0) & (fs.role_family != 'Other / unclassified'), 'role_family']
        return int(named.nunique())
        # named families only: the unclassified bucket is counted by [Unassigned Share], not here

    def last_run_date(self): return str(max(self.days))                         # MAX(pipeline_run[run_date])
    def catalogs_collected(self): return int(self.table('mart_course_provider').source.nunique())   # [Catalogs Collected]
    def unassigned_share(self):
        fs = self.fs
        return float(fs.loc[fs.role_family == 'Other / unclassified', 'jobs_all_sources'].sum() / self.market_jobs())
    def unassigned_jobs(self):
        return int(self.fs.loc[self.fs.role_family == 'Other / unclassified', 'jobs_all_sources'].sum())
    def salary_stated_jobs(self): return int(self.fs.usd_salary_jobs.sum())     # SUM(mart_family_summary[usd_salary_jobs])
    def salary_coverage(self): return self.salary_stated_jobs() / self.total_jobs()   # [Salary Stated Jobs] / [Total Jobs]

    # ---- skills (one skill in context)
    def skill_job_count(self, skill):
        return int(self.sg.loc[self.sg.skill == skill, 'jobs'].iloc[0])         # IF(HASONEVALUE(skill_id), SUM(jobs))
    def skill_course_count(self, skill_id):                                     # DISTINCTCOUNT(fact_course_skill[course_key])
        fcs = self.fcs
        return int(fcs.loc[fcs.skill_id == skill_id, 'course_key'].nunique())   # the stored set, market-wide

    @property
    def SK(self):
        if self._sk is None:
            self._sk = self._skill_rows()
        return self._sk

    def _skill_rows(self):
        sg = self.sg
        d = sg[['skill_id', 'skill', 'is_soft_skill']].drop_duplicates('skill_id').copy()
        d['jobs'] = d.skill_id.map(lambda i: int(sg.loc[sg.skill_id == i, 'jobs'].sum()))
        try:
            d['courses'] = d.skill_id.map(self.skill_course_count)
        except NotStored as why:
            # The course table is a HEAVY history table and keeps 14 days, so an older stored day can be inside the
            # demand tables and outside this one. The count is not zero - it is unknown - so it is left empty and the
            # page refuses the supply figures by name instead of calling every skill uncovered.
            d['courses'] = float('nan')
            self._courses_why = str(why)
        d['demand_share'] = d.jobs / self.market_jobs()
        try:
            d['supply_share'] = d.courses / self.courses()
            d['gap_index'] = d.demand_share / d.supply_share.clip(lower=FLOOR)  # DIVIDE([Demand Share], MAX([Supply Share], [Gap Floor]))
        except NotMeaningful:
            # [Supply Share] divides by [Courses], and a catalogue size has no value across several days, so the two
            # columns are left empty rather than filled with a number the model would not produce. The counts above
            # (jobs, courses per skill) are still real for the range.
            d['supply_share'] = float('nan')
            d['gap_index'] = float('nan')
        return d

    def skills_ranked(self): return int((self.SK.jobs >= 30).sum())
    def uncovered(self): return self.SK[(self.SK.jobs >= 30) & (self.SK.courses == 0)]
    def over_represented(self): return self.SK[(self.SK.jobs >= 30) & (self.SK.supply_share > self.SK.demand_share)]

    @staticmethod
    def gap_signal(r):
        if pd.isna(r.gap_index):
            raise NotMeaningful('[Gap Signal] reads [Gap Index], which a range cannot give (see [Supply Share])')
        return 'No mentions' if r.courses == 0 else 'High' if r.gap_index > 15 else 'Medium' if r.gap_index > 8 else 'Low'

    # ---- sources and countries
    def source_jobs(self):
        return self.sreg.groupby('source').jobs.sum().sort_values(ascending=False)   # [Source Region Jobs] by source
    def placed_jobs(self): return int(self.cov.loc[self.cov.country_method != 'unresolved', 'jobs'].sum())
    def unplaced_jobs(self): return int(self.cov.loc[self.cov.country_method == 'unresolved', 'jobs'].sum())
    def several_countries_jobs(self):
        return int(self.cov.loc[self.cov.unresolved_reason == 'multiple_countries', 'jobs'].sum())
    def not_placeable_jobs(self): return self.unplaced_jobs() - self.several_countries_jobs()
    def unrecognised_jobs(self): return int(self.cov.loc[self.cov.unresolved_reason == 'unrecognised', 'jobs'].sum())
    def countries_placed(self): return int(self.csum.country_iso2.nunique())
    def country_jobs(self, iso2): return int(self.csum.loc[self.csum.country_iso2 == iso2, 'jobs'].sum())
    def country_share(self, iso2): return self.country_jobs(iso2) / self.placed_jobs()   # [Country Jobs] for <iso> / [Placed Jobs]
    def top5_share(self):
        csum = self.csum.groupby('country_iso2', as_index=False).jobs.sum()
        return float(csum.nlargest(5, 'jobs').jobs.sum() / self.placed_jobs())

    def countries_only_multi(self):         # countries that appear only in postings naming several
        # The row count is the definition: mart_country_reach carries a row per country and source, and two of those rows
        # can be the same country (Namibia and Zimbabwe are the two the site counts). Grouping by country first counted
        # one, and test_na_country caught it.
        r = self.table('mart_country_reach')
        return int(((r.single_jobs == 0) & (r.listed_country_mentions > 0)).sum())

    def unknown_share(self, col):           # the "Not stated" member over every posting
        m = self.table('mart_job_mix')
        return float(m.loc[m[col] == 'unknown', 'jobs'].sum() / m.jobs.sum())

    def work_mode_stated(self): return 1 - self.unknown_share('work_mode')
    def employment_stated(self): return 1 - self.unknown_share('employment_type_std')

    def gate_tally(self):
        """The whole count, by the site's rule: passed, blocking failures, advisory flags, not checked."""
        return GT.tally(self.gr.to_dict('records'))

    def gates(self):
        """Passed and run, by the site's rule: a gate that was not checked is not a pass (pipeline/warehouse/gate_tally.py)."""
        t = self.gate_tally()
        return t['passed'], t['total']

    def sources_in_error(self): return list(self.pr.loc[self.pr.status.str.contains('error'), 'source'].unique())
    def sources_partial(self): return list(self.pr.loc[self.pr.status.str.contains('partial'), 'source'].unique())

    # ---- cross-checks
    def checks(self):
        """Cross-checks that must hold: each total reached by two routes agrees."""
        out = []
        ok = lambda name, a, b: out.append((name, a, b, a == b))
        # These hold for one day and for a range: every table is filtered by the same days, so the totals agree.
        ok('Total Jobs = Coverage Jobs (mart_country_coverage)', self.total_jobs(), int(self.cov.jobs.sum()))
        ok('Total Jobs = Source Region Jobs (mart_source_region)', self.total_jobs(), int(self.sreg.jobs.sum()))
        ok('Placed Jobs = mart_country_summary jobs', self.placed_jobs(), int(self.csum.jobs.sum()))
        if not self.single:
            # The rest compare a measure with a column the run wrote once, for one day (denominator_jobs, family_jobs on
            # one row per family, courses per skill). Across several days the column is per day and the sum is not, so
            # they are identities of a single day and are only checked there.
            return out
        ok('Total Jobs = denominator_jobs in mart_skill_gap', self.total_jobs(), int(self.sg.denominator_jobs.iloc[0]))
        mfs = self.table('mart_family_skill_gap')
        ok('Total Jobs = sum of family_jobs, one value per family (mart_family_skill_gap)', self.total_jobs(),
           int(mfs.drop_duplicates('role_family').family_jobs.sum()))
        ok('skill job counts equal mart_skill_gap[jobs] (measure mirror vs column)', int(self.SK.jobs.sum()),
           int(self.sg.groupby('skill_id').jobs.sum().sum()))
        ok('skill course counts equal mart_skill_gap[courses]', int(self.SK.courses.sum()),
           int(self.sg.drop_duplicates('skill_id').courses.sum()))
        if self.single:
            ok('Courses = denominator_courses in mart_skill_gap', self.courses(), int(self.sg.denominator_courses.iloc[0]))
            if self._published_pairs:
                ok('Courses = distinct course_key in stg_course', self.courses(), int(self.sc.course_key.nunique()))
        sg1 = self.sg.drop_duplicates('skill_id')
        if self.single and len(sg1) == len(self.SK) and 'gap_index' in sg1:
            ok('Gap Index equals mart_skill_gap[gap_index] to 2 decimals on every skill',
               int(((self.SK.set_index('skill_id').gap_index.round(2) - sg1.set_index('skill_id').gap_index).abs() < 0.011).sum()),
               len(sg1))
        fsx = mfs.merge(self.fs[['role_family', 'jobs_all_sources']], on='role_family')
        ok('family_jobs = jobs_all_sources for every family row', int((fsx.family_jobs == fsx.jobs_all_sources).sum()), len(fsx))
        if self._published_pairs and self.exported_pairs is not None:
            # The published set is a subset of the stored one, and the only pairs it drops are courses whose metadata the
            # provider terms keep out. Checked as a pair, so the withheld row stays visible instead of being read as a
            # fault in the model.
            _pub = set(map(tuple, self.exported_pairs[['skill_id', 'course_key']].values))
            _sto = set(map(tuple, self.fcs[['skill_id', 'course_key']].values))
            ok('every published course-skill pair is in the stored set', True, _pub <= _sto)
            _dc = read_table(ROOT / 'data' / 'published' / 'dim_course.csv')
            _unpub = set(_dc.loc[_dc.metadata_published == 0, 'course_key'])
            ok('the pairs the export withholds are courses whose metadata is not published',
               True, all(c in _unpub for _, c in (_sto - _pub)))
        return out


# ---- the default selection: this run's exports
def _export_loader(name):
    p = EX / f'{name}.csv'
    if not p.exists():
        raise NotStored(name, "this run's exports", f'{p} is missing')
    return read_table(p)


def published_is_this_run(published=None, hist=None, run_day=None):
    """Whether data/published was built from this run's own history, not from an earlier run of the same date.

    A day can be run more than once - a dispatch after a failed scheduled run, a repair, a second collection - and every
    run recollects the day, so one run_date can name two different collections. The manifest's run_date cannot tell them
    apart: on 17 December 2026 a second run of the 17th read the earlier run's mart_course_provider and [Free Courses]
    came out 7,797 where this run's own exports gave 7,798, which the documents would have printed under this run's date.
    The hash the manifest records for pipeline_run can tell them apart, because that table is written once per run and
    the published set points at the copy it was built from.

    Returns (True|False|None, why). None means there is nothing to compare - no manifest, or a manifest from before the
    hashes were recorded - and the caller falls back to the day the manifest names.
    """
    published = Path(published if published is not None else PUB)
    hist = Path(hist if hist is not None else HIST)
    try:
        import json
        manifest = json.loads((published / 'manifest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None, 'there is no published manifest to compare with'
    day = str(manifest.get('run_date') or '')
    if run_day is not None and day != str(run_day):
        return False, f'the published set is {day or "undated"}'
    theirs = ((manifest.get('history') or {}).get('pipeline_run') or {}).get('sha256')
    mine = hist / 'pipeline_run.csv'
    if not theirs or not mine.exists():
        return None, f'the published set names {day or "no day"} and records no pipeline_run hash to compare'
    import hashlib
    if hashlib.sha256(mine.read_bytes()).hexdigest() == theirs:
        return True, f'the published set names {day} and was built from this run'
    return False, (f'the published set names {day}, the same day as these exports, but was built from an earlier run '
                   'of it')


def from_exports():
    """The newest stored run, read from the exports this run wrote. The course-skill fact comes from the stored set, not
    from the export: the export carries only the pairs the publish switch allows, and the marts count every pair."""
    t = {n: read_table(EX / f'{n}.csv') for n in EXPORT_TABLES}
    days = sorted(t['pipeline_run'].run_date.unique())
    exported_pairs = t['fact_course_skill']
    stored = read_table(HIST / 'fact_course_skill.csv')
    t['fact_course_skill'] = stored[stored.run_date == stored.run_date.max()]
    _derived = {}

    def _course_marts():
        """The four course marts, derived from this run's exports once and kept for the measures that read them."""
        if 'marts' not in _derived:
            try:
                import publish
                _derived['marts'] = {k: pd.DataFrame(v) for k, v in publish.course_aggregates(EX, days[-1]).items()}
            except Exception as error:      # a missing export or a broken derivation must say so, not guess
                print(f'measure_values: the course marts could not be derived from {EX}: {type(error).__name__}: {error}')
                _derived['marts'] = None
        return _derived['marts']

    def _load(name):
        if name in t:
            return t[name]
        p = EX / f'{name}.csv'
        if p.exists():
            return read_table(p)
        # The four course marts are not exports: publish.py derives them from these exports and writes them to
        # data/published, so on the newest day that copy is this run's, and the measures above read them from there.
        # Only when the two name the same day: a published copy from an older run divided into this run's counts would
        # mix two days in one ratio, which is the fault this whole path exists to remove.
        p = ROOT / 'data' / 'published' / f'{name}.csv'
        if name in COURSE_BY_DAY:
            same_run, why = published_is_this_run(ROOT / 'data' / 'published', HIST, days[-1])
            if p.exists() and same_run is not False:
                return read_table(p)
            # Not this run's copy, so derive it from this run's own exports with the code that ships (publish.py's
            # course_aggregates, the same function that writes data/published). A published copy from another run
            # divided into this run's counts would mix two collections in one ratio, which is the fault this path
            # exists to remove - and a copy from an earlier run of the same day is the same fault, one day apart.
            derived = _course_marts()
            if derived is not None and name in derived:
                return derived[name]
            raise NotStored(name, f"exports ({days[-1]})",
                            f'{why}, so these exports are {days[-1]}, and the marts could not be derived from them')
        raise NotStored(name, f"exports ({days[-1]})", f'{p} is missing')

    ev = Eval(_load, [days[-1]], f"exports ({days[-1]})", published_pairs=True)
    ev.exported_pairs = exported_pairs
    return ev


def select(start, end=None, root=None):
    """A stored day, or a range of stored days: the dated tables from data/history, the dimensions from data/published.

    A day whose tables hold no rows raises NotStored naming the table and the day, because a date with no run returns
    blank rather than a guess (docs/Dashboard-Page-Spec.md)."""
    root = Path(root) if root is not None else ROOT
    hist, pub = root / 'data' / 'history', root / 'data' / 'published'
    start = str(start)
    end = str(end or start)
    label = start if start == end else f'{start}..{end}'

    def rebuilt(name, day):
        """The course table this day was rebuilt into, from its archived landing store, or None.

        The course tables were snapshot-only, so no stored day could answer a measure that reads one. pipeline/
        rebuild_archive.py now rebuilds them per archived day from the run's own raw.db, and the rebuild lands under
        data/history/course/<day>/: the marts as they are named, and the per-course table as stg_course_published, which
        is the publish switch's rows and never the full run table. A day with no rebuild directory has no answer and says
        so, exactly as before."""
        if not day:
            return None
        name_on_disk = 'stg_course_published' if name == 'stg_course' else name
        p = hist / 'course' / str(day) / f'{name_on_disk}.csv'
        return read_table(p) if p.exists() else None

    def load(name):
        if name in NEVER_STORED:
            # Not the rebuilt copy: the per-course table the rebuild keeps is the publish switch's rows (3,270), while
            # the measures that read stg_course are market counts over the run's whole table (8,041). Substituting one
            # for the other would answer a smaller question under the same name, so this stays refused and the count
            # page 4 needs is read from the rebuilt day directly, by page_reads.
            raise NotStored(name, label, 'it is written once per run and never kept by day, so the day cannot be read')
        if name in COURSE_BY_DAY:
            if start != end:
                raise NotStored(name, label, 'the course tables are kept per stored day, and a catalogue size has no '
                                            'value across several days: the model would show the newest day\'s copy '
                                            'under the range')
            got = rebuilt(name, start)
            if got is not None:
                return got
            raise NotStored(name, label, f'the course tables are rebuilt per archived day and {start} has no rebuild, '
                                        'so the day cannot be read (see pipeline/warehouse/rebuild_archive.py)')
        if name in SNAPSHOT_ONLY:
            got = rebuilt(name, start) if start == end else None
            if got is not None:
                return got
            p = pub / f'{name}.csv'
            if not p.exists():
                raise NotStored(name, label, f'{p} is missing')
            return read_table(p)
        p = hist / f'{name}.csv'
        if not p.exists():
            raise NotStored(name, label, f'{p} is missing')
        df = read_table(p)
        df = df[(df.run_date >= start) & (df.run_date <= end)]
        if df.empty:
            raise NotStored(name, label, 'no rows stored for that day')
        return df

    days = sorted(load('pipeline_run').run_date.unique())
    return Eval(load, days, label)


_DEFAULT = []


def default():
    if not _DEFAULT:
        _DEFAULT.append(from_exports())
    return _DEFAULT[0]


def __getattr__(name):
    """SK, sc, sg, fs, sreg, cov, csum, pr and gr belong to the default selection, built on first use so that importing
    this module does not require this run's exports (a stored-day read does not need them)."""
    if name in ('SK', 'sc', 'sg', 'fs', 'sreg', 'cov', 'csum', 'pr', 'gr'):
        return getattr(default(), name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


# ---- the module-level names the builders call: the default selection, one definition each in Eval above
def total_jobs(): return default().total_jobs()
def market_jobs(): return default().market_jobs()
def archive_window(first_stored=None, root=None):
    """The one line the pack states about days the archive cannot cover, computed from the days it does.

    Exposed here because this is the module the page-number generators already import, so the documents have one call and
    one source for it: `measure_values.archive_window()`. It moves on its own when an earlier day is rebuilt, which is the
    only way a limit line can stay true.
    """
    import archive_window as AW
    return AW.sentence(first_stored, root if root is not None else ROOT)


def courses(): return default().courses()
def free_share(): return default().free_share()
def skills_tracked(): return default().skills_tracked()
def role_families(): return default().role_families()
def last_run_date(): return default().last_run_date()
def catalogs_collected(): return default().catalogs_collected()
def unassigned_share(): return default().unassigned_share()
def unassigned_jobs(): return default().unassigned_jobs()
def salary_stated_jobs(): return default().salary_stated_jobs()
def salary_coverage(): return default().salary_coverage()
def skill_job_count(skill): return default().skill_job_count(skill)
def skill_course_count(skill_id): return default().skill_course_count(skill_id)
def skills_ranked(): return default().skills_ranked()
def uncovered(): return default().uncovered()
def over_represented(): return default().over_represented()
def gap_signal(r): return Eval.gap_signal(r)
def source_jobs(): return default().source_jobs()
def placed_jobs(): return default().placed_jobs()
def unplaced_jobs(): return default().unplaced_jobs()
def several_countries_jobs(): return default().several_countries_jobs()
def not_placeable_jobs(): return default().not_placeable_jobs()
def unrecognised_jobs(): return default().unrecognised_jobs()
def countries_placed(): return default().countries_placed()
def country_jobs(iso2): return default().country_jobs(iso2)
def country_share(iso2): return default().country_share(iso2)
def top5_share(): return default().top5_share()
def countries_only_multi(): return default().countries_only_multi()
def unknown_share(col): return default().unknown_share(col)
def work_mode_stated(): return default().work_mode_stated()
def employment_stated(): return default().employment_stated()
def gates(): return default().gates()
def gate_tally(): return default().gate_tally()
def sources_in_error(): return default().sources_in_error()
def sources_partial(): return default().sources_partial()
def checks(): return default().checks()


if __name__ == '__main__':
    print('Total Jobs', total_jobs(), '| Courses', courses(), '| Skills', skills_tracked(), '| Families', role_families(),
          '| Unassigned', f'{unassigned_share():.4f}', '| Placed', placed_jobs(), '| Gates', gates())
    for n, a, b, k in checks(): print('PASS' if k else 'FAIL', n, a, b)
