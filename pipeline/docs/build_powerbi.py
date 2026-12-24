"""Draws the eight Power BI page designs and builds the guides, the measure library and the DAX files.

  python pipeline/docs/build_powerbi.py            rebuild the page images and the PDFs
  python pipeline/docs/build_powerbi.py --force    rebuild the PDFs even when nothing changed

Designs: docs/assets/powerbi/p1.svg ... p8.svg, one 1600 x 900 page each, drawn by powerbi_kit.py from the files the
Power BI model reads (data/published/ and the data/history/ block of the same run date), so every figure on a page is a
figure the model can produce. Documents: docs/Power-BI-Dashboard.md (the build guide), docs/DAX-Measures.md (the
measure library), dashboard/Measures-query.dax (every measure as one query, saved as a table named Measures).

Not in build_docs' DOCS list: the two guides stay out of the bundle and out of the master; docs/README points at them.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, hashlib, re, json, tempfile
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML
import powerbi_kit as K
import gate_tally as GT
from csv_read import read as read_table   # keeps the country code NA (Namibia): see pipeline/warehouse/csv_read.py
from measures_lib import MEASURES, CORE, LOCAL, LOCAL_MEASURES, PINNED, UNPINNED, HISTORY_TABLES
from model_rels import CALC_RELS
DATE_REL_COUNT = len(CALC_RELS)   # one Date relationship per history table, plus skill_daily

ROOT = B.ROOT
DOCS_DIR = B.DOCS_DIR
# The table and relationship counts come from the contract and model_rels.py, so a table added to the model cannot
# leave a stale number in these documents.
import json as _json
_MODEL = _json.loads((ROOT / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))
# The model's own counts, not the export contract's: expected_tables/expected_relationships describe data/exports (29
# and 28), while the model also loads the four published course aggregates (33 tables, 33 relationships) and the Date
# table's 18.
N_TABLES, N_RELS = _MODEL['model_tables'], _MODEL['model_relationships']
# The built model adds three tables that carry no rows of their own: Date, Measures and published_manifest. This
# sentence used to add DATE_REL_COUNT to the table count as well, so it printed 50 tables for a model of 35 (the
# relationships half was right, 33 + 16 = 49). build_bim.check_tmdl counts the same three, which is why the TMDL check
# never caught it: only the prose was wrong.
PDF_DIR = B.PDF_DIR
PAGES = DOCS_DIR / 'assets' / 'powerbi'
EX = ROOT / 'data' / 'exports'


# ---------------------------------------------------------------- data
# ONE VINTAGE, AND IT IS THE MODEL'S OWN. Every figure on these pages is computed from the files the Power BI model
# reads: data/published/ (the dimensions, dim_course, stg_course and the four course aggregates) and the block of
# data/history/ rows for the same run date. The manifest names the day, and the pages print it. Nothing is read from
# data/exports any more, so a number on a page cannot be a number the model cannot produce, and the pages build the
# same way on a clean clone as they do after a run.
HIS = ROOT / 'data' / 'history'
COMMITTED_PUB = ROOT / 'data' / 'published'


def _published_source():
    """The published set these pages are drawn from: this run's own when it exists, else the committed folder.

    The publish step writes data/published AFTER the documents are built, so during a run that folder still holds the
    previous day's tables. The pages were drawn from it and came out a day behind the prose in the same PDF: on 14
    December 2026 the guide's page 1 image said 23,026 postings and its page 3 text said 23,039. publish.build is the
    same code the publish step runs, so building the run's exports with it into a scratch folder gives the pages the
    tables the model will read. Anything missing, or any problem publish would refuse, falls back to the committed
    folder, which is all a clean clone has."""
    man = json.loads((COMMITTED_PUB / 'manifest.json').read_text(encoding='utf-8'))
    try:
        run = str(json.loads((HIS / 'run_manifest.json').read_text(encoding='utf-8'))['run_date'])
    except (OSError, ValueError, KeyError, TypeError):
        return COMMITTED_PUB, man
    if run <= str(man.get('run_date')) or not (EX / 'stg_course.csv').exists():
        return COMMITTED_PUB, man
    out = Path(tempfile.mkdtemp(prefix='published-run-'))
    try:
        import publish
        tables, problems = publish.build(exports=EX, out=out, run=run)
        if problems:
            raise RuntimeError('; '.join(str(p) for p in problems[:3]))
        built = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    except Exception as exc:            # any failure means the committed set, never a page drawn from a half-built one
        print(f'::warning::the page images fall back to the committed published set: {exc}')
        return COMMITTED_PUB, man
    print(f"pages drawn from this run's own published set for {run}: {len(tables)} tables, built from data/exports")
    return out, built


PUB, MAN = _published_source()
RUN = str(MAN['run_date'])
# What the page images are, in one string, printed on every image: the published set they were computed from. The
# publish step writes data/published AFTER the documents are built, so during a run these pages are the last published
# day while the prose around them is the run's. The stamp is the honest answer to that, and it makes a mismatch visible
# instead of leaving a reader to discover it by comparing a number here with a number in the text.
# No build time in it: the same day must draw the same image, or check_guide_rebuild reads a rebuild as a stale PDF.
VINTAGE = f'figures from the {RUN} published set'
PUBLISHED_ONLY = {'dim_catalog', 'dim_country', 'dim_country_region', 'dim_employment_type', 'dim_role_family',
                  'dim_skill', 'dim_source', 'dim_source_region', 'dim_work_mode', 'dim_course', 'stg_course',
                  'mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill'}


def his_all(name):
    """Every stored block of a history table, oldest first."""
    d = read_table(HIS / f'{name}.csv', low_memory=False)
    d['run_date'] = d['run_date'].astype(str)
    return d.sort_values('run_date', kind='stable').reset_index(drop=True)


def RD(name, keep_default_na=True):
    """One table at the manifest's run date: the published file, or the history block for that date."""
    if name in PUBLISHED_ONLY:
        return read_table(PUB / f'{name}.csv', low_memory=False, keep_default_na=keep_default_na)
    d = his_all(name)
    if RUN in set(d.run_date):
        return d[d.run_date == RUN].reset_index(drop=True)
    earlier = [x for x in sorted(d.run_date.unique()) if x <= RUN]
    pick = earlier[-1] if earlier else d.run_date.max()
    return d[d.run_date == pick].reset_index(drop=True)


def rows_of(name):
    return len(RD(name))


ms = RD('mart_skill_gap')
fs = RD('mart_family_summary')
fg = RD('mart_family_skill_gap')
sf = RD('mart_source_family')
sr = RD('mart_source_region')
cs = RD('mart_country_summary', keep_default_na=False)
cr = RD('mart_country_reach')
ccov = RD('mart_country_coverage')
csg = RD('mart_country_skill_gap')
jm = RD('mart_job_mix')
rd = RD('run_daily')
pr = RD('pipeline_run')
gr = RD('gate_results')
path = RD('fact_family_path')
fcs = RD('fact_course_skill')
ds = RD('dim_skill')
dsrc = RD('dim_source')
dc = RD('dim_course')
stg = RD('stg_course')
cp = RD('mart_course_provider')
cl = RD('mart_course_level')
ch = RD('mart_course_hours')
cps = RD('mart_course_provider_skill')
sda = his_all('skill_daily')
hist = sda
RUNS_FULL = int(hist.loc[hist.run_quality == 'full', 'run_date'].nunique())   # the same rule as the Runs Recorded measure
import headline


def kfmt(v):
    return f'{int(round(v)):,}'


def pct(x, d=1):
    return f'{100 * x:.{d}f}%'


FAM_SHORT = {'Sales & Business Development': 'Sales & business dev.', 'Software Development': 'Software Development',
             'Hardware, Research & Engineering': 'Hardware & research', 'Other / unclassified': 'Other / unclassified',
             'Data & AI': 'Data & AI', 'Marketing & Content': 'Marketing & content',
             'Product & Project Management': 'Product & project mgmt', 'Finance & Accounting': 'Finance & accounting',
             'Operations & Logistics': 'Operations & logistics', 'Customer Support & Success': 'Customer support',
             'People & HR': 'People & HR', 'Legal & Compliance': 'Legal & compliance',
             'Design & Creative': 'Design & creative', 'Healthcare': 'Healthcare', 'Education': 'Education'}
SKILL_FAMILY = {'cloud': 'Cloud', 'analysis': 'Analysis', 'support': 'Support', 'devops': 'DevOps', 'soft': 'Soft skills',
                'finance': 'Finance', 'ml': 'Machine learning', 'language': 'Language', 'database': 'Database',
                'ops': 'Operations', 'education': 'Education', 'health': 'Health', 'cs': 'CS core',
                'engineering': 'Engineering', 'tool': 'Tooling', 'cloud_data': 'Cloud data', 'security': 'Security',
                'design': 'Design', 'hr': 'HR', 'bi_tool': 'BI tooling', 'marketing': 'Marketing', 'sales': 'Sales',
                'web': 'Web', 'writing': 'Writing', 'other': 'Other', 'legal': 'Legal', 'big_data': 'Big data',
                'governance': 'Governance', 'product': 'Product', 'business': 'Business', 'mobile': 'Mobile'}


def short(name):
    return FAM_SHORT.get(name, name)


SHORT_FAM = {'Cloud': 'Cloud', 'Analysis': 'Analysis', 'Support': 'Support', 'DevOps': 'DevOps', 'Soft skills': 'Soft',
             'Finance': 'Finance', 'Machine learning': 'ML', 'Language': 'Lang.', 'Database': 'Database',
             'Operations': 'Ops', 'Education': 'Edu.', 'Health': 'Health', 'CS core': 'CS', 'Engineering': 'Eng.',
             'Tooling': 'Tools', 'Cloud data': 'Cloud data', 'Security': 'Security', 'Design': 'Design', 'HR': 'HR',
             'BI tooling': 'BI', 'Marketing': 'Mktg', 'Sales': 'Sales', 'Web': 'Web', 'Writing': 'Writing'}


def sfam(key):
    return SKILL_FAMILY.get(key, str(key))


def sfam_short(key):
    return SHORT_FAM.get(sfam(key), sfam(key))


# ---- the numbers every page draws from, computed once ----------------------
JOBS = int(fs.jobs_all_sources.sum())
FEED = int(fs.jobs_unfiltered_feed.sum())
HIM = int(fs.jobs_himalayas_feed.sum())
SALARY = int(fs.usd_salary_jobs.sum())
COURSES = int(cp.courses.sum())
FREE = int(round((cp.courses * cp.free_share).sum()))
SKILLS = int(ds.skill.nunique())
SOFT_SK = int(ds.is_soft_skill.sum())
FAMILIES = int(fs.role_family.nunique())
FAM_RANKED = int((fs.jobs_unfiltered_feed >= 30).sum())
RANKED = int((ms.jobs >= 30).sum())
UNCOVERED = ms[(ms.jobs >= 30) & (ms.courses == 0)].sort_values('jobs', ascending=False)
PLACED = int(cs.jobs.sum())
COUNTRIES = int(cs.country.nunique())
CERT = int((stg.certificate.astype(str) == 'Certificate of Completion').sum())
HOURS_STATED = int(cp.hours_stated.sum())
LINKS = int(len(fcs))
PROVIDERS = int(cp.provider.nunique())
SOFT_MENTIONS = float(ms.loc[ms.is_soft_skill == 1, 'jobs'].sum())
ALL_MENTIONS = float(ms.jobs.sum())
# Counted by the site's own rule (pipeline/warehouse/gate_tally.py), not by the stored flag alone: a gate recorded as NOT CHECKED
# or EXEMPT did not pass, and it is not a failure either. The card shows the three parts, because "276 of 334" alone reads
# as 58 failures to anyone who does not know the difference.
_G = GT.tally(gr.to_dict('records'))
GATES_PASS, GATES_RUN = _G['passed'], _G['total']
GATES_ADV, GATES_NC, GATES_BLOCK = _G['failed_advisory'], _G['not_checked'], _G['failed_blocking']
GATES_BAD = gr[~gr.passed.astype(str).isin(['1', 'True', 'true'])]
RAW = int(rd.records_raw.sum())
CLEAN = int(rd.records_clean.sum())
SOURCES_OK = int((rd.status.astype(str).str.startswith('ok')).sum())
THIN_PAIRS = int(fg.thin_coverage.astype(str).isin(['1', 'True', 'true']).sum())

NAME = dict(zip(dsrc.source, dsrc.source_name))


def src_name(key):
    return NAME.get(key, str(key))


def _postings_by_source():
    d = sf.groupby('source').jobs.sum().sort_values(ascending=False)
    tot = int(d.sum())
    return [(src_name(s), int(n), 100 * n / tot) for s, n in d.items()], tot


BY_SOURCE, BY_SOURCE_TOTAL = _postings_by_source()
POSTINGS_BY_SOURCE = [(n, v) for n, v, _ in BY_SOURCE]
PROVIDER_ROWS = [(p, int(n)) for p, n in cp.groupby('provider').courses.sum().sort_values(ascending=False).items()]
MIT_OCW = int(cp.loc[cp.provider == 'MIT OpenCourseWare', 'courses'].sum())
MIT_ITEMS = int(cp.loc[cp.provider.astype(str).str.startswith('MIT'), 'courses'].sum())   # the only rows with per-course metadata

REGION_LABEL = {'Europe': 'Europe', 'North America': 'N America', 'Other / mixed': 'Other',
                'Worldwide': 'Worldwide', 'Europe + North America': 'Eur + NA'}
JOB_SOURCES = set(dsrc.loc[dsrc.kind == 'job', 'source'])
REGIONS = [REGION_LABEL.get(r, r) for r in dict.fromkeys(sr.region_group.astype(str))]
_sr = sr[sr.source.isin(JOB_SOURCES)]
_srm = _sr.pivot_table(index='source', columns='region_group', values='jobs', aggfunc='sum').fillna(0)
_srm = _srm.loc[_srm.sum(axis=1).sort_values(ascending=False).index]
REGION_MIX = [(src_name(s), [round(100 * _srm.loc[s, r] / _srm.loc[s].sum(), 1) for r in _srm.columns])
              for s in _srm.index]
REGION_COLS = [REGION_LABEL.get(r, r) for r in _srm.columns]

SRC_SHORT = {'greenhouse': 'Greenhouse', 'himalayas': 'Himalayas', 'arbeitnow': 'Arbeitnow', 'ashby': 'Ashby',
             'jobicy': 'Jobicy', 'lever': 'Lever', 'remoteok': 'Remote OK', 'remotive': 'Remotive',
             'ms_learn': 'MS Learn', 'mit_ocw': 'MIT OCW', 'mitx_online': 'MITx Online', 'freecodecamp': 'freeCodeCamp'}


def src_short(key):
    return SRC_SHORT.get(key, src_name(key))

COUNTRY_TOP = [(r.country, int(r.jobs), 100 * r.share_of_placed_jobs)
               for r in cs.sort_values('jobs', ascending=False).itertuples()]
COUNTRY_SHARE = {}
for c, j, sh in COUNTRY_TOP:
    COUNTRY_SHARE[c] = sh

LEVEL_ORDER = ['Beginner', 'Intermediate', 'Advanced', 'Not stated']
LEVELS = [(l, int(cl.loc[cl.level == l, 'courses'].sum())) for l in LEVEL_ORDER]
HOUR_ORDER = ['under 1', '1 to 2', '2 to 5', '5 to 10', '10 to 20', '20 to 40', '40 or more', 'not stated']
HOUR_LABEL = {'under 1': '< 1 h', '1 to 2': '1-2 h', '2 to 5': '2-5 h', '5 to 10': '5-10 h', '10 to 20': '10-20 h',
              '20 to 40': '20-40 h', '40 or more': '40 h +', 'not stated': 'not stated'}
HOURS = [(HOUR_LABEL[b], int(ch.loc[ch.hours_bucket == b, 'courses'].sum())) for b in HOUR_ORDER]

_links = cps.copy()
_fam = dict(zip(ds.skill_id, ds.family))
_links['fam'] = _links.skill_id.map(_fam)
LINKS_BY_FAMILY = [(sfam(k), int(v)) for k, v in _links.groupby('fam').courses.sum().sort_values(ascending=False).items()]

FAMILY_SKILLS = {}
for fam, g in fg.groupby('role_family'):
    FAMILY_SKILLS[fam] = g.sort_values('jobs', ascending=False)

FAMILY_SUMMARY = fs.set_index('role_family')
SOURCE_MIX = []
_top_fams = [f for f in fs.sort_values('jobs_unfiltered_feed', ascending=False).role_family.head(6)]
_sfm = sf.pivot_table(index='source', columns='role_family', values='jobs', aggfunc='sum').fillna(0)
_sfm = _sfm.loc[_sfm.sum(axis=1).sort_values(ascending=False).index]
for s in _sfm.index:
    row = _sfm.loc[s]
    tot = row.sum() or 1
    vals = [round(100 * row[f] / tot, 1) for f in _top_fams]
    vals.append(round(max(0.0, 100 - sum(vals)), 1))
    SOURCE_MIX.append((src_name(s), vals))
SOURCE_MIX_LEGEND = [short(f) for f in _top_fams] + ['other families']

PATHS = path.copy()
PATH_FAMILIES = sorted(PATHS.role_family.unique(), key=lambda f: -PATHS.loc[PATHS.role_family == f, 'covered_after'].max())

TREND_SKILLS = ms[ms.is_soft_skill == 0].nlargest(4, 'jobs').skill.tolist()
TREND_DATES = sorted(sda.run_date.unique())
_tp = sda[sda.skill.isin(TREND_SKILLS)].pivot_table(index='run_date', columns='skill', values='demand_share')
TREND_SERIES = [(s, [float(_tp.loc[d, s]) * 100 if s in _tp.columns and d in _tp.index else 0.0 for d in TREND_DATES])
                for s in TREND_SKILLS]
POSTINGS_BY_DAY = []
_den = sda.groupby('run_date').denominator_jobs.max()
for d in TREND_DATES:
    POSTINGS_BY_DAY.append((d[5:], int(_den.get(d, 0))))
GAP_TOP = ms[ms.jobs >= 30].nlargest(12, 'gap_index')
THIN_BY_FAMILY = (fg.assign(thin=fg.thin_coverage.astype(str).isin(['1', 'True', 'true']))
                  .groupby('role_family').agg(pairs=('skill_id', 'size'), thin=('thin', 'sum')))
THIN_BY_FAMILY['share'] = 100 * THIN_BY_FAMILY.thin / THIN_BY_FAMILY.pairs
THIN_BY_FAMILY = THIN_BY_FAMILY.sort_values('share', ascending=False)
UNPLACED = int(JOBS - PLACED)
UNPLACED_REASON = ccov.groupby('unresolved_reason').jobs.sum().sort_values(ascending=False)
WM = jm.groupby('work_mode').jobs.sum()
ET = jm.groupby('employment_type_std').jobs.sum()
SOURCES = [src_name(s) for s in rd.sort_values('records_clean', ascending=False).source]
TABS_SOURCES = ['Himalayas', 'Arbeitnow', 'Jobicy', 'Remote OK', 'Remotive', 'Greenhouse', 'Lever', 'Ashby',
                'Microsoft Learn', 'MIT OpenCourseWare', 'MITx Online', 'freeCodeCamp']


# ---------------------------------------------------------------- page chrome
SLICER_CHIPS = ['Source', 'Role family', 'Skill family', 'Run date', 'Soft skills']
COL_W, GUTTER = 505, 15
PANEL_Y = [(252, 250), (512, 250)]


def frame(parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{K.W}" height="{K.H}" viewBox="0 0 {K.W} {K.H}">'
            f'<rect width="{K.W}" height="{K.H}" fill="#ffffff"/>' + ''.join(parts) + '</svg>')


def slot(i):
    """Position of panel i: three across, two down."""
    return 28 + (i % 3) * (COL_W + GUTTER), PANEL_Y[i // 3][0], COL_W, PANEL_Y[i // 3][1]


def kpi_row(cards):
    s = []
    w, gap = 248, 12
    for i, c in enumerate(cards):
        s.append(K.kpi(28 + i * (w + gap), 140, w, 100, *c))
    return s


def strip(y, cells):
    """The insight band: three cells, what it says, what you do about it, what it is worth."""
    s = [K.rect(28, y, 1600 - 56, 56, K.NAVY, rx=8)]
    w = (1600 - 56 - 2 * 10) / 3
    for i, (label, head, body) in enumerate(cells):
        x = 28 + i * (w + 10)
        if i:
            s.append(K.line(x - 5, y + 10, x - 5, y + 46, '#2a5b96', 1))
        s.append(K.t(x + 14, y + 18, label.upper(), 9, '#7fc4f2', 'bold', spacing=1.3))
        s.append(K.t(x + 14, y + 34, K.fit(head, w - 26, 12.5), 12.5, K.WHITE, 'bold'))
        s.append(K.t(x + 14, y + 48, K.fit(body, w - 26, 10), 10, '#b7cfe9'))
    return ''.join(s)


def page(no, title, sub, kpis, panels, cells, sources):
    s = [K.header(title, sub, no), K.slicers(SLICER_CHIPS)]
    s += kpi_row(kpis)
    s += panels
    s.append(strip(776, cells))
    s.append(K.footer(sources, vintage=VINTAGE))
    return frame(s)


def fold(rows, n, label):
    """Top n rows, with the tail folded into one line so a bar never lies about a total."""
    if len(rows) <= n:
        return rows
    head, tail = rows[:n], rows[n:]
    return head + [(f'{label} ({len(tail)})', sum(v for _l, v in tail))]


# ---------------------------------------------------------------- page 1
P1_LIMITS = [
    'Eight boards and four open catalogues: a sample, not the labour market',
    'A skill is a word match in the text: a mention, not a level of skill',
    'Pay is stated by only some postings, in its own currency, and never converted',
    'The catalogues are technical, so the gap is widest outside IT',
    'No posting text is published: the pages show counts, never wording',
]


def p1():
    rows = []
    for n, v, s in BY_SOURCE[:9]:
        rows.append((n, v, s))
    if len(BY_SOURCE) > 9:
        tail_rows = BY_SOURCE[9:]
        rows.append((f'smaller boards ({len(tail_rows)})', sum(v for _n, v, _s in tail_rows),
                     sum(s for _n, _v, s in tail_rows)))
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.hbar(x, y, w, h, rows, 'Postings by source', 'after dedup; the bars add up to the total above',
                         sub_fmt='{v:.1f}%', label_w=205, bar_max=rows[0][1] * 1.16))
    x, y, w, h = slot(1)
    panels.append(K.hbar(x, y, w, h, PROVIDER_ROWS, 'Course catalogue by provider',
                         f'Microsoft Learn and MIT carry all {kfmt(COURSES)} items', label_w=205, gap=6))
    x, y, w, h = slot(2)
    panels.append(K.stacked100(x, y, w, h, [src_short(s) for s in _srm.index[:8]], REGION_COLS,
                               [r[1] for r in REGION_MIX[:8]], 'Where each source posts',
                               "share of that source's location text", row_label_w=140))
    x, y, w, h = slot(3)
    panels.append(K.hbar(x, y, w, h, [(c, j, sh) for c, j, sh in COUNTRY_TOP[:9]], 'Postings by country',
                         'placed postings; share of the placed total on the right', sub_fmt='{v:.1f}%',
                         label_w=170))
    x, y, w, h = slot(4)
    panels.append(K.vbar(x, y, w, h, LEVELS, 'Level, as each source states it',
                         'a course is one level; some state none', color=K.TEAL))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'Read this page with its limits', P1_LIMITS,
                             'every limit has a measured size on a later page', K.RED, fs=10.5, pitch=26))
    kpis = [('Postings', kfmt(JOBS), 'after dedup; feed ' + kfmt(FEED), K.ACCENT, 'current'),
            ('Course catalogue', kfmt(COURSES), f'{PROVIDERS} providers, four open catalogues', K.TEAL,
             pct(FREE / COURSES, 0) + ' free'),
            ('Skills tracked', kfmt(SKILLS), f'{RANKED} asked for 30+ times', K.PURPLE, f'{SOFT_SK} soft'),
            ('Role families', kfmt(FAMILIES), f'{FAM_RANKED} hold 30+ postings', K.AMBER, 'ranked'),
            ('Countries placed', kfmt(COUNTRIES), f'{pct(PLACED / JOBS)} of postings placed', '#4a7fb5', kfmt(PLACED)),
            ('Skills no course teaches', kfmt(len(UNCOVERED)), 'asked for 30+ times', K.RED, 'gap')]
    cells = [('What this page says', f'{kfmt(JOBS)} postings meet {kfmt(COURSES)} courses',
              'two samples of different worlds, and the catalogue is the smaller one'),
             ('What you do with it', 'Read every later page as a ratio, not a count',
              f'a share of {kfmt(JOBS)} is a different claim from a share of {kfmt(COURSES)}'),
             ('What it is worth', f'{pct(FREE / COURSES, 0)} of the catalogue is free',
              'so a recommendation from this report costs a learner time, not money')]
    return page(1, 'Market overview', 'Two sides of one comparison: what is hiring, and what is taught', kpis, panels, cells,
                TABS_SOURCES)



# ---------------------------------------------------------------- page 2
def p2():
    fams = fs.sort_values('jobs_all_sources', ascending=False)
    fam_rows = fold([(short(r.role_family), int(r.jobs_all_sources)) for r in fams.itertuples()],
                    10, 'other families')
    dumbbell_rows = [(short(r.role_family), 100 * r.jobs_all_sources / JOBS, 100 * r.share_of_himalayas_feed)
                     for r in fams.head(10).itertuples()]
    mix_fams = [f for f in fams.role_family.head(5)]
    mix_rows = [src_short(s_) for s_ in _sfm.index[:8]]
    mix_vals = [[round(100 * _sfm.loc[s_, f] / (_sfm.loc[s_].sum() or 1), 1) for f in mix_fams]
                for s_ in _sfm.index[:8]]
    big = fams.iloc[0].role_family
    skill_rows = [(r.skill, kfmt(r.jobs), pct(r.demand_share), kfmt(r.courses))
                  for r in FAMILY_SKILLS[big].head(7).itertuples()]
    pay_rows = [(short(r.role_family), 100 * r.usd_salary_jobs / max(1, r.jobs_all_sources))
                for r in fams.sort_values('usd_salary_jobs', ascending=False).head(9).itertuples()]
    unc = sf[sf.role_family == 'Other / unclassified'].sort_values('jobs', ascending=False)
    unc_rows = [(src_short(r.source), int(r.jobs)) for r in unc.head(8).itertuples()]
    hw = 'Hardware, Research & Engineering'
    unc_fam = 'Other / unclassified'
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.hbar(x, y, w, h, fam_rows, 'Postings per family', 'every posting, one family each',
                         label_w=200, gap=6))
    x, y, w, h = slot(1)
    panels.append(K.dumbbell(x, y, w, h, dumbbell_rows, 'One board against the whole sample',
                             'share of all postings, and share of the Himalayas-only feed', lab_w=200,
                             legend=('all postings', 'Himalayas-only feed')))
    x, y, w, h = slot(2)
    panels.append(K.heatmap(x, y, w, h, mix_rows, [short(f) for f in mix_fams], mix_vals,
                            'Family share inside each board',
                            "the five largest families, as a share of that board", fmt='{v:.0f}'))
    x, y, w, h = slot(3)
    panels.append(K.table(x, y, w, h, ['Skill', 'Postings', 'Of family', 'Courses'], skill_rows,
                          f'What {short(big)} asks for', 'the skills it names most often',
                          widths=[1.7, .8, .8, .7], aligns=['start', 'end', 'end', 'end']))
    x, y, w, h = slot(4)
    panels.append(K.hbar(x, y, w, h, pay_rows, 'Families that state pay',
                         "share of the family's postings with a USD figure",
                         fmt='{v:.1f}%', color=K.AMBER, label_w=200))
    x, y, w, h = slot(5)
    panels.append(K.hbar(x, y, w, h, unc_rows, 'Where the unclassified postings come from',
                         'postings that fit no family, by board', color=K.RED, label_w=170))
    s1 = 100 * fams.iloc[0].jobs_all_sources / JOBS
    s2 = 100 * fams.iloc[1].jobs_all_sources / JOBS
    hw_share = 100 * FAMILY_SUMMARY.loc[hw, 'jobs_all_sources'] / JOBS
    hw_him = 100 * FAMILY_SUMMARY.loc[hw, 'share_of_himalayas_feed']
    unc_share = 100 * FAMILY_SUMMARY.loc[unc_fam, 'jobs_all_sources'] / JOBS
    kpis = [('Largest family', pct(s1 / 100), short(fams.iloc[0].role_family), K.ACCENT,
             kfmt(fams.iloc[0].jobs_all_sources)),
            ('Second family', pct(s2 / 100), short(fams.iloc[1].role_family), K.ACCENT,
             kfmt(fams.iloc[1].jobs_all_sources)),
            ('Hardware & research', pct(hw_share / 100), f'against {hw_him:.1f}% on one board', K.AMBER,
             f'{hw_share - hw_him:.1f} pts'),
            ('Unclassified', pct(unc_share / 100), 'shown, never hidden', K.RED,
             kfmt(FAMILY_SUMMARY.loc[unc_fam, 'jobs_all_sources'])),
            ('Families with 30+', kfmt(FAM_RANKED), f'of {FAMILIES} in the sample', K.PURPLE, 'ranked'),
            ('USD pay stated', pct(SALARY / JOBS), 'postings that can speak about pay', K.TEAL, kfmt(SALARY))]
    cells = [('What this page says', f'Two families hold {s1 + s2:.1f}% of the sample',
              'sales and software lead, and one board reorders the rest'),
             ('What you do with it', 'Never quote a family share without its board',
              f'hardware is {hw_share:.1f}% of the sample and {hw_him:.1f}% of one board'),
             ('What it is worth', f'{unc_share:.1f}% fits no family',
              'a classifier that hid them would overstate every other family')]
    return page(2, 'Role families', 'Who hires most, and how far one job board moves the ranking', kpis, panels, cells,
                TABS_SOURCES)


# ---------------------------------------------------------------- page 3
def p3():
    hard = ms[ms.is_soft_skill == 0].nlargest(12, 'jobs')
    bullet_rows = [(r.skill, 100 * r.demand_share, 100 * r.supply_share) for r in hard.itertuples()]
    fam8 = [f for f in fs.sort_values('jobs_all_sources', ascending=False).role_family.head(8)]
    sfam_keys = [k for k, _v in LINKS_BY_FAMILY[:8]]
    key_of = {sfam(k): k for k in _fam.values()}
    inv = {}
    for k, v in _fam.items():
        inv.setdefault(sfam(v), []).append(k)
    heat_vals = []
    for f in fam8:
        row = []
        for lab in sfam_keys:
            sub = fg[(fg.role_family == f) & (fg.skill_id.isin(inv.get(lab, [])))]
            denom = max(1, fg.loc[fg.role_family == f, 'jobs'].sum())
            row.append(round(100 * sub.jobs.sum() / denom, 1))
        heat_vals.append(row)
    top12 = ms.nlargest(12, 'jobs')
    table_rows = [(r.skill, sfam(r.family), kfmt(r.jobs), pct(r.demand_share), kfmt(r.courses)) for r in top12.itertuples()]
    soft = ms[ms.is_soft_skill == 1].nlargest(8, 'jobs')
    soft_rows = [(r.skill, int(r.jobs), int(r.courses)) for r in soft.itertuples()]
    pay_rows = [(short(r.role_family), 100 * r.usd_salary_jobs / max(1, r.jobs_all_sources))
                for r in fs.sort_values('usd_salary_jobs', ascending=False).head(9).itertuples()]
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.bullet(x, y, w, h, bullet_rows, 'Demand against supply, top hard skills',
                           'bar is the share of postings; the ring is the share of course links', lab_w=172))
    x, y, w, h = slot(1)
    panels.append(K.heatmap(x, y, w, h, [short(f) for f in fam8], [sfam_short(k) for k in sfam_keys], heat_vals,
                            'Family by skill family', "per cent of the family's skill mentions", 
                            fmt='{v:.0f}'))
    x, y, w, h = slot(2)
    panels.append(K.table(x, y, w, h, ['Skill', 'Family', 'Postings', 'Demand', 'Courses'], table_rows,
                          'The twelve most asked skills', 'postings naming the skill, and the courses that teach it',
                          widths=[1.5, 1.2, .75, .75, .7], aligns=['start', 'start', 'end', 'end', 'end'], fs=9.5))
    x, y, w, h = slot(3)
    panels.append(K.hbar(x, y, w, h, [(n, v, c) for n, v, c in soft_rows], 'Soft skills, and what teaches them',
                         'postings naming it; the right column is course links', sub_fmt='{v:,} links',
                         color=K.TEAL, label_w=200))
    x, y, w, h = slot(4)
    panels.append(K.hbar(x, y, w, h, pay_rows, 'Where pay is stated at all', 'share of the family\'s postings with a USD figure',
                         fmt='{v:.1f}%', color=K.AMBER, label_w=200))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'What the pay numbers cannot say', [
        f'Only {kfmt(SALARY)} of {kfmt(JOBS)} postings state a USD annual figure',
        'Bands are stated, not paid: no posting says what the hire got',
        'Currencies are never converted, so a euro band is not in this sample',
        'A seniority label is the board\'s own word, not a grade',
        'No pay number is averaged across families on this page'], 'the sample is a sample of a sample', K.RED, pitch=26))
    kpis = [('Top skill named', pct(ms.jobs.max() / JOBS), ms.loc[ms.jobs.idxmax(), 'skill'], K.ACCENT, kfmt(ms.jobs.max())),
            ('Soft skills', pct(SOFT_MENTIONS / ALL_MENTIONS), 'of every skill mention', K.PURPLE, kfmt(SOFT_MENTIONS)),
            ('Skills ranked', kfmt(RANKED), f'of {SKILLS} tracked, with 30+ postings', K.TEAL, 'ranked'),
            ('Hard skill leader', pct(ms[ms.is_soft_skill == 0].jobs.max() / JOBS),
             ms[ms.is_soft_skill == 0].loc[ms[ms.is_soft_skill == 0].jobs.idxmax(), 'skill'], K.ACCENT, kfmt(ms[ms.is_soft_skill == 0].jobs.max())),
            ('USD pay stated', pct(SALARY / JOBS), 'of postings, in their own currency', K.AMBER, kfmt(SALARY)),
            ('Taught by nothing', kfmt(len(UNCOVERED)), 'skills with 30+ postings', K.RED, 'gap')]
    cells = [('What this page says', f'{ms.loc[ms.jobs.idxmax(), "skill"]} is named by {pct(ms.jobs.max() / JOBS)} of postings',
              f'and the five biggest skills are all soft, which the catalogue barely teaches'),
             ('What you do with it', 'Teach the soft skills as a module, not a course',
              'a mention alone cannot establish communication proficiency'),
             ('What it is worth', f'{pct(SOFT_MENTIONS / ALL_MENTIONS)} of all demand',
              'a learner who ignores soft skills ignores a fifth of what is asked')]
    return page(3, 'Skill demand', 'What postings ask for, how much of it is taught, and where pay can be seen', kpis, panels, cells, TABS_SOURCES)


# ---------------------------------------------------------------- page 4
def p4():
    links = fold(LINKS_BY_FAMILY, 10, 'other families')
    prov_rows = [(r.provider.replace('Microsoft Learn', 'MS Learn'),
                  kfmt(r.courses), pct(r.free_share, 0),
                  (f'{r.hours_median:.2f} h' if r.hours_median == r.hours_median else 'none stated'),
                  pct(r.updated_recent_share, 0)) for r in cp.sort_values('courses', ascending=False).itertuples()]
    unc_rows = [(r.skill, sfam(r.family), kfmt(r.jobs)) for r in UNCOVERED.head(8).itertuples()]
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.hbar(x, y, w, h, links, 'Course-skill links by skill family',
                         'a course counts once for each skill it teaches', label_w=190, gap=6))
    x, y, w, h = slot(1)
    panels.append(K.vbar(x, y, w, h, LEVELS, 'Level, as each source states it',
                         'the source\'s own word: some state none', color=K.TEAL))
    x, y, w, h = slot(2)
    panels.append(K.vbar(x, y, w, h, HOURS, 'Length, as each item states it',
                         f'{kfmt(COURSES - HOURS_STATED)} items state no length; the bars count every item once',
                         color=K.PURPLE, fs=8.5))
    x, y, w, h = slot(3)
    panels.append(K.table(x, y, w, h, ['Provider', 'Items', 'Free', 'Median', 'Updated'], prov_rows,
                          'The four catalogues', 'median length where stated; updated in the last year',
                          widths=[1.5, .7, .6, .9, .8], aligns=['start', 'end', 'end', 'end', 'end'], fs=9.5))
    x, y, w, h = slot(4)
    panels.append(K.table(x, y, w, h, ['Skill', 'Family', 'Postings'], unc_rows,
                          'Skills the catalogue does not teach', 'asked for 30+ times, taught by nothing collected',
                          widths=[1.6, 1.2, .8], aligns=['start', 'start', 'end'], fs=9.5))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'What this page cannot see', [
        f'Only the MIT rows publish per-course metadata: {kfmt(MIT_ITEMS)} of {kfmt(COURSES)}',
        'Microsoft Learn and freeCodeCamp publish counts, not courses',
        'No course description is republished anywhere in this project',
        'Length is missing for MIT entirely, so its median is blank, never zero',
        'A link is a word match: a course that mentions a skill may not teach it'], 'each limit is a measured count', K.RED, pitch=26))
    kpis = [('Catalogue items', kfmt(COURSES), f'{PROVIDERS} providers, four catalogues', K.TEAL, 'total'),
            ('Free', pct(FREE / COURSES, 0), f'{kfmt(COURSES - FREE)} are paid and kept', K.TEAL, 'free'),
            ('Length stated', pct(HOURS_STATED / COURSES), f'{kfmt(HOURS_STATED)} items state one', K.PURPLE, 'known'),
            ('With a certificate', pct(CERT / COURSES), f'{kfmt(CERT)} certificates of completion', K.RED, 'MIT only'),
            ('Course-skill links', kfmt(LINKS), 'one row per course and skill', K.ACCENT, 'links'),
            ('Skill families', kfmt(len(LINKS_BY_FAMILY)), 'the dictionary\'s groupings', K.AMBER, 'ranked')]
    cells = [('What this page says', f'{pct(FREE / COURSES, 0)} free, and mostly short',
              f'MIT states no length at all'),
             ('What you do with it', 'Build a path from modules, not from courses',
              'catalog items include modules and learning paths'),
             ('What it is worth', f'{pct(HOURS_STATED / COURSES)} of items state a length',
              'any "hours to learn" figure would be invented for the other ' + pct(1 - HOURS_STATED / COURSES, 0))]
    return page(4, 'Course supply', 'Which skills free and paid catalog entries mention', kpis, panels, cells, TABS_SOURCES)


# ---------------------------------------------------------------- page 5
def p5():
    hard = ms[(ms.is_soft_skill == 0) & (ms.jobs >= 30)].nlargest(40, 'jobs')
    pts = [('', 100 * r.supply_share, 100 * r.demand_share,
            K.RED if r.gap_index >= 40 else (K.AMBER if r.gap_index >= 20 else K.ACCENT),
            4 + min(7, r.jobs / 900)) for r in hard.itertuples()]
    gap_rows = [(r.skill, r.gap_index) for r in GAP_TOP.itertuples()]
    thin_rows = [(short(f), float(r.share)) for f, r in THIN_BY_FAMILY.head(9).iterrows()]
    unc_rows = [(r.skill, sfam(r.family), kfmt(r.jobs)) for r in UNCOVERED.head(9).itertuples()]
    cg = csg[csg.jobs >= 30]
    ctry = (cg.sort_values('gap_index', ascending=False).drop_duplicates('country')
            .head(8)[['country', 'skill', 'demand_share', 'gap_index']])
    ctry_rows = [(r.country, r.skill, pct(r.demand_share), f'{r.gap_index:.1f}') for r in ctry.itertuples()]
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.scatter(x, y, w, h, pts, 'Supply against demand',
                            'forty most asked hard skills; red is an index of 40+, amber 20 to 40, size is postings',
                            xlab='share of course links', ylab='share of postings', vline=1.0, hline=5.0))
    x, y, w, h = slot(1)
    panels.append(K.hbar(x, y, w, h, gap_rows, 'Ranked gap index',
                         'demand share divided by supply share, floored at 0.5%',
                         fmt='{v:.1f}', color=K.RED, label_w=185, gap=6))
    x, y, w, h = slot(2)
    panels.append(K.hbar(x, y, w, h, thin_rows, 'Thin coverage by family',
                         'pairs with demand and fewer than three courses', fmt='{v:.1f}%',
                         color=K.AMBER, label_w=185))
    x, y, w, h = slot(3)
    panels.append(K.table(x, y, w, h, ['Skill', 'Family', 'Postings'], unc_rows,
                          'Skills with no course at all', 'thirty or more postings, zero course links',
                          widths=[1.6, 1.2, .8], aligns=['start', 'start', 'end'], fs=9.5))
    x, y, w, h = slot(4)
    panels.append(K.table(x, y, w, h, ['Country', 'Worst gap', 'Demand', 'Index'], ctry_rows,
                          'Where the gap is sharpest', "the country's largest gap index, 30+ postings",
                          widths=[1.2, 1.5, .8, .7], aligns=['start', 'start', 'end', 'end'], fs=9.5))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'How to read a gap index', [
        "Demand is the skill's share of postings; supply is its share of course links",
        'A family or country index divides local demand by market supply',
        'So a family index is not comparable with the market index',
        'Supply is floored at 0.5% of links, so a zero-course skill stays finite',
        'A high index says the market under-serves it, not that one course fixes it'],
        'one number, one meaning', K.RED, pitch=26))
    kpis = [('Skills no course teaches', kfmt(len(UNCOVERED)), 'with 30+ postings', K.RED, 'gap'),
            ('Worst gap', f'{GAP_TOP.gap_index.max():.1f}', GAP_TOP.iloc[0].skill, K.RED,
             kfmt(GAP_TOP.iloc[0].jobs)),
            ('Thin pairs', kfmt(THIN_PAIRS), f'of {kfmt(len(fg))} pairs', K.AMBER, pct(THIN_PAIRS / len(fg))),
            ('Skills ranked', kfmt(RANKED), 'the population a gap is read on', K.TEAL, 'ranked'),
            ('Countries with a gap', kfmt(int(cg.country.nunique())), 'with 30+ placed postings', K.PURPLE, 'placed'),
            ('Course links', kfmt(LINKS), 'the supply side of every index', K.ACCENT, 'links')]
    cells = [('What this page says', f'{kfmt(len(UNCOVERED))} skills are asked for and taught by nothing',
              'and the sharpest gap is a soft skill, not a technical one'),
             ('What you do with it', 'Start with the uncovered list, not with the ranking',
              'a zero-course skill cannot be fixed by a better path'),
             ('What it is worth', f'{pct(THIN_PAIRS / len(fg))} of family-skill pairs are thin',
              'the catalogue is broad and shallow exactly where the demand is deep')]
    return page(5, 'The gap', 'Where demand outruns supply, by skill, by family and by country', kpis, panels, cells,
                TABS_SOURCES)


# ---------------------------------------------------------------- page 6
def p6():
    cov = []
    for f in PATH_FAMILIES:
        g = PATHS[PATHS.role_family == f]
        cov.append((short(f), int(g.covered_after.max()), f'{int(g.covered_after.max())}/{int(g.required.max())}'))
    starts = [f for f in PATH_FAMILIES if int(PATHS.loc[PATHS.role_family == f, 'step'].min()) == 1] or PATH_FAMILIES
    deep = max(starts, key=lambda f: (len(PATHS[PATHS.role_family == f]),
                                      PATHS.loc[PATHS.role_family == f, 'covered_after'].max()))
    g = PATHS[PATHS.role_family == deep].sort_values('step')
    step_rows = []
    for r in g.itertuples():
        adds = len([x for x in str(r.new_skills).split(',') if x.strip()]) if str(r.new_skills) != 'nan' else 0
        step_rows.append((str(int(r.step)), str(r.title)[:44],
                          (f'{r.hours:.1f} h' if r.hours == r.hours else 'none'),
                          str(adds), f'{int(r.covered_after)}/{int(r.required)}'))
    hours_stated = int(PATHS.hours.notna().sum())
    mit_steps = int((PATHS.provider.astype(str).str.startswith('MIT')).sum())
    stops = []
    for f in PATH_FAMILIES:
        gf = PATHS[PATHS.role_family == f]
        miss = fg[(fg.role_family == f) & (fg.courses == 0)].sort_values('jobs', ascending=False)
        names = miss.skill.head(1).tolist()[0] if len(miss) else 'none: every skill has a course'
        stops.append((short(f), f'{int(gf.covered_after.max())}/{int(gf.required.max())}', names))
    no_path = [short(f) for f in fs.sort_values('jobs_all_sources', ascending=False).role_family
               if f not in set(PATH_FAMILIES)]
    covered_skills = []
    for r in PATHS.itertuples():
        for x in str(r.new_skills).split(','):
            x = x.strip()
            if x and x != 'nan' and x not in covered_skills:
                covered_skills.append(x)
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.hbar(x, y, w, h, cov, 'Skills covered, of the twelve most asked',
                         'the greedy path adds the course that covers most of what is missing',
                         fmt='{v:d}', sub_fmt='{v}', label_w=200, bar_max=12, gap=8))
    x, y, w, h = slot(1)
    panels.append(K.table(x, y, w, h, ['Step', 'Course', 'Hours', 'Adds', 'Covered'], step_rows,
                          f'The path for {short(deep)}',
                          'one step per row, in order, from step 1',
                          widths=[.45, 2.35, .7, .55, .8], aligns=['end', 'start', 'end', 'end', 'end'], fs=9))
    x, y, w, h = slot(2)
    panels.append(K.table(x, y, w, h, ['Family', 'Covered', 'Top skill with no course'], stops,
                          'Where every path stops', 'the largest skill the catalogue cannot supply',
                          widths=[1.15, .55, 1.3], aligns=['start', 'end', 'start'], fs=7.5, row_h=10.5))
    x, y, w, h = slot(3)
    _covmax = {f: int(PATHS.loc[PATHS.role_family == f, 'covered_after'].max()) for f in PATH_FAMILIES}
    _reqmax = {f: int(PATHS.loc[PATHS.role_family == f, 'required'].max()) for f in PATH_FAMILIES}
    _worst = min(_covmax.values())
    thin = [f'{short(f)} {_covmax[f]} of {_reqmax[f]}' for f in PATH_FAMILIES if _covmax[f] == _worst]
    panels.append(K.listcard(x, y, w, h, 'Where the paths are thinnest', thin,
                             f'and {", ".join(no_path) if no_path else "no family"} has no path at all',
                             K.RED, pitch=24))
    x, y, w, h = slot(4)
    panels.append(K.listcard(x, y, w, h, 'The skills the steps add', covered_skills[:7],
                             f'{len(covered_skills)} skills in all, across the {len(PATHS)} steps',
                             K.TEAL, pitch=22))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'Why the hours column is blank', [
        f'MIT OpenCourseWare states no length for any of its {kfmt(MIT_OCW)} items',
        f'{mit_steps} of the {len(PATHS)} steps are MIT courses, so those steps have no hours',
        'The length is blank, never zero: a zero would read as "instant"',
        'A path is ordered by coverage, not by time',
        'Microsoft Learn items do state lengths, so a mixed path could state hours'],
        'blank is a fact, not a gap', K.RED, pitch=26))
    best = int(PATHS.groupby('role_family').covered_after.max().max())
    worst = int(PATHS.groupby('role_family').covered_after.max().min())
    kpis = [('Families with a path', kfmt(len(PATH_FAMILIES)), f'of {FAMILIES} in the sample', K.ACCENT, 'built'),
            ('Best covered', f'{best} of 12', short(PATHS.groupby('role_family').covered_after.max().idxmax()),
             K.TEAL, 'top'),
            ('Worst covered', f'{worst} of 12', short(PATHS.groupby('role_family').covered_after.max().idxmin()),
             K.RED, 'bottom'),
            ('Steps built', kfmt(len(PATHS)), f'one row per step, {len(PATH_FAMILIES)} families', K.PURPLE, 'steps'),
            ('Hours stated', kfmt(hours_stated), f'of {len(PATHS)} steps, the rest are MIT', K.AMBER, 'blank'),
            ('No path', kfmt(FAMILIES - len(PATH_FAMILIES)), 'families with no ordered path', K.RED, 'missing')]
    cells = [('What this page says', 'Fourteen of the fifteen families have a free path',
              f'the best covers {best} of 12, the weakest {worst} of 12'),
             ('What you do with it', 'Show the missing list with the path',
              'a path that hides its gaps teaches a learner to trust it'),
             ('What it is worth', f'{best} of 12 at best',
              'the honest promise is a start, not a qualification')]
    return page(6, 'Coverage paths', 'What a learner can actually take, family by family, and where it stops', kpis,
                panels, cells, TABS_SOURCES)


# ---------------------------------------------------------------- page 7
def p7():
    donut_parts = [('passed', GATES_PASS, K.TEAL), ('advisory flag', GATES_ADV, K.AMBER),
                   ('not checked', GATES_NC, K.PURPLE)]
    run_rows = [(src_name(r.source), str(int(r.requests)), kfmt(r.records_raw), kfmt(r.records_clean),
                 pct(r.records_clean / max(1, r.records_raw), 0)) for r in rd.sort_values('records_clean', ascending=False).itertuples()]
    gate_short = {'G16': 'Rows against the source median', 'G17': 'Median posting age over 45 days'}
    # One row per gate and reason, with the number of sources it covers: 58 rows in one panel printed on top of each
    # other, and 56 of them are the same advisory check on 56 boards.
    _groups, _gate_name = {}, {}
    for r in GATES_BAD.itertuples():
        _gid = str(r.gate).split()[0]
        _gate_name[_gid] = gate_short.get(_gid, str(r.gate).split(maxsplit=1)[-1])
        _why = 'not checked' if str(r.detail or '').startswith('NOT CHECKED') else str(r.severity)
        _groups.setdefault((_gid, _why), []).append(str(r.scope))
    bad_rows = [(f'{_gid} {_gate_name[_gid]}'[:44],
                 f'{len(scopes)} source' + ('' if len(scopes) == 1 else 's') + ('' if len(scopes) > 1 else f': {scopes[0]}'),
                 _why) for (_gid, _why), scopes in sorted(_groups.items(), key=lambda kv: (kv[0][1] != 'not checked', -len(kv[1])))]
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.donut(x, y, w, h, donut_parts, 'Quality gates this run',
                          'advisory = median listing age, does not gate; not checked = below floor',
                          center_top=pct(GATES_PASS / GATES_RUN, 1),
                          center_bottom='pass rate'))
    x, y, w, h = slot(1)
    panels.append(K.table(x, y, w, h, ['Source', 'Calls', 'Raw', 'Clean', 'Kept'], run_rows,
                          'What each source returned', 'raw rows and the rows that survived cleaning',
                          widths=[1.3, .6, .8, .8, .6], aligns=['start', 'end', 'end', 'end', 'end'], fs=9))
    x, y, w, h = slot(2)
    panels.append(K.linechart(x, y, w, h, [d[5:] for d in TREND_DATES], TREND_SERIES,
                              'Demand share by day', "four most asked hard skills; share of that day's postings",
                              pct=True, ymax=max(max(v) for _n, v in TREND_SERIES) * 1.25))
    x, y, w, h = slot(3)
    panels.append(K.vbar(x, y, w, h, POSTINGS_BY_DAY, 'Postings per day',
                         'current postings after dedup; 12-02 ran a smaller source set', color=K.ACCENT, fs=8.5,
                         label_every=3))
    x, y, w, h = slot(4)
    panels.append(K.table(x, y, w, h, ['Gate', 'Scope', 'Severity'], bad_rows,
                          'The gates that did not pass', f'{GATES_BLOCK} blocking, {GATES_ADV} advisory, {GATES_NC} not checked',
                          widths=[2.0, .9, .8], aligns=['start', 'start', 'start'], fs=9))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'How to read the history', [
        f'{RUNS_FULL} runs recorded as full quality, {len(TREND_DATES)} stored days in all',
        'A day the source mix changed moves every share: read the shape, not the level',
        'Every history table keeps every stored day: a date filter answers for it',
        'A source returning fewer rows is named here, never smoothed away',
        'The published day is the day Power BI reads, and it is printed in the footer'], 'trust is a number here', K.PURPLE, pitch=26))
    # The card is narrow, so the four numbers are split across it: the value carries passed and run, the caption the
    # advisory and not-checked counts, and the badge the blocking failures. A caption long enough to hold all four was
    # cut off with an ellipsis, which is how "276 of 334" came to read as 58 failures in the first place.
    kpis = [('Gates passed', f'{GATES_PASS} of {GATES_RUN}',
              f'{GATES_ADV} advisory · {GATES_NC} not checked', K.TEAL, f'{GATES_BLOCK} blocking'),
            ('Sources reporting', kfmt(SOURCES_OK), 'of 12, all returned rows', K.ACCENT, 'ok'),
            ('Raw to clean', pct(CLEAN / RAW), f'{kfmt(CLEAN)} of {kfmt(RAW)} rows', K.PURPLE, 'kept'),
            ('Runs recorded', kfmt(RUNS_FULL), 'full-quality days in the history', K.AMBER, 'full'),
            ('Published run date', RUN, 'the day the model reads', K.NAVY, 'manifest'),
            ('Advisory flags', kfmt(GATES_ADV), 'median listing age: does not gate', K.AMBER, 'review')]
    cells = [('What this page says', f'{GATES_PASS} of {GATES_RUN} pass: {GATES_ADV} advisory, {GATES_NC} not checked, {GATES_BLOCK} blocking',
              'every part is named on this page, not hidden'),
             ('What you do with it', 'Quote the gate result with the day',
              'a page without a date is a claim, not a measurement'),
             ('What it is worth', f'{pct(CLEAN / RAW)} of raw rows survive cleaning',
              'the rest are duplicates, empty rows and expired postings')]
    return page(7, 'Trust and trends', 'Can the numbers be believed, and how do they move', kpis, panels, cells, TABS_SOURCES)


# ---------------------------------------------------------------- page 8


def p8():
    """Geography: where the postings are, and whether the gap looks the same in each country.

    Every figure is computed from the run's own tables. The country gap heatmap reads mart_country_skill_gap, which
    holds only the countries with enough placed postings to rank; a country outside it is blank on that panel and named
    on the card beside it, never drawn as a zero."""
    csx = cs.sort_values('jobs', ascending=False)
    top_rows = [(str(r.country), int(r.jobs)) for r in csx.head(12).itertuples()]
    top5 = csx.head(5).jobs.sum() / max(1, PLACED)
    WHY = {'multiple_countries': 'several countries named', 'unrecognised': 'no country in the text',
           'region_only': 'a region, not a country', 'region_and_country': 'region and a country',
           'no_text': 'no location field', 'remote_only': 'remote or worldwide only'}
    why_rows = [(WHY.get(str(k), str(k)), int(v)) for k, v in
                ccov[ccov.unresolved_reason.notna()].groupby('unresolved_reason').jobs.sum()
                .sort_values(ascending=False).items()]
    reach = cr[['country_iso2', 'continent']]
    cont = (cs.merge(reach, on='country_iso2', how='left').groupby('continent').jobs.sum()
            .sort_values(ascending=False))
    cont_rows = [(str(k), int(v)) for k, v in cont.items() if str(k) != 'nan']
    # the heatmap: the eight countries with the most postings, against the eight hard skills the market asks for most
    hc = csx.head(8)
    SHORT_SKILL = {'Supply Chain / Logistics': 'Supply chain', 'Account Management': 'Account mgmt',
                   'Generative AI': 'Gen. AI', 'Brand Strategy': 'Brand', 'Time Management': 'Time mgmt',
                   'Problem Solving': 'Problem solving', 'Customer Service': 'Customer svc',
                   'Project Management': 'Project mgmt', 'Data Analysis': 'Data analysis',
                   'Adaptability / Self-starter': 'Adaptability'}
    hskills = [str(s) for s in ms[ms.is_soft_skill == 0].sort_values('jobs', ascending=False).skill.head(8)]
    hlabels = [SHORT_SKILL.get(s, s if len(s) <= 14 else s[:13] + '.') for s in hskills]
    piv = csg.pivot_table(index='country_iso2', columns='skill', values='gap_index', aggfunc='max')
    vals = []
    for iso in hc.country_iso2:
        row = []
        for s in hskills:
            v = piv.loc[iso, s] if (iso in piv.index and s in piv.columns) else None
            row.append(float(v) if v is not None and v == v else 0.0)
        vals.append(row)
    # named or read from a place, as a share of that country's own placed postings
    stack_rows, stack_matrix = [], []
    for r in csx.head(8).itertuples():
        tot = max(1, int(r.jobs))
        stack_rows.append(str(r.country))
        stack_matrix.append([100 * int(r.named_jobs) / tot, 100 * int(r.place_jobs) / tot])
    ranked = csg[csg.country_iso2.isin(csx.head(10).country_iso2)]
    widest = ranked.sort_values('gap_index', ascending=False).iloc[0] if len(ranked) else None
    ranked_countries = int(csg.country_iso2.nunique())
    africa = int(cont.get('Africa', 0) or 0)
    africa_seen = int(cs.merge(reach, on='country_iso2', how='left')
                      .query('continent == "Africa"').shape[0])
    THRESH = country_coverage()['THRESHOLD']
    panels = []
    x, y, w, h = slot(0)
    panels.append(K.hbar(x, y, w, h, top_rows, 'Where the postings are',
                         f'the top five hold {pct(top5, 0)} of every placed posting',
                         label_w=170, value_pad=58, fs=10))
    x, y, w, h = slot(1)
    panels.append(K.hbar(x, y, w, h, why_rows, 'Why a posting has no country',
                         f'of {kfmt(UNPLACED)} postings placed in no single country',
                         color=K.RED, label_w=190, value_pad=54, fs=10))
    x, y, w, h = slot(2)
    panels.append(K.heatmap(x, y, w, h, [str(c) for c in hc.country], hlabels, vals,
                            'Country gap, country by skill',
                            'demand share over supply share: a taller block asks for more than the catalogues teach',
                            fmt='{v:.0f}'))
    x, y, w, h = slot(3)
    panels.append(K.stacked100(x, y, w, h, stack_rows, ['named in the text', 'read from a place'], stack_matrix,
                               'Named, or read from a place',
                               'share of that country\'s placed postings, by the method that placed them',
                               row_label_w=170))
    x, y, w, h = slot(4)
    panels.append(K.hbar(x, y, w, h, cont_rows, 'Postings by continent',
                         'placed postings only; the sample is North American and European',
                         label_w=160, value_pad=58, fs=10))
    x, y, w, h = slot(5)
    panels.append(K.listcard(x, y, w, h, 'What a country row cannot say', [
        f'{kfmt(len(cs))} of the {kfmt(len(cr))} countries named anywhere hold a placed posting',
        f'{kfmt(ranked_countries)} countries carry skill rows: {kfmt(THRESH)} placed postings is the floor',
        f'Africa holds {kfmt(africa)} placed postings, across {kfmt(africa_seen)} of its countries',
        'A country index divides that country\'s demand by market-wide supply, not its own',
        f'Work mode is stated for {pct(WM.drop("unknown", errors="ignore").sum() / max(1, JOBS), 0)} of postings, '
        f'employment type for {pct(ET.drop("unknown", errors="ignore").sum() / max(1, JOBS), 0)}'],
        'thin sampling is named, not smoothed', K.AMBER, pitch=26))
    kpis = [('Placed in one country', kfmt(PLACED), f'{pct(PLACED / max(1, JOBS))} of all postings', K.TEAL, 'placed'),
            ('No single country', kfmt(UNPLACED), f'{pct(UNPLACED / max(1, JOBS))} name several or none', K.RED,
             'unplaced'),
            ('Countries', kfmt(len(cs)), f'of {kfmt(len(cr))} named anywhere', K.ACCENT, 'named'),
            ('Top country', str(csx.iloc[0].country), f'{pct(int(csx.iloc[0].jobs) / max(1, PLACED), 0)} of placed',
             K.PURPLE, 'top'),
            ('Countries with a gap', kfmt(ranked_countries), 'enough postings to rank a skill', K.AMBER, 'ranked'),
            ('Widest gap', (f'{widest.country}' if widest is not None else 'none'),
             (f'{widest.skill} at {widest.gap_index:.1f}' if widest is not None else 'no country to rank'),
             K.RED, 'gap')]
    cells = [('What this page says', f'{pct(PLACED / max(1, JOBS))} of postings name one country',
              f'the other {kfmt(UNPLACED)} name several, a region, or nothing'),
             ('What you do with it', 'Read a country with its own gap, never with the market index',
              'the two divide by different supply'),
             ('What it is worth', f'{kfmt(ranked_countries)} countries can be ranked at all',
              'the rest are named on the card, not drawn as zero')]
    return page(8, 'Geography', 'Where the postings are, and whether the gap looks the same in each country', kpis,
                panels, cells, TABS_SOURCES)


BUILDERS = {1: p1, 2: p2, 3: p3, 4: p4, 5: p5, 6: p6, 7: p7, 8: p8}


def build_pages():
    PAGES.mkdir(parents=True, exist_ok=True)
    for n, fn in BUILDERS.items():
        (PAGES / f'p{n}.svg').write_text(fn(), encoding='utf-8')
    return [f'p{n}.svg' for n in BUILDERS]


# ---------------------------------------------------------------- documents
DAX_CSS = """
pre { break-inside: auto; font-size: 6.6pt; line-height: 1.28; }
pre code { font-size: 6.6pt; }
"""

LANDSCAPE_CSS = """
@page pageimg { size: 420mm 236.25mm; margin: 0; }
.pg { page: pageimg; break-before: page; break-after: page; margin: 0; padding: 0; }
.pg img { width: 420mm; height: 236.25mm; margin: 0; }
"""


def _tab(name, **kw):
    """A table for the guide, from the run's exports (pipeline/collect/fetch_run_exports.py puts them there)."""
    import headline
    return pd.read_csv(headline._path(name), keep_default_na=False, **kw)


def fill_rows(text):
    def sub(m):
        import headline
        f = headline._path(m.group(1))
        if not f.exists():
            return m.group(2)
        with open(f, encoding='utf-8') as fh:
            return f'{sum(1 for _ in fh) - 1:,}'
    return re.sub(r'\{\{rows:([a-z_]+)\|([^}]*)\}\}', sub, text)


def build_doc(src_name, out_name, label, color, keyword, force=False, css_extra=''):
    src = DOCS_DIR / src_name
    if not src.exists():
        print('missing', src_name)
        return
    out = PDF_DIR / out_name
    text, title, purpose, body, heads = B.parse(src)
    # The keyword hashes the document as committed, before the row-count markers are filled: check_pdfs hashes the
    # markdown file itself, and a document that carries `{{rows:table|}}` could otherwise never match the PDF it built.
    raw = body
    body = fill_rows(body)
    if B.refresh_md_toc(src, text, heads):
        text, title, purpose, body, heads = B.parse(src)
        raw = body
        body = fill_rows(body)
    doc = dict(group='master', title=title, purpose=purpose, body=body, heads=heads)
    h = hashlib.sha256((raw + title + purpose).encode()).hexdigest()[:12]
    style = hashlib.sha256(B.CSS.read_bytes() + Path(__file__).read_bytes()).hexdigest()[:12]
    import doc_stamp
    prov = doc_stamp.provenance()
    stamp = B.run_stamp()
    kw = f'{keyword}:{h} style:{style} stamp:{prov["run_id"]}:{prov["commit"][:7]}:{prov["data_cutoff"]}'
    if not force and out.exists() and B.has_keyword(out,kw):
        print(out.name, 'up to date')
        return
    sec, _pc = B.section(1, doc, src_name, '', label=label, color=color, stamp=stamp)
    page = B.page_html([sec], [css_extra], kw)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML(string=page, base_url=str(DOCS_DIR)).write_pdf(out)
    print('built', out.name)



# ---------------------------------------------------------------- the measure library
TABLES = [('dim_skill', 'the skill dictionary'), ('dim_source', 'the job and course source register'), ('dim_catalog', 'the course sources only, for stg_course'),
          ('stg_course', 'catalogue items'), ('stg_job', 'postings, not published'),
          ('fact_job_skill', 'posting to skill, not published'), ('fact_course_skill', 'course to skill'),
          ('mart_skill_gap', 'demand and supply per skill'), ('mart_family_summary', 'postings per family'),
          ('mart_family_skill_gap', 'family by skill pairs'), ('fact_family_path', 'coverage paths'),
          ('gate_results', 'quality gates'), ('pipeline_run', 'one row per source per run'),
          ('course_day', 'the days whose course tables the archive rebuilt'),
          ('skill_daily', 'one row per skill per run'),
          ('dim_country', 'one row per country, with continent and region group'),
          ('mart_country_summary', 'postings placed in one country'),
          ('mart_country_skill_gap', 'demand and supply per country and skill'),
          ('mart_country_coverage', 'how each posting\'s location was handled, per source'),
          ('mart_country_reach', 'placed and listed postings per country'),
          ('mart_job_mix', 'source kind by employment type and work mode'),
          ('mart_source_region', 'postings by source and region group'),
          ('mart_source_family', 'postings by source and role family'),
          ('dim_role_family', 'the role family list'), ('dim_country_region', 'the region groups of countries'), ('dim_source_region', 'the region groups of postings'),
          ('dim_employment_type', 'employment type list'), ('dim_work_mode', 'work mode list')]

FOLDERS = ['0 Model', '1 Market', '2 Families', '3 Demand', '4 Supply', '5 Gap', '6 Paths', '7 Health',
           '8 Countries', '9 Time']


def date_table_dax():
    """The Date table: the days every history table holds, from the first day all of them have a row to the last.

    The first day is the newest of the tables' first days, so a day stored only by the tables that existed at the time
    is never offered in the slicer: the family, country, gate and source marts start later than skill_daily and the
    course facts, and a day before those marts start answers blank on every page that reads them. The list is generated
    from the history tables, not typed, so a table added to the history set moves the start forward by itself instead of
    quietly reintroducing a day that returns nothing.

    course_day is in that list for the same reason and it is the binding one: the course pages read tables rebuilt per
    day from the run's own raw snapshot, and the snapshot starts later than the job history does. Before it was in the
    list the slicer offered days the course pages could not answer; the day it starts on is read from data/history, not
    stated here.
    """
    tables = sorted(set(HISTORY_TABLES) | {'skill_daily'})
    mins = ',\n'.join(f'            MIN ( {t}[run_date] )' for t in tables)
    return f'''Date =
VAR FirstDate =
    MAXX (
        {{
{mins}
        }},
        [Value]
    )
VAR LastDate = MAX ( skill_daily[run_date] )
RETURN
ADDCOLUMNS (
    CALENDAR ( FirstDate, LastDate ),
    "Year", YEAR ( [Date] ),
    "Quarter", QUARTER ( [Date] ),
    "Month", MONTH ( [Date] ),
    "Month Name", FORMAT ( [Date], "MMMM" ),
    "Month Year", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "Day Name", FORMAT ( [Date], "dddd" ),
    "Day of Week", WEEKDAY ( [Date], 2 ),
    "Week", WEEKNUM ( [Date], 21 ),
    "Week Start", [Date] - WEEKDAY ( [Date], 2 ) + 1,
    "Is Weekend", WEEKDAY ( [Date], 2 ) > 5
)'''


def dax_query():
    """The one query: every measure defined on the Measures table, then evaluated in one row."""
    lines = ['DEFINE']
    for name, folder, purpose, fmt, dax in CORE:
        lines.append(f'    // {folder} · {purpose}')
        lines.append(f'    MEASURE \'Measures\'[{name}] =')
        lines.append(f'        {PINNED.get(name, dax)}')
    lines.append('EVALUATE')
    pairs = ', '.join(f'"{n}", [{n}]' for n, *_ in CORE)
    lines.append('ROW(')
    chunk = []
    cur = '    '
    for part in pairs.split(', '):
        piece = part + ', '
        if len(cur) + len(piece) > 96:
            chunk.append(cur.rstrip())
            cur = '    '
        cur += piece
    chunk.append(cur.rstrip().rstrip(','))
    lines.extend(chunk)
    lines.append(')')
    return '\n'.join(lines)


def catalogue_query():
    rows = []
    for name, folder, purpose, fmt, dax in CORE:
        rows.append(f'            {{ "{name}", "{folder}", "{fmt}", "{purpose}" }}')
    return ('EVALUATE\n'
            'DATATABLE(\n'
            '    "Measure", STRING,\n'
            '    "Page", STRING,\n'
            '    "Format", STRING,\n'
            '    "What it answers", STRING,\n'
            '    {\n' + ',\n'.join(rows) + '\n    }\n'
            ')\n')


def rules_markdown():
    """Section 3: the rules that keep totals honest. Every figure is read from the exports, none is typed."""
    HF = headline.figures()
    cs = _tab('mart_country_summary'); cg = _tab('mart_country_skill_gap')
    cr = _tab('mart_country_reach'); sc = pd.read_csv(headline._path('stg_course'))
    fcs = _tab('fact_course_skill')
    total = int(fs.jobs_all_sources.sum()); placed = int(cs.jobs.sum()); feed = int(fs.jobs_unfiltered_feed.sum())
    him = int(fs.jobs_himalayas_feed.sum()); ncourse = sc.course_key.nunique()
    f = lambda x: f'{int(x):,}'
    o = []; a = o.append
    a('## 3. Rules that keep totals honest')
    a('')
    a('### 3.1 One day at a time')
    a('')
    a(f'The model keeps every stored day, not one snapshot: {len(HISTORY_TABLES)} tables are read from `data/history`, one block of '
      'rows per run date with `run_date` as the first column, and each is related to `Date[Date]`. A date filter therefore reaches '
      'the rows of that day. With no date selected the tables would hold every stored day at once, so every measure that reads one of '
      f'them is pinned to the day in context: {len(UNPINNED)} of the {len(CORE)} measures in this query are written to `dashboard/measures-model.dax` as '
      '`VAR _asof = [Run Date] RETURN CALCULATE(<the expression below>, \'Date\'[Date] = _asof)`. '
      '`[Run Date]` is the selected date, or the newest stored run when nothing is selected, so a page with no date filter shows the '
      'latest day and never the sum of every day. Three measures keep their plain form because they mean to span days: `[Runs Recorded]`, '
      '`[Runs Not Comparable]` and `[Skill Share Change]`. The text below is the authored expression, without the wrapper.')
    a('')
    a('### 3.2 One total')
    a('')
    a(f'`[Total Jobs]` is the authoritative count of current postings: `SUM(mart_family_summary[jobs_all_sources])`, '
      f'**{f(total)}** on the ' + headline.run_label() + ' run. Every other total either is this measure or is checked against it: '
      f'`[Market Jobs]` is the same measure with the role family filter removed and is the denominator of every '
      f'market-wide share; `[Coverage Jobs]` (country coverage table) and `[Job Rows]` (row count of `stg_job`, '
      f'local runs only) must equal it, and `pipeline/warehouse/verify_model.py` fails the run when they do not. A card that '
      f'shows a posting total must use `[Total Jobs]`; no visual sums a column of a skill table to get one.')
    a('')
    a('### 3.2 Columns that must never be summed')
    a('')
    a('A posting names several skills, so it sits in several skill rows. The skill tables count each skill '
      'separately, which makes the column right on a row and wrong as a total. The measures that read these columns '
      '(`[Skill Job Count]`, `[Family Skill Jobs]`, `[Country Skill Jobs]`) return blank unless exactly one skill is '
      'in context, so a total row shows nothing instead of a wrong number. `[Skill Mentions]` is the one place a sum is '
      'allowed, and it is named as mentions (skill and posting pairs), never as postings.')
    a('')
    a('| Column | Sum of its rows | The true total | Why it is wrong to add |')
    a('|---|---|---|---|')
    a(f'| `mart_skill_gap[jobs]` | {f(ms.jobs.sum())} | {f(total)} postings | one posting counts once for every skill it names ({ms.jobs.sum() / total:.1f} on average) |')
    a(f'| `mart_family_skill_gap[jobs]` | {f(fg.jobs.sum())} | {f(total)} postings | same reason, inside each role family |')
    a(f'| `mart_country_skill_gap[jobs]` | {f(cg.jobs.sum())} | {f(placed)} placed postings | same reason, inside each country |')
    a(f'| `mart_skill_gap[courses]`, `mart_family_skill_gap[courses]`, `mart_country_skill_gap[courses]` | {f(ms.courses.sum())} (market table) | {f(ncourse)} courses | one course teaches several skills; the table counts it once per skill ({f(len(fcs))} course and skill pairs) |')
    a(f'| `mart_skill_gap[denominator_jobs]`, `[denominator_courses]` | {f(ms.denominator_jobs.sum())} | {f(total)} | a constant repeated on every row ({len(ms)} rows) |')
    a('| `family_jobs`, `country_jobs` | repeated per skill | the family or country total | a constant repeated on every skill row of that family or country |')
    a(f'| `mart_country_reach[listed_country_mentions]` | {f(cr.listed_country_mentions.sum())} | n/a | a posting that lists several countries is counted in each |')
    a('| every `*_share`, `demand_share`, `supply_share`, `gap_index` | n/a | n/a | rates: neither the sum nor the average of rows is a rate of the whole |')
    a('')
    a(f'The courses total has one more trap: count `course_key` in `stg_course` (one row per course, '
      f'{f(ncourse)}). `fact_course_skill` has {f(len(fcs))} rows because it repeats a course once per skill it teaches; '
      f'its distinct `course_key` count is {f(fcs.course_key.nunique())}, the courses that teach at least one tracked skill '
      f'(`[Published Courses Teaching a Skill]`).')
    a('')
    a('### 3.3 Denominators are in the names')
    a('')
    a('| Column or measure | Denominator | Value |')
    a('|---|---|---|')
    a(f'| `mart_skill_gap[demand_share]`, `[Demand Share]` | all current postings | {f(total)} |')
    a(f'| `mart_country_summary[share_of_all_jobs]`, `[Country Share of All Jobs]` | all current postings | {f(total)} |')
    a(f'| `mart_country_summary[share_of_placed_jobs]`, `[Country Share of Placed Jobs]` | postings placed in one country | {f(placed)} |')
    a(f'| `mart_family_summary[share_of_unfiltered_feed]`, `[Family Share of Feed]` | postings from unfiltered feeds | {f(feed)} |')
    a(f'| `mart_family_summary[share_of_himalayas_feed]`, `[Family Share of Himalayas Feed]` | the Himalayas unfiltered feed | {f(him)} |')
    a(f'| `mart_family_skill_gap[demand_share]`, `[Family Demand Share]` | the family\'s postings | `[Total Jobs]` in that family |')
    a(f'| `mart_skill_gap[supply_share]`, `[Supply Share]` | all courses | {f(ncourse)} |')
    a('')
    a(f'`jobs_all_sources` is the only family column that sums to the total ({f(total)}). `jobs_unfiltered_feed` ({f(feed)}) '
      f'is a subset, kept apart because the keyword sources would otherwise decide which family looks biggest. '
      f'`[Total Jobs]` is the one canonical total; the other denominators are named and never mixed in one visual.')
    a('')
    a('### 3.4 The gap index and its 0.005 floor')
    a('')
    floor = int((ms.supply_share < 0.005).sum()); zero = int((ms.courses == 0).sum())
    a(f'`gap_index = demand_share / max(supply_share, 0.005)`. The floor, `[Gap Floor]`, is 0.5% of the catalogue '
      f'({f(ncourse * 0.005)} courses). It does two things: a skill with no course would divide by zero, and a skill with '
      f'one or two courses would otherwise score an enormous index from a tiny supply. Below the floor, every skill is '
      f'treated as if {f(ncourse * 0.005)} courses taught it. On this run {floor} of {len(ms)} skills sit under the floor '
      f'({zero} have no course at all), so their index is demand share times {1 / 0.005:.0f} and the ranking among them follows demand alone. '
      f'The index is a ratio of shares, not a count of anything: it has no unit and cannot be added.')
    a('')
    a('Where the index is shown:')
    a('')
    a('| Page | Column | Measure |')
    a('|---|---|---|')
    a('| Market, gap analysis | `mart_skill_gap[gap_index]` | `[Gap Index]` |')
    a('| Role family pages | `mart_family_skill_gap[gap_index]` (the family\'s own demand share) | `[Family Gap Index]` |')
    a('| Country pages | `mart_country_skill_gap[gap_index]` (the country\'s own demand share) | `[Country Gap Index]` |')
    a('')
    a('A family or country page never averages the skill-level index. The three tables use different demand shares, so '
      'an average would mix denominators; each measure reads one mart row and returns blank when more than one skill or '
      'group is in context.')
    a('')
    a('**The three indexes are not comparable with each other.** The market index divides market demand by market supply. A family or country index divides that family\'s or country\'s OWN demand share by the SAME market-wide supply share (courses are not family or country specific). So a family index of 3.0 and a market index of 3.0 do not mean the same thing; compare skills inside one view, never across views. The floor (0.5% of courses) applies in all three. `[Gap Index Basis]` returns a text that says which one is in context.')
    a('')
    CC = country_coverage()
    a(f'**Country coverage.** `mart_country_skill_gap` holds only the {CC["COUNTRIES"]} countries with {CC["THRESHOLD"]} or more placed postings. Other countries (Egypt has {CC["EGYPT_JOBS"]}) have no skill rows, so skill measures are blank for them. `[Country Skill Threshold]` holds the {CC["THRESHOLD"]} and `[Country Skill Coverage]` says whether the selected country is inside it.')
    a('')
    a('**Course supply and filters.** Supply counts free and paid entries. For historical comparisons use [Supply Share] with the date and skill dimensions. For a provider comparison on the published date, select one skill and use mart_course_provider[provider] or dim_catalog[source]. Historical provider splits and filtered multi-skill totals return blank because no dated provider breakdown is published. The skill mart columns always describe all catalogs.')
    a('')
    a('**Which course figures are market-wide and which are per-course.** `stg_course` carries the providers on the publish switch only, so a figure counted from its rows is a published-row figure, not a market total: `[Published Courses Teaching a Skill]` (scoped by `dim_course[metadata_published] = 1`), `[Published Courses Teaching Nothing]`, and any visual that lists course titles from it. `dim_course` carries a row for every course key so the two facts resolve, with the attributes blanked and `metadata_published` = 0 where a provider may not publish them: filter that column before showing a title, or the list shows blank ones. The skill bridge spans all sources. Without provider filters, `[Course-Skill Links]`, `[Skill Course Count]`, `[Course Skill Matches]`, `[Supply Share]` and `[Catalogue Depth]` are market-wide. Path measures cover only publishable MIT listings. The market figures from the four provider aggregates (`mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`), which carry every source at provider and skill level only: `[Courses]`, `[Free Courses]`, `[Avg Hours]`, `[Median Hours Band]`, `[Certificate Share]`, `[Beginner Share]`, `[Courses In Skill Scope]`, `[Provider Share]`, `[Top Provider]`, `[Catalog Share]`, `[Top Catalog Share]`, `[Courses Updated Recently]`.')
    a('')
    a('**Posting-country mentions.** `mart_country_reach[listed_country_mentions]` counts a posting once for every country it lists. Only `single_jobs` adds up to a posting count (' + f"{HF['SINGLE']:,} of {HF['JOBS']:,}" + '). `single_jobs + listed_country_mentions` (' + f"{HF['SINGLE_PLUS_MENTIONS']:,}" + ') is not a posting count and no total may add them.')
    a('')
    a('### 3.5 Column types in the exports')
    a('')
    a('Typed once at export (`pipeline/warehouse/export_types.py`) and checked on the files: `skill_id` is a whole number everywhere; '
      '`run_date`, `collected_at` and `last_modified` are dates (`YYYY-MM-DD`; `last_modified` is the UTC calendar day); '
      '`duration_hours`, `rating`, `price_usd` and `popularity` are plain decimals with an empty cell for unknown; '
      '`language` is the two-letter code (`en-us` and `en` are both `en`). `stg_course[level]` is one scale and '
      '`level_raw` keeps the source label:')
    a('')
    a('| `level` | Source labels |')
    a('|---|---|')
    a('| Beginner | beginner, High School |')
    a('| Intermediate | intermediate, Undergraduate |')
    a('| Advanced | advanced, Graduate |')
    a('| Not stated | blank, Non-Credit |')
    a('')
    a('A label that lists several rungs ("beginner, intermediate") takes the lowest, where the course starts.')
    a('')
    return o


def bim_table_names():
    """The tables dashboard/model.bim holds, in the order the model lists them."""
    bim = json.loads((ROOT / 'dashboard' / 'model.bim').read_text(encoding='utf-8'))
    return [t['name'] for t in bim['model']['tables']]


PUBLISHED_TABLES = frozenset(p.stem for p in (ROOT / 'data' / 'published').glob('*.csv'))


def bim_counts():
    """(data tables, relationships, tables in all) from dashboard/model.bim, the file Power BI opens.

    The guide states these numbers in its first section and dashboard/measures-model.dax states them in its header. Both read
    this file, so they cannot disagree, and a build without the file stops here rather than falling back to a constant
    that only one of the two would use. reference/model_contract.json is not the truth for this: it lags the model.
    """
    path = ROOT / 'dashboard' / 'model.bim'
    if not path.exists():
        raise SystemExit(f'build_powerbi: {path} is missing. The guide states the model\'s table and relationship '
                         'counts and will not state a constant instead; build the model first (pipeline/model/build_bim.py).')
    model = _json.loads(path.read_text(encoding='utf-8-sig'))['model']
    tables = [t['name'] for t in model['tables']]
    data = [t for t in tables if t not in ('Date', 'Measures')]
    return len(data), len(model['relationships']), len(tables)


def dax_markdown():
    n = len(CORE)
    out = []
    a = out.append
    a('# DAX measures')
    a('')
    a('> Every measure in the report as DAX, in one query: run it once in DAX query view, update the model, '
      'and the whole library lands on a table named Measures.')
    a('')
    a('<!-- toc -->')
    a('**Contents**')
    a('')
    a('- [1. What this file is](#1-what-this-file-is)')
    a('- [2. Before you run it](#2-before-you-run-it)')
    a('- [3. Rules that keep totals honest](#3-rules-that-keep-totals-honest)')
    a('- [4. The query that builds every measure](#4-the-query-that-builds-every-measure)')
    a('- [5. The table named Measures](#5-the-table-named-measures)')
    a('- [6. Measure reference](#6-measure-reference)')
    a('- [7. Spot checks](#7-spot-checks)')
    a('- [8. If a measure comes back blank](#8-if-a-measure-comes-back-blank)')
    a('')
    a('<!-- /toc -->')
    a('')
    a('## 1. What this file is')
    a('')
    a('One list of measures, written once and used four times: this document, the paste-ready '
      '`dashboard/measures-model.dax`, the single-query `dashboard/Measures-query.dax` that defines every measure on the '
      'table `Measures` and returns one row per measure with its value, and the query in section 4. The list '
      'lives in `pipeline/model/measures_lib.py` '
      'and the document is generated from it, so a measure cannot drift between the file you read and the '
      'model you build.')
    a('')
    a(f'The main query holds the {n} measures that need only the {N_TABLES} published tables; {len(LOCAL_MEASURES)} more read job-level tables '
      'that are not in the published set and live in `dashboard/measures-local.dax` and the rows marked (local run) below. '
      'Putting them in the main query would make it fail on the missing tables, so they are kept out.')
    a('')
    main_folders = sorted({m[1] for m in MEASURES if m not in LOCAL_MEASURES})
    a(f'There are {n} measures in the main query, in the {len(main_folders)} display folders that follow the eight pages '
      'and the model; the tenth, time, belongs to the local set. Every one of them is defined on a single home table, '
      '`Measures`, and every one carries a format string, so a card never has to guess.')
    a('')
    a('No measure contains a literal figure except `[Gap Floor]`, the one stated parameter. Every other number comes from a column, from a '
      'threshold that the page states, or from another measure. That is what keeps the report honest when the '
      'pipeline reruns: nothing in the model is a number someone typed once.')
    a('')
    a('## 2. Before you run it')
    a('')
    a('### 2.1 The tables')
    a('')
    a('The library reads these tables. Load them first, with the query name in the middle column.')
    a('')
    a('| Table | What it holds | Published |')
    a('|---|---|---|')
    # Read from dashboard/model.bim, the file Power BI actually opens. Until 11 December 2026 this list was typed from
    # the contract, so it named stg_job and fact_job_skill, which are not in the model at all, and left out the nine
    # tables the model has grown since. A reader comparing the guide with the model saw two different models.
    a('| `Date` | the calendar, built in DAX below | built in the model (local run only) |')
    what_of = dict(TABLES)
    for name in bim_table_names():
        if name == 'Date':
            continue
        what = what_of.get(name, 'a table the model loads')
        pub = 'yes, in `data/published/`' if name in PUBLISHED_TABLES else 'built in the model (local run only)'
        a(f'| `{name}` | {what} | {pub} |')
    a('')
    a('### 2.2 Relationships')
    a('')
    _n_data, _n_rels, _n_all = bim_counts()
    a(f'The model has {_n_data} data tables and {_n_rels} relationships, plus the calculated `Date` table and `Measures`, to make {_n_all} tables in all. Every relationship joins a table whose key is unique '
      '(the "from" side) to the table that repeats it, so a filter flows one way and nothing is counted twice. '
      'The key uniqueness is checked on every run (`pipeline/warehouse/verify_model.py`, group "Keys").')
    a('')
    a('| From (unique key) | To | Cardinality | Cross filter |')
    a('|---|---|---|---|')
    from model_rels import RELS
    from model_rels import CALC_RELS
    for pa, pk, cb, ck, card in RELS + CALC_RELS:
        a(f'| `{pa}[{pk}]` | `{cb}[{ck}]` | {"One to one" if card == "1" else "One to many"} | {"Both" if card == "1" else "Single"} |')
    a('')
    a('`gate_results` and `pipeline_run` both relate to `dim_source`, and both carry `run_date`, so both relate to the Date '
      'table as well: a selected day shows that day\'s gates and that day\'s sources. `published_manifest` is the one table with no '
      'relationship: it is the publish record, one row per published file with the run date it declares, and the health cards '
      'compare it with the stored days. `mart_job_mix` relates to its two dimensions. `stg_job`, `fact_job_skill` '
      'and `job_country` are job level, never published, and not part of this model; the measures that read them are in the '
      'folders marked as local-run measures and return blank without them.')
    a('')
    a('### 2.3 The date table')
    a('')
    a('One date table serves the whole report. It is a calculated table, so it is rebuilt with the model and '
      'cannot drift from the facts, and it holds only days that every history table has a row for: the first day is the '
      'newest of the tables\' first days, the last is the newest stored run, one row each. A day stored only by the tables '
      'that existed at the time is not offered in the slicer, because it answers blank on every page that reads a table '
      'added later; the pages and the exports still hold those days. In a local run that loads `stg_job`, take the minimum and maximum over `stg_job[posted_at]` as well. One row per date, no gaps and no blank dates '
      'are the conditions Power BI checks before it will treat a table as a date table. The list of tables is generated from '
      'the history set, so a table added later moves the start forward by itself and the next run adds its own day: no '
      'reader can pick a date that returns an empty page.')
    a('')
    a('```dax')
    for line in date_table_dax().split('\n'):
        a(line)
    a('```')
    a('')
    a('Nine columns, and each one is used by a page:')
    a('')
    a('| Column | What it is | Why it earns its place |')
    a('|---|---|---|')
    a('| `Date` | the day, one row each | the column the table is marked on and related by |')
    a('| `Year` | the year number | the year comparison and the year to date figure |')
    a('| `Quarter` | the quarter number | the quarter view on the trend page |')
    a('| `Month` | the month number | sorts `Month Name`, and is the month comparison |')
    a('| `Month Name` | January, February | the label a monthly axis reads best in |')
    a('| `Month Year` | the first of the month, as a date | the label for a trend line: reads Dec 2026, sorts by itself |')
    a('| `Day Name` | Monday, Tuesday | the weekday profile of the posting flow |')
    a('| `Day of Week` | the weekday number, Monday as one | sorts `Day Name` |')
    a('| `Is Weekend` | true on Saturday and Sunday | the filter behind the weekend share |')
    a('')
    a('`Month Year` is a date rather than text on purpose. It holds the first of the month and is displayed '
      'with a custom format, so it reads "Dec 2026" on an axis and still sorts in calendar order across years. '
      'A text label would sort alphabetically, and fixing that with a sort key would mean a tenth column for '
      'no gain.')
    a('')
    a('**Set the format.** Select `Month Year`, then Column tools, Format, Custom, and enter `mmm yyyy`. '
      'Nothing else about the column changes.')
    a('')
    a('**Mark it.** Select the table, then Table tools, Mark as date table, and choose `Date`. Until it is '
      'marked, the time intelligence functions do not resolve against it and quietly fall back to the hidden '
      'auto date tables that Power BI adds per column.')
    a('')
    a('**Relate it.** `Date[Date]` one-to-many to `skill_daily[run_date]`, single direction (and, in a local run that loads `stg_job`, to '
      '`stg_job[posted_at]` as well). The column must be typed Date: a text date cannot be the many side of a date relationship. '
      'The sheet tab holds real dates, so no conversion is needed.')
    a('')
    a('**Sort the names.** Two settings, both in Column tools, Sort by column: `Month Name` sorts by `Month`, '
      'and `Day Name` sorts by `Day of Week`. Without them a chart puts April first and Friday first. '
      '`Month Year` needs no setting: it is a date, so it sorts itself.')
    a('')
    a('### 2.4 What is not published')
    a('')
    a('`stg_job` and `fact_job_skill` carry posting text and are excluded from the repository by the job APIs\' '
      'terms. Without a local run of `pipeline/ops/run.py`, every measure that reads them returns blank. That is a '
      'missing table, not a broken measure: the checks in section 7 tell the two apart.')
    a('')
    o2 = rules_markdown(); out.extend(o2)
    a('## 4. The query that builds every measure')
    a('')
    a('### 4.1 Run it once')
    a('')
    a('1. Open the report in Power BI Desktop and switch to **DAX query view** (View ribbon, or the DAX query '
      'view button next to the model view).')
    a('2. Paste the query from 3.2 into a new query and press **Run**. It returns one row: every measure, every '
      'value, in the current filter context.')
    a('3. Press **Update model**. Power BI writes every `DEFINE MEASURE` into the model, all of them on the '
      '`Measures` table, in one step.')
    a('4. Close the query without saving changes to the query text, and check the model view: the measures are '
      'there, grouped by folder.')
    a('')
    a('`DEFINE MEASURE` is what makes this a build step rather than a copy and paste: the query is both the '
      'definition and the evaluation, so what you see on screen is exactly what the model receives.')
    a('')
    a('### 4.2 The query')
    a('')
    a('```dax')
    for line in dax_query().split('\n'):
        a(line)
    a('```')
    a('')
    a('### 4.3 What you should see')
    a('')
    a('One row, one column per measure, in the order of section 6. A value or a blank in every cell. A blank '
      'means the current filter context has no rows for that measure, not that the measure is wrong: check it '
      'against the table it reads before you change anything.')
    a('')
    a('### 4.4 Without DAX query view')
    a('')
    a('If your build of Power BI Desktop has no DAX query view, you have two other routes to the same model:')
    a('')
    a('- **DAX Studio**: connect to the file, open *Advanced > Define Measures*, paste the `DEFINE MEASURE` '
      'lines without the `EVALUATE` block, and execute. DAX Studio writes them to the model.')
    a('- **By hand**: every line of `dashboard/measures-model.dax` is one complete measure, `Name = expression`. '
      'Paste one into the formula bar with the `Measures` table selected, press Enter, and repeat. Slower, '
      'and the only route that works in every version.')
    a('')
    a('## 5. The table named Measures')
    a('')
    a('### 5.1 Why a table, not just measures')
    a('')
    a('Measures have to live on a table, and putting all of them on one named table buys three things: one '
      'place to look in the model, a table a reader can filter and search by what a measure answers, and a '
      'stable home that survives a refresh and a rename.')
    a('')
    a('The catalogue below is that table. It holds the name, the page it belongs to, its format and the '
      'question it answers. The expression itself lives in the model, where Power BI keeps it.')
    a('')
    a('### 5.2 The query')
    a('')
    a('Run it in DAX query view, then **Update model**. Rename the resulting table `Measures` if Power BI '
      'names it `Table`; the measures from section 4 attach to it either way.')
    a('')
    a('```dax')
    for line in catalogue_query().split('\n'):
        a(line)
    a('```')
    a('')
    a('### 5.3 After it loads')
    a('')
    a('1. Rename the table to `Measures` and set the column widths so the four columns are readable.')
    a('2. Sort `Page` by a small sort table, or by a numeric prefix column, so the folders read in page order.')
    a('3. Hide the key column and set `Page` as the table\'s default group, so the model view groups by page.')
    a('4. Add a table visual of the catalogue on a hidden help page: a reader who asks "what does this number '
      'mean" gets the answer from the model itself.')
    a('')
    a('## 6. Measure reference')
    a('')
    a('Every measure, by folder. The purpose column is the same line the model carries, so the document and '
      'the model answer the same question in the same words.')
    a('')
    for folder in FOLDERS:
        rows = [m for m in MEASURES if m[1] == folder]
        if not rows:
            continue
        a(f'### {folder}')
        a('')
        a('| Measure | Format | What it answers |')
        a('|---|---|---|')
        for name, _f, purpose, fmt, _dax in rows:
            a(f'| `{name}`{" (local run)" if name in LOCAL else ""} | `{fmt or "text"}` | {purpose} |')
        a('')
    a('## 7. Spot checks')
    a('')
    a('Three short queries. Run them after section 4 and compare against the page the measure belongs to.')
    a('')
    a('### 7.1 The sample')
    a('')
    a('```dax')
    a('EVALUATE')
    a('ROW(')
    a('    "Postings", [Total Jobs],')
    a('    "Courses", [Courses],')
    a('    "Skills", [Skills Tracked],')
    a('    "Families", [Role Families],')
    a('    "Uncovered", [Uncovered Skills]')
    a(')')
    a('```')
    a('')
    a('These are the five cards on page 1. If postings come back blank, `stg_job` is missing; if courses come '
      'back blank, `stg_course` is.')
    a('')
    a('### 7.2 The gap')
    a('')
    a('```dax')
    a('EVALUATE')
    a('TOPN(')
    a('    10,')
    a('    FILTER(ALL(dim_skill[skill]), [Skill Job Count] >= 30),')
    a('    [Gap Index], DESC')
    a(')')
    a('```')
    a('')
    a('This is the ranked bar on page 5. It reads both bridge tables, so a blank here means a relationship is '
      'missing rather than a table.')
    a('')
    a('### 7.3 The pipeline')
    a('')
    a('```dax')
    a('EVALUATE')
    a('ROW(')
    a('    "Gates", [Gates Run],')
    a('    "Passed", [Gates Passed],')
    a('    "Sources", [Sources Reporting],')
    a('    "In error", [Sources In Error],')
    a('    "Freshness", [Freshness Flag]')
    a(')')
    a('```')
    a('')
    a('These are the five cards on page 7. They read only `gate_results` and `pipeline_run`, so they should '
      'return values even without the job tables: if they do not, the problem is the model, not the data.')
    a('')
    a('## 8. If a measure comes back blank')
    a('')
    a('| What you see | What it usually is | What to do |')
    a('|---|---|---|')
    a('| Posting measures blank, catalogue measures fine | `stg_job` or `fact_job_skill` not loaded | Run `pipeline/ops/run.py` locally and load the two files |')
    a('| One skill measure blank, its neighbours fine | A relationship missing on `fact_job_skill` or `fact_course_skill` | Check the relationships in 2.2 |')
    a('| Salary blank for one family | The sample is under the suppression threshold | Read the count column: blank is the rule working |')
    a('| `Skill Share Change` blank | No marked date table, or `skill_daily` not related to it | Build the date table in 2.3 |')
    a('| The time measures blank | The date table is not marked, or `posted_at` is text rather than a date | Mark the table, then set the column type |')
    a('| Country measures blank, the rest fine | A country mart is missing or `dim_country` is not related to it | Load the mart files and check the `country_iso2` relationships in 2.2 |')
    a('| `Dedup Check` is not zero | A duplicate key survived into the current postings | Read gate G12 in `gate_results`; the fault is in the load, not the measure |')
    a('| `Measures In Model` errors | The `Measures` table does not exist yet | Run the query in section 5 |')
    a('| A card shows a number with no format | The measure was created by hand and lost its format string | Re-apply the format from section 6 |')
    a('')
    a('---')
    a('')
    a('The DAX in this document is written against the column names the exports carry and checked with '
      'equivalent SQL against the warehouse. It has not been executed in Power BI Desktop, which was not '
      'available while the report was designed, so the first run in the product is the real test.')
    return '\n'.join(out) + '\n'


def write_measure_files():
    (DOCS_DIR / 'DAX-Measures.md').write_text(dax_markdown(), encoding='utf-8')
    # Read the shape from the model the build writes, so this header cannot describe a model that no longer exists.
    # reference/model_contract.json's model_tables/model_relationships lagged the four mart_course_* tables and the
    # five relationships that touch them, and model_rels.RELS + CALC_RELS left out model_rels.AGG_RELS. Falls back to
    # the old constants when dashboard/model.bim is not there yet, so a clean checkout still builds.
    _bim_path = ROOT / 'dashboard' / 'model.bim'
    _rels = None
    if _bim_path.exists():
        _bim = _json.loads(_bim_path.read_text(encoding='utf-8-sig'))['model']
        _data = [t['name'] for t in _bim['tables'] if t['name'] not in ('Date', 'Measures')]
        _published = [t for t in _data if t.startswith('dim_') or t.startswith('mart_course_')
                      or t in ('stg_course', 'published_manifest')]
        _rels = _bim['relationships']
        _n_tables, _n_pub = len(_data), len(_published)
        _n_hist, _n_rels = len(_data) - len(_published), len(_rels)
        _rel_lines = [f'//   {r["toTable"]}[{r["toColumn"]}] '
                      f'{"1-1" if r.get("fromCardinality") == "one" and r.get("toCardinality") == "one" else "1-*"} '
                      f'{r["fromTable"]}[{r["fromColumn"]}]' for r in _rels]
    if _rels is None:
        from model_rels import RELS, AGG_RELS, CALC_RELS
        _all = RELS + AGG_RELS + CALC_RELS
        _rel_lines = [f'//   {a}[{ak}] {"1-1" if c == "1" else "1-*"} {b_}[{bk}]' for a, ak, b_, bk, c in _all]
        _n_tables, _n_rels = N_TABLES, len(_all)
        _n_pub, _n_hist = N_TABLES - len(HISTORY_TABLES) - 2, len(HISTORY_TABLES) + 2
    lines = [f'// Model: import the {_n_tables} tables. {_n_pub} come from data/published/ (the dimensions, the course aggregates, stg_course and manifest.json as published_manifest); {_n_hist} come from data/history/ (skill_daily, pipeline_run and {_n_hist - 2} marts and facts), one block of rows per run date. stg_job, fact_job_skill, fact_daily_snapshot and job_country are posting-level, never published, and not in this model.',
             f'// Relationships ({_n_rels}, one side first; every one-side key is unique, checked by verify_model.py):']
    lines += _rel_lines
    lines += ['// The Date table is a calculated table: dashboard/date-table.dax. Mark it as the date table, then relate Date[Date] to the run_date column of every history table (skill_daily and the ones listed above).']
    (ROOT / 'dashboard' / 'date-table.dax').write_text(
        '// Calculated table. New table, paste, then Table tools > Mark as date table > Date.\n'
        '// The first day is the newest first day among the tables the model relates, course_day included: pages 1 and 4\n'
        '// read the course tables, those are rebuilt per day from the run\'s own raw snapshot, and course_day holds the\n'
        '// days that rebuild covers. So the slicer starts on the first day every page can answer, and a day it cannot\n'
        '// answer is not offered rather than returning nothing.\n'
        + date_table_dax() + '\n', encoding='utf-8')
    lines += ['// pipeline_run[run_date] is related to the date table like every other history table: one block of rows per run date.',
             '// NEVER SUM: mart_skill_gap[jobs, courses], mart_family_skill_gap[jobs, courses], mart_country_skill_gap[jobs, courses],',
             '//   denominator_jobs, denominator_courses, family_jobs, country_jobs, any *_share or gap_index. Use [Total Jobs] and [Courses].',
             f'// This file holds the measures that need only the {_n_pub} published tables. The job-level ones are in measures-local.dax.',
             '// A measure that reads a history table is pinned to [Run Date] (the selected date, or the newest stored run), so a page with no date filter shows one day, not every stored day.',
             '// Every measure lives on the table Measures. Generated from pipeline/model/measures_lib.py.',
             '']
    def body(ms):
        out = []; folder = None
        for name, f, purpose, fmt, dax in sorted(ms, key=lambda m: FOLDERS.index(m[1])):
            if f != folder:
                out.append(f'// ---- {f}'); folder = f
            out.append(f'// {purpose}'); out.append(f'{name} = {PINNED.get(name, dax)}')
        return out
    lines[2:2] = []
    (ROOT / 'dashboard' / 'measures-model.dax').write_text('\n'.join(lines + body(CORE)) + '\n', encoding='utf-8')
    local = ['// LOCAL-RUN MEASURES. These read stg_job or fact_job_skill (or measures built on them), which are posting-level, never published and not in this model.',
             '// Add them only after loading those tables from a local run of pipeline/ops/run.py. Run measures-model.dax first: these use [Total Jobs] and the core measures.',
             '// Job Rows must equal Total Jobs; the difference is the check that the two sources agree.', ''] + body(LOCAL_MEASURES)
    (ROOT / 'dashboard' / 'measures-local.dax').write_text('\n'.join(local) + '\n', encoding='utf-8')
    return len(CORE), len(LOCAL_MEASURES)

def country_coverage():
    """The country-coverage facts the rules section quotes, from the country marts."""
    placed = int(ccov.loc[ccov.country_method != 'unresolved', 'jobs'].sum())
    countries = int(csg.country.nunique())
    egypt = int(ccov.loc[ccov.country == 'Egypt', 'jobs'].sum()) if 'country' in ccov.columns else 0
    return {'COUNTRIES': countries, 'THRESHOLD': 30, 'EGYPT_JOBS': egypt, 'PLACED': placed}


def write_measures_query():
    """dashboard/Measures-query.dax: every core measure defined once on the table Measures, evaluated once."""
    import measures_lib as L
    from model_rels import RELS, CALC_RELS

    def q(v):
        return '"' + str(v).replace('"', '""') + '"'

    order = sorted(L.CORE, key=lambda m: (FOLDERS.index(m[1]), m[0]))
    text_names = {m[0] for m in L.CORE if m[3] == ''}
    n = len(order)
    out = [
        '// The Measures table, as one query. Paste the whole file into the DAX query view (or DAX Studio) and run it.',
        f'// It defines all {n} measures once, on the table Measures, creates that table as a calculated table that lists',
        '// every measure with its folder and format, and returns one row per measure with its value: numbers in',
        '// [Number value], text measures in [Text value]. No measure is defined twice and none is evaluated twice.',
        '//',
        '// The same table is already in dashboard/model.bim. If your version of Power BI refuses a measure that sits',
        '// on a table defined in the same query, paste the MEASURE lines into the model instead: they are identical.',
        '//',
        f'// Import the {N_TABLES} tables first. Relationships (one side first):',
    ]
    out += [f'//   {a}[{ak}] {"1-1" if c == "1" else "1-*"} {b_}[{bk}]' for a, ak, b_, bk, c in RELS + CALC_RELS]
    out += ['// Mark Date as the date table. Measures that read a history table are pinned to [Run Date].', '', 'DEFINE']

    cat = ', '.join('{' + ', '.join(q(x) for x in (name, folder, fmt, purpose)) + '}'
                    for name, folder, purpose, fmt, _dax in order)
    out.append('    TABLE Measures =')
    out.append('        DATATABLE(')
    out.append('            "Measure", STRING,')
    out.append('            "Folder", STRING,')
    out.append('            "Format", STRING,')
    out.append('            "Purpose", STRING,')
    out.append('            {' + cat + '}')
    out.append('        )')
    out.append('')
    for name, folder, purpose, fmt, dax in order:
        out.append(f'    // {folder} | {fmt or "text"} | {purpose}')
        out.append(f'    MEASURE Measures[{name}] = {PINNED.get(name, dax)}')
    out.append('')
    out.append('EVALUATE')
    out.append('UNION(')
    rows = []
    for name, folder, purpose, fmt, dax in order:
        if name in text_names:
            rows.append(f'    ROW("Measure", {q(name)}, "Number value", BLANK(), "Text value", [{name}])')
        else:
            rows.append(f'    ROW("Measure", {q(name)}, "Number value", [{name}], "Text value", BLANK())')
    out.append((',' + chr(10)).join(rows))
    out.append(')')
    path = ROOT / 'dashboard' / 'Measures-query.dax'
    path.write_text('\n'.join(out) + '\n', encoding='utf-8')
    return n, len(text_names)


if __name__ == '__main__':
    print('pages:', ', '.join(build_pages()))
    force = '--force' in sys.argv
    print('measures:', write_measure_files())
    print('measures query:', write_measures_query())
    build_doc('Power-BI-Dashboard.md', 'Power-BI-Dashboard.pdf', 'Build guide', K.ACCENT, 'powerbi',
              force, LANDSCAPE_CSS)
    build_doc('DAX-Measures.md', 'DAX-Measures.pdf', 'Measure library', K.PURPLE, 'dax', force, DAX_CSS)
    # the design pages and guides: same builder, so every PDF in docs/pdf is regenerated by a committed script
    build_doc('Dashboard-Page-Spec.md', 'Dashboard-Page-Spec.pdf', '', K.ACCENT, 'spec')
    build_doc('Model-Slicers.md', 'Model-Slicers.pdf', 'Slicer map', K.ACCENT, 'slicers')
    build_doc('Page1-Build-Steps.md', 'Page1-Build-Steps.pdf', 'Page 1 build steps', K.ACCENT, 'page1steps')
    build_doc('Page1-Numbers.md', 'Page1-Numbers.pdf', 'Page 1 numbers', K.ACCENT, 'page1numbers')
    build_doc('Power-BI-Sheet-Load.md', 'Power-BI-Sheet-Load.pdf', 'Sheet load', K.ACCENT, 'sheetload')
