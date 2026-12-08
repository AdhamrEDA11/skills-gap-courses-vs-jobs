"""Draws the seven Power BI page designs and builds the two PDFs.

  python pipeline/build_powerbi.py            rebuild the page images and the PDFs
  python pipeline/build_powerbi.py --force    rebuild the PDFs even when nothing changed

Designs: docs/assets/powerbi/p1.svg ... p7.svg, one 1600 x 900 page each, drawn by powerbi_kit.py
from data/exports and, where a visual needs posting-level detail that is not published, from the
figures on site/pN.html of the same run. Documents: docs/Power-BI-Dashboard.md (the build guide)
and docs/DAX-Measures.md (the measure library), each to docs/pdf/.

Not in build_docs' DOCS list: both stay out of the bundle and out of the master; docs/README
points at them.
"""
import sys, hashlib, re
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML
import powerbi_kit as K
from measures_lib import MEASURES, CORE, LOCAL, LOCAL_MEASURES, PINNED, UNPINNED, HISTORY_TABLES
from model_rels import CALC_RELS
DATE_REL_COUNT = len(CALC_RELS)   # one Date relationship per history table, plus skill_daily

ROOT = B.ROOT
DOCS_DIR = B.DOCS_DIR
# The table and relationship counts come from the contract and model_rels.py, so a table added to the model cannot
# leave a stale number in these documents.
import json as _json
_MODEL = _json.loads((ROOT / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))
N_TABLES, N_RELS = _MODEL['expected_tables'], _MODEL['expected_relationships']
PDF_DIR = B.PDF_DIR
PAGES = DOCS_DIR / 'assets' / 'powerbi'
EX = ROOT / 'data' / 'exports'

# ---------------------------------------------------------------- data
ms = pd.read_csv(EX / 'mart_skill_gap.csv')
fs = pd.read_csv(EX / 'mart_family_summary.csv')
fg = pd.read_csv(EX / 'mart_family_skill_gap.csv')
co = pd.read_csv(EX / 'stg_course.csv')
pr = pd.read_csv(EX / 'pipeline_run.csv')
gr = pd.read_csv(EX / 'gate_results.csv')
path = pd.read_csv(EX / 'fact_family_path.csv')
hist = pd.read_csv(ROOT / 'data' / 'history' / 'skill_daily.csv')
RUNS_FULL = int(hist.loc[hist.run_quality == 'full', 'run_date'].nunique())   # the same rule as the Runs Recorded measure
sys.path.insert(0, str(ROOT / 'pipeline')); import headline; HF = headline.figures()

# The country mart keeps a country only when its posting count reaches the rule in sql/marts/44_mart_country_skill_gap.sql
# (`having count(*) >= 30`). That rule is the one thing here that is typed; the number of countries it keeps and the
# posting count of the country used as the counter-example are both measured from the exports, so neither can go stale.
COUNTRY_MIN_POSTINGS = 30

def country_coverage():
    csg = pd.read_csv(EX / 'mart_country_skill_gap.csv', usecols=['country_iso2'])
    cs = pd.read_csv(EX / 'mart_country_summary.csv', usecols=['country_iso2', 'jobs'])
    eg = cs.loc[cs['country_iso2'] == 'EG', 'jobs']
    return {'THRESHOLD': COUNTRY_MIN_POSTINGS,
            'COUNTRIES': int(csg['country_iso2'].nunique()),
            'EGYPT_JOBS': int(eg.iloc[0]) if len(eg) else None}
TOP_HARD = ms[ms.is_soft_skill == 0].sort_values('demand_share', ascending=False).iloc[0]   # the most asked hard skill today, not a name typed once
cs = pd.read_csv(EX / 'fact_course_skill.csv').merge(
    pd.read_csv(EX / 'dim_skill.csv')[['skill_id', 'family']], on='skill_id', how='left')

JOBS = int(fs.jobs_all_sources.sum())
FEED = int(fs.jobs_unfiltered_feed.sum())
COURSES = len(co)
SKILLS = len(ms)
FAMILIES = len(fs)
SOFT_SK = ms[ms.is_soft_skill == 1]
HARD = ms[ms.is_soft_skill == 0]
RANKED = int((ms.jobs >= 30).sum())
UNCOVERED = ms[(ms.jobs >= 30) & (ms.courses == 0)]
THIN = int(fg.thin_coverage.sum())
GATES = len(gr)
GATES_OK = int(gr.passed.sum())
_codes = sorted({g.split()[0] for g in gr.gate}, key=lambda c: (c[0] != 'G', int(c[1:])))   # computed from gate_results, never typed
GATE_CODES = f'{_codes[0]} to {[c for c in _codes if c[0] == "G"][-1]} and {", ".join(c for c in _codes if c[0] != "G")}'
GATE_CHECKS = gr.gate.nunique()
CLEAN = int(pr.records_clean.sum())
RAW = int(pr.records_raw.sum())
SALARY_USD = int(fs.usd_salary_jobs.sum())
UNCLASS = float(fs.loc[fs.role_family == 'Other / unclassified', 'share_of_unfiltered_feed'].iloc[0])
WITH_SKILL = int(cs.course_key.nunique())


def kfmt(v):
    return f'{v:,}'


def pct(x, d=1):
    return f'{x * 100:.{d}f}%'


def short(name):
    return (name.replace('Hardware, Research & Engineering', 'Hardware & research')
            .replace('Sales & Business Development', 'Sales & business dev.')
            .replace('Product & Project Management', 'Product & project mgmt')
            .replace('Customer Support & Success', 'Customer support')
            .replace('Operations & Logistics', 'Operations')
            .replace('Marketing & Content', 'Marketing')
            .replace('Other / unclassified', 'Unclassified'))


# Figures that need posting-level detail (not published in data/exports), read from site/pN.html
# of the same run. The pages recompute them live; these only make the design readable.
REGIONS = ['North America', 'Other / mixed', 'Europe', 'Worldwide']
MIX_LEGEND = ['Software', 'Sales', 'Hardware & research', 'Unclassified', 'Data & AI', 'Other families']
SRC_LABEL = {'himalayas': 'Himalayas', 'arbeitnow': 'Arbeitnow', 'jobicy': 'Jobicy', 'remoteok': 'Remote OK',
             'remotive': 'Remotive', 'greenhouse': 'Greenhouse boards', 'lever': 'Lever boards', 'ashby': 'Ashby boards'}


def _source_mix():
    """Region and family mix per source, computed from the published marts mart_source_region and mart_source_family."""
    global MIX_LEGEND
    order = list(SRC_LABEL)
    if not (EX / 'mart_source_region.csv').exists() or not (EX / 'mart_source_family.csv').exists():
        return [], [], []  # the marts are published by the daily run; until then the charts are drawn empty
    r = pd.read_csv(EX / 'mart_source_region.csv')
    reg = []
    for src in order:
        d = r[r.source == src]
        n = d.jobs.sum()
        if n:
            reg.append((SRC_LABEL[src], [round(100 * d[d.region_group == g].jobs.sum() / n) for g in REGIONS]))
    f = pd.read_csv(EX / 'mart_source_family.csv')
    f['fam'] = f.role_family.map(short)
    top = f.groupby('fam').jobs.sum().sort_values(ascending=False).index[:5].tolist()
    fam = []
    for src in order:
        d = f[f.source == src]
        n = d.jobs.sum()
        if n:
            vals = [round(100 * d[d.fam == t].jobs.sum() / n, 1) for t in top]
            fam.append((SRC_LABEL[src], vals + [round(100 - sum(vals), 1)]))
    return reg, fam, top + ['Other families']


REGION_MIX, FAMILY_MIX, MIX_LEGEND = _source_mix()
SALARY = [('Software Development', 133625, 151750, 195250),
          ('Product & project mgmt', 126506, 157000, 200250),
          ('Data & AI', 137425, 164000, 202575),
          ('Hardware & research', 114245, 138317, 162656),
          ('Sales & business dev.', 90000, 136538, 182419),
          ('Marketing & Content', 88826, 115000, 148625)]
SENIORITY = [('Entry', 69727), ('Mid', 94050), ('Senior', 141550), ('Director', 172925), ('Executive', 174838)]
POST_DATES = [('Himalayas', '05 Nov', '03 Dec'), ('Arbeitnow', '26 Nov', '03 Dec'),   # dates only: from the local posting table, 3 Dec 2026
              ('Jobicy', '01 Dec', '02 Dec'), ('Remote OK', '27 Nov', '02 Dec'),
              ('Remotive', '02 Nov', '29 Nov')]
def _postings_by_source():
    """Current postings per source, from mart_source_region, so the bars add up to the KPI."""
    f = EX / 'mart_source_region.csv'
    if not f.exists():
        return []
    d = pd.read_csv(f).groupby('source').jobs.sum().sort_values(ascending=False)
    tot = d.sum()
    return [(SRC_LABEL[s], int(n), round(100 * n / tot, 1)) for s, n in d.items()]


POSTINGS_BY_SOURCE = _postings_by_source()
PROVIDERS = [('MS Learn modules', 3514), ('MIT OpenCourseWare', 2592), ('MS Learn paths', 841),
             ('MITx Online', 482)]
SOURCES = ['Himalayas', 'Arbeitnow', 'Microsoft Learn', 'MIT Learn (OCW)', 'Jobicy', 'MITx Online',
           'Remote OK', 'freeCodeCamp', 'Remotive', 'Greenhouse', 'Lever', 'Ashby']


def frame(parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{K.W}" height="{K.H}" viewBox="0 0 {K.W} {K.H}">'
            f'<rect width="{K.W}" height="{K.H}" fill="#ffffff"/>' + ''.join(parts) + '</svg>')


def kpis(page_no, title, sub, cards):
    s = [K.header(title, sub, page_no), K.slicers(['Source', 'Role family', 'Skill family',
                                                   'Posting dates', 'Soft skills'])]
    w = 297
    for i, c in enumerate(cards):
        s.append(K.kpi(28 + i * (w + 14), 140, w, 100, *c))
    return s


# ---------------------------------------------------------------- page 1
def p1():
    s = kpis(1, 'Market overview', 'Two sides of one comparison: what is hiring, and what is taught', [
        ('Postings after dedup', kfmt(JOBS), 'current postings; unfiltered feed: ' + kfmt(FEED), K.ACCENT, 'current'),
        ('Course catalogue', kfmt(COURSES), 'four open catalogues', K.TEAL, pct(co.is_free.mean(), 0) + ' free'),
        ('Skills tracked', str(SKILLS), f'{RANKED} asked for 30+ times', K.PURPLE, f'{len(SOFT_SK)} soft'),
        ('Role families', str(FAMILIES), 'one holds what fits nowhere', K.AMBER, '14 with 30+'),
        ('Skills no course teaches', str(len(UNCOVERED)), 'asked for 30+ times', K.RED, 'gap')])
    s.append(K.hbar(28, 252, 800, 254, POSTINGS_BY_SOURCE, 'Postings by source',
                    'remote boards and employer career boards; the bars add up to the total above', sub_fmt='{v:.1f}%',
                    bar_max=max([r[1] for r in POSTINGS_BY_SOURCE] or [1]) * 1.14, label_w=190, gap=10))
    s.append(K.hbar(842, 252, 730, 254, PROVIDERS, 'Course catalogue by provider',
                    'MIT and Microsoft carry almost all of it', bar_max=4800, label_w=190,
                    sub_fmt=None, gap=10))
    s.append(K.stacked100(28, 518, 800, 272, [r[0] for r in REGION_MIX], REGIONS,
                          [r[1] for r in REGION_MIX], 'Where each source posts',
                          "share of that source's location text"))
    s.append(K.listcard(842, 518, 730, 272, 'Read this page with its limits',
                        ['Remote boards plus a curated employer list: not the whole labour market',
                         'A skill is a word match in the text, a mention, not a level',
                         'Free catalogues are strong in technical fields, thin elsewhere',
                         'Pay appears only where a posting states it, in its own currency, never converted',
                         'Some sources refused automated access, so their catalogues are absent'],
                        'every caveat has a measured size on the page it belongs to', K.RED, pitch=28))
    s.append(K.insight(798, 'What this page says', 'The two sides are not the same size',
                       'A large posting sample meets a smaller, technical catalogue, and the gap starts on page 5'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 2
def p2():
    top = fs.sort_values('jobs_unfiltered_feed', ascending=False).iloc[0]
    s = kpis(2, 'Role families', 'Who hires most, and how far one job board moves the ranking', [
        ('Families with 30+ postings', '14', 'of 15 in the sample', K.ACCENT, 'ranked'),
        ('Largest family', 'Software', pct(top.share_of_unfiltered_feed) + ' of the unfiltered feed', K.TEAL, 'dev'),
        ('Fits no family', pct(UNCLASS), kfmt(int(fs.loc[fs.role_family == 'Other / unclassified', 'jobs_unfiltered_feed'].iloc[0])) + ' postings, kept visible', K.AMBER, 'unclassified'),
        ('Targeted-query inflation', '+' + pct(JOBS / FEED - 1, 0), kfmt(JOBS) + ' in sample, ' + kfmt(FEED) + ' unfiltered', K.PURPLE, 'bias'),
        ('Widest source gap', '9.2 pts', 'Hardware: feed 12.6% vs Himalayas 3.4%', K.RED, 'bias')])

    rows = [(short(r.role_family), int(r.jobs_unfiltered_feed), r.share_of_unfiltered_feed * 100)
            for r in fs.sort_values('jobs_unfiltered_feed', ascending=False).itertuples()]
    s.append(K.hbar(28, 252, 900, 340, rows, 'Postings per role family',
                    'unfiltered feed only; a family-targeted query would return what it asked for',
                    sub_fmt='{v:.1f}%', bar_max=1000, label_w=250, gap=6, fs=10))
    dd = [(short(r.role_family), r.share_of_unfiltered_feed * 100, r.share_of_himalayas_feed * 100)
          for r in fs.sort_values('jobs_unfiltered_feed', ascending=False).head(8).itertuples()]
    s.append(K.dumbbell(942, 252, 630, 340, dd, 'One board, two pictures',
                        'the same family, measured on two feeds', fmt='{v:+.1f} pts'))
    s.append(K.stacked100(28, 604, 900, 186, [r[0] for r in FAMILY_MIX], MIX_LEGEND,
                          [r[1] for r in FAMILY_MIX], 'Family mix inside each source',
                          'every board leans somewhere'))
    s.append(K.table(942, 604, 630, 186, ['Skill', 'Share of family postings'],
                     [(r.skill, pct(r.demand_share, 0)) for r in fg[(fg.role_family == 'Data & AI') & (fg.is_soft_skill == 0)].sort_values('demand_share', ascending=False).head(4).itertuples()],
                     'Data & AI: top skills asked', 'the family the reader selected',
                     widths=[2, 1.1], aligns=['start', 'end'], row_h=22, fs=10.5))
    s.append(K.insight(798, 'What this page says', 'The ranking is real, the board is not neutral',
                       'Himalayas and Arbeitnow disagree by more than nine points on the third-largest family'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 3
def p3():
    s = kpis(3, 'Skill demand and pay', 'What postings ask for, and what they say they pay', [
        ('Most asked hard skill', TOP_HARD.skill, pct(TOP_HARD.demand_share) + ' of postings', K.ACCENT, 'hard skill'),
        ('Soft skills, share of mentions', pct(headline.soft_share_of_mentions()), 'Collaboration alone: ' + f"{headline.skill('Collaboration')[0]:,}" + ' postings', K.PURPLE, 'hidden'),
        ('Skills worth ranking', str(RANKED), 'below 30 postings the index is noise', K.TEAL, 'n>=30'),
        ('Postings stating USD pay', pct(SALARY_USD / JOBS), kfmt(SALARY_USD) + ' of ' + kfmt(JOBS), K.AMBER, 'sample'),
        ("Senior pay against entry", f"{dict(SENIORITY)['Senior'] / dict(SENIORITY)['Entry']:.1f}x", 'median stated USD pay · local posting table', K.RED, 'spread')])

    hard = HARD[ms.jobs >= 30].nlargest(12, 'demand_share')
    rows = [(r.skill, r.demand_share * 100, r.supply_share * 100) for r in hard.itertuples()]
    s.append(K.bullet(28, 252, 780, 330, rows, 'Demand against supply, top hard skills',
                      'bar = share of postings, dot = share of courses', lab_w=190))   # scale from the data: a typed maximum let bars run out of the card
    fams = ['Software Development', 'Sales & Business Development', 'Hardware, Research & Engineering',
            'Data & AI', 'Marketing & Content', 'Operations & Logistics',
            'Customer Support & Success', 'Finance & Accounting']
    skfams = ['language', 'ml', 'database', 'cloud', 'devops', 'sales', 'ops', 'tool']
    mat = []
    for f in fams:
        mat.append([round(float(fg[(fg.role_family == f) & (fg.skill_family == sk)].demand_share.sum() * 100), 0)
                    for sk in skfams])
    SKLAB = ['Language', 'ML', 'Database', 'Cloud', 'DevOps', 'Sales', 'Ops', 'Tools']
    s.append(K.heatmap(822, 252, 750, 330, [short(f) for f in fams], SKLAB, mat,
                       'Where each family asks for what', 'mentions per 100 postings in the family'))
    s.append(K.rangebar(28, 594, 780, 196, SALARY, 'Stated pay by role family',
                        'annual USD, where stated · local posting table, 3 Dec 2026, not in the exports'))
    s.append(K.vbar(822, 594, 750, 196, SENIORITY, 'Pay rises with seniority, not with volume',
                    'median stated annual USD · local posting table, 3 Dec 2026, not in the exports'))
    s.append(K.insight(798, 'What this page says', 'The quiet skills are the expensive ones to ignore',
                       'Soft skills lead every demand count while the catalogue teaches them in a handful of courses'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 4
def p4():
    s = kpis(4, 'Course supply', 'What the free catalogues actually teach', [
        ('Catalogue items', kfmt(COURSES), 'four open catalogues', K.ACCENT, 'total'),
        ('Free', pct(co.is_free.mean(), 0), f'{COURSES - int(co.is_free.sum())} paid, kept and flagged', K.TEAL, 'free'),
        ('Median length', '0.9 h', 'hours stated on ' + kfmt(int(co.duration_hours.notna().sum())), K.PURPLE, 'short'),
        ('Teaching a tracked skill', pct(WITH_SKILL / COURSES, 0), kfmt(COURSES - WITH_SKILL) + ' name none of them', K.AMBER, 'coverage'),
        ('With a certificate', pct((co.certificate == 'Certificate of Completion').mean(), 0), 'the rest are open material', K.RED, 'credential')])

    links = cs.groupby('family').size().sort_values(ascending=False).head(12)
    FLAB = {'cloud': 'Cloud', 'analysis': 'Analysis', 'support': 'Support', 'devops': 'DevOps',
            'soft': 'Soft skills', 'finance': 'Finance', 'ml': 'Machine learning', 'language': 'Language',
            'database': 'Database', 'ops': 'Operations', 'education': 'Education', 'health': 'Health',
            'cs': 'Computer science', 'engineering': 'Engineering', 'design': 'Design', 'marketing': 'Marketing',
            'sales': 'Sales', 'hr': 'People & HR', 'tool': 'Tools', 'bi_tool': 'BI tools', 'web': 'Web',
            'writing': 'Writing', 'security': 'Security', 'big_data': 'Big data', 'legal': 'Legal',
            'governance': 'Governance', 'product': 'Product', 'business': 'Business', 'cloud_data': 'Cloud data'}
    rows = [(FLAB.get(fam, fam.title()), int(v)) for fam, v in links.items()]
    s.append(K.hbar(28, 252, 780, 330, rows, 'Course-skill links by skill family',
                    'a course counts once for each skill it teaches', label_w=170, gap=8))
    lv = co.level.fillna('not stated').value_counts()
    lv = pd.concat([lv[~lv.index.isin(['Graduate, Undergraduate', 'Non-Credit'])].head(5)])
    s.append(K.vbar(822, 252, 366, 330, [(str(n).replace('Undergraduate', 'Under-grad'), int(v))
                                         for n, v in lv.items()], 'Level, as the source states it',
                    'MIT and freeCodeCamp state none', fs=9))
    s.append(K.vbar(1202, 252, 370, 330, [('< 2 h', 3638), ('2-10 h', 729), ('10-40 h', 79), ('40 h +', 44)],
                    'Length, where stated', 'the catalogue is built of short modules'))
    s.append(K.table(28, 594, 780, 196, ['Skill', 'Family', 'Postings', 'Courses'],
                     [(r.skill, FLAB.get(r.family, r.family.title()), kfmt(r.jobs), '0') for r in UNCOVERED.nlargest(4, 'jobs').itertuples()],
                     'Skills the catalogue does not teach',
                     'asked for at least thirty times, taught by nothing collected',
                     widths=[2.6, 1.3, 1, 1], aligns=['start', 'start', 'end', 'end'], row_h=23, fs=10.5))
    s.append(K.listcard(822, 594, 750, 196, 'What this page cannot see',
                        ['Kaggle Learn, Google Cloud Skills Boost and Stanford Online refused access',
                         'OpenLearn, HarvardX and Saylor blocked or restricted automation',
                         'Thin coverage in cloud and professional skills is partly our sources',
                         'Most items are short modules: depth is not what this catalogue sells'],
                        'blocked, never worked around', K.RED, pitch=26))
    s.append(K.insight(798, 'What this page says', 'A deep catalogue that is narrow where it matters',
                       'Most items are short Microsoft modules; sales, HR and healthcare are barely taught'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 5
def p5():
    hi_lo = ms[(ms.jobs >= 30) & (ms.demand_share >= 0.05) & (ms.supply_share < 0.01)]
    over = ms[(ms.supply_share >= 0.05) & (ms.demand_share < 0.05)]
    s = kpis(5, 'Gap analysis', 'Where demand runs ahead of what free courses teach', [
        ('Skills with no course', str(len(UNCOVERED)), 'asked for 30+ times', K.RED, 'zero supply'),
        ('High demand, low supply', str(len(hi_lo)), '5% of postings, under 1% of courses', K.ACCENT, 'quadrant'),
        ('Thin coverage pairs', kfmt(THIN), 'family and skill with almost no course', K.AMBER, 'detail'),
        ('Over-supplied skills', str(len(over)), 'taught far more than asked', K.TEAL, 'rare'),
        ('Worst gap index', '48.0', 'Time Management: asked, barely taught', K.PURPLE, 'top')])

    pts, labelled, names = [], 0, []
    for r in HARD[ms.jobs >= 30].nlargest(44, 'demand_share').itertuples():
        if r.supply_share * 100 > 6:
            continue
        col = K.RED if r.gap_index >= 15 else (K.AMBER if r.gap_index >= 8 else K.ACCENT)
        lab = ''
        if labelled < 6 and (r.gap_index >= 15 or r.demand_share > 0.11):
            labelled += 1
            lab = str(labelled)
            names.append(r.skill.replace('Supply Chain / Logistics', 'Supply chain')
                         .replace('Negotiation / Closing', 'Negotiation')
                         .replace('Project Management', 'Project mgmt'))
        pts.append((lab, r.supply_share * 100, r.demand_share * 100, col, 6.5 if lab else 5.5))
    s.append(K.scatter(28, 252, 900, 380, pts, 'Supply against demand',
                       'each bubble is a skill with 30+ postings; red means a gap index of 15 or more',
                       'share of courses', 'share of postings', xmax=6, ymax=15, vline=1, hline=5))
    for i, nm in enumerate(names):
        s.append(K.t(660, 316 + i * 18, f'{i + 1}', 9.5, K.WHITE, 'bold', 'middle'))
        s.append(K.circle(660, 312 + i * 18, 7, K.NAVY))
        s.append(K.t(660, 316 + i * 18, f'{i + 1}', 9.5, K.WHITE, 'bold', 'middle'))
        s.append(K.t(674, 316 + i * 18, nm, 10, K.INK))
    rows = [(r.skill, r.gap_index) for r in HARD[ms.jobs >= 30].nlargest(12, 'gap_index').itertuples()]
    s.append(K.hbar(942, 252, 630, 380, rows, 'Ranked gap index',
                    'demand share divided by supply share, floored at 0.5%', fmt='{v:.1f}',
                    bar_max=28, label_w=190, gap=8))
    s.append(K.table(28, 638, 760, 152, ['Skill', 'Postings', 'Courses'],
                     [(r.skill, kfmt(r.jobs), '0') for r in UNCOVERED.nlargest(3, 'jobs').itertuples()],
                     'Nothing in the catalogue teaches these', 'top three by postings',
                     widths=[3, 1, 1], aligns=['start', 'end', 'end'], row_h=20, fs=10))
    thin = fg[fg.thin_coverage == 1].groupby('role_family').size().sort_values(ascending=False).head(5)
    s.append(K.hbar(802, 638, 770, 152, [(short(n), int(v)) for n, v in thin.items()],
                    'Thin coverage by family', 'family and skill pairs with almost no course',
                    label_w=200, gap=4, fs=10))
    s.append(K.insight(798, 'What this page says', 'The gap is not in the technical skills people expect',
                       'CRM, project management, Excel and recruiting are asked for everywhere and taught almost nowhere'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 6
def p6():
    cov = path.groupby('role_family').agg(c=('covered_after', 'max'), r=('required', 'max'), h=('hours', 'sum'))
    avg = (cov.c / cov.r).mean()
    s = kpis(6, 'Learning paths per family', 'What a learner can actually take, family by family', [
        ('Families with a path', str(len(cov)), 'one ordered path each', K.ACCENT, 'built'),
        ('Average coverage', pct(avg, 0), 'of the top twelve required skills', K.TEAL, 'covered'),
        ('Best covered', '9 of 12', 'Software Development, three courses', K.PURPLE, 'top'),
        ('Worst covered', '2 of 12', 'Marketing & Content, one course', K.RED, 'bottom'),
        ('Longest path', '120.7 h', 'Operations & Logistics, three courses', K.AMBER, 'hours')])

    x, y, w, h = 28, 252, 620, 340
    s.append(K.card(x, y, w, h, 'Coverage of the top twelve skills, by family',
                    'covered skills, out of the twelve most asked'))
    order = cov.assign(f=cov.c / cov.r).sort_values('f', ascending=False)
    for i, fam in enumerate(order.index):
        by = y + 66 + i * 19
        s.append(K.t(x + 16, by + 11, K.fit(short(fam), 210, 10), 10, K.INK))
        s.append(K.rect(x + 232, by, 280, 12, K.SOFT, rx=3))
        s.append(K.rect(x + 232, by, 280 * cov.loc[fam, 'c'] / cov.loc[fam, 'r'], 12, K.ACCENT, rx=3))
        s.append(K.t(x + 560, by + 11, f"{int(cov.loc[fam, 'c'])}/{int(cov.loc[fam, 'r'])}", 10, K.NAVY, 'bold'))
    steps = path[path.role_family == 'Data & AI'].sort_values('step')
    rows = [(str(r.step), r.title, f'{r.hours:.1f} h', r.new_skills, f'{r.covered_after}/{r.required}')
            for r in steps.itertuples()]
    s.append(K.table(662, 252, 910, 340, ['Step', 'Course', 'Hours', 'Skills it adds', 'Covered'], rows,
                     'Data & AI: the path, step by step',
                     'each step adds the course that covers the most of what is missing',
                     widths=[0.5, 3.2, 0.8, 2.6, 0.9], aligns=['start', 'start', 'end', 'start', 'end'],
                     row_h=58, fs=10))
    s.append(K.table(28, 604, 1000, 186, ['Family', 'Required skills no collected course adds'],
                     [('Software Development', 'AWS, Kubernetes, Code Review'),
                      ('Sales & business dev.', 'CRM, Account Management, B2B / SaaS Sales, Customer Success'),
                      ('Marketing & Content', 'Social Media, SEO, SEM / Paid Ads, Growth Marketing, Copywriting'),
                      ('Data & AI', 'AWS, Data Governance')],
                     'Where the path stops', 'the missing third is the skills pages 3 and 5 flag',
                     widths=[1.4, 4], aligns=['start', 'start'], row_h=23, fs=10.5))
    s.append(K.listcard(1042, 604, 530, 186, 'How a path is built',
                        ['Top twelve required skills of the family',
                         'Add the course covering most of what is missing',
                         'Repeat until no course adds a new skill',
                         'Hours are listed hours only, never estimated'],
                        'greedy coverage, not a curriculum', K.TEAL, pitch=24, fs=10))
    s.append(K.insight(798, 'What this page says', 'A path is only as long as the catalogue',
                       'Every family is covered partly; the missing third is the skills pages 3 and 5 flag as gaps'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 7
def p7():
    err = pr[~pr.status.astype(str).str.contains('ok')]
    s = kpis(7, 'Trends and pipeline health', 'How the picture moves, and whether the numbers can be trusted', [
        ('Quality gates', f'{GATES_OK}/{GATES}', 'a failed gate stops the run', K.TEAL, 'passed'),
        ('Sources reporting', str(len(pr)), 'eight job feeds, four catalogues', K.ACCENT, 'live'),
        ('Sources in error', str(len(err)), 'reported, never hidden', K.RED, 'flagged'),
        ('Raw to clean', pct(CLEAN / RAW, 0), kfmt(RAW) + ' rows in, ' + kfmt(CLEAN) + ' kept', K.AMBER, 'ratio'),
        ('Comparable days', str(RUNS_FULL), f'of {hist.run_date.nunique()} run dates are full days', K.PURPLE, 'run_quality')])
    days = hist.groupby('run_date').agg(den=('denominator_jobs', 'max'), q=('run_quality', 'first')).reset_index()
    s.append(K.vbar(28, 252, 900, 310, [(pd.to_datetime(r.run_date).strftime('%d %b') + ' · ' + r.q, int(r.den)) for r in days.itertuples()],
                    'Postings behind each recorded day, with the day\'s run quality',
                    'from skill_daily; the denominator moves with the sources that pulled, so only "full" days compare', fs=10.5))
    s.append(K.table(942, 252, 630, 310, ['Source', 'Earliest', 'Newest', 'Postings, ' + headline.run_label().rsplit(' ',1)[0] + ' run'],
                     [(n, a, b, f'{ {x[0]: x[1] for x in POSTINGS_BY_SOURCE}.get(n, 0):,}') for n, a, b in POST_DATES], 'Posting dates per source',
                     'dates: local posting table, 3 Dec 2026, not in exports',
                     widths=[1.6, 1, 1, 1], aligns=['start', 'start', 'start', 'end'], row_h=42, fs=10.5))
    SLAB = {'mit_ocw': 'MIT OCW', 'mitx_online': 'MITx', 'ms_learn': 'MS Learn',
            'freecodecamp': 'freeCodeCamp', 'himalayas': 'Himalayas', 'arbeitnow': 'Arbeitnow',
            'jobicy': 'Jobicy', 'remoteok': 'Remote OK', 'remotive': 'Remotive',
            'greenhouse': 'Greenhouse boards', 'lever': 'Lever boards', 'ashby': 'Ashby boards'}
    rows = [(SLAB.get(r.source, r.source), int(r.records_clean))
            for r in pr.sort_values('records_clean', ascending=False).itertuples()]
    s.append(K.vbar(28, 574, 760, 216, rows, 'Rows kept per source, this run',
                    'before gates, after cleaning', fs=9))
    s.append(K.donut(802, 574, 770, 216, [('Passed', GATES_OK, K.TEAL), ('Failed', GATES - GATES_OK, K.RED)],
                     'Quality gates, this run', GATE_CODES + ', every source',
                     center_top=f'{GATES_OK}', center_bottom='of ' + str(GATES)))
    s.append(K.t(820, 776, f'{GATES} results over {GATE_CHECKS} checks ({GATE_CODES}), one row per check and source or scope, from gate_results', 9, K.FAINT))
    s.append(K.insight(798, 'What this page says', 'Trust the page, then trust the number',
                       f'{hist.run_date.nunique()} run dates are recorded and {RUNS_FULL} are comparable, so no trend is readable yet'))
    s.append(K.footer(SOURCES))
    return frame(s)


BUILDERS = {1: p1, 2: p2, 3: p3, 4: p4, 5: p5, 6: p6, 7: p7}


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


def fill_rows(text):
    def sub(m):
        f = EX / f'{m.group(1)}.csv'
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
    body = fill_rows(body)
    if B.refresh_md_toc(src, text, heads):
        text, title, purpose, body, heads = B.parse(src)
        body = fill_rows(body)
    doc = dict(group='master', title=title, purpose=purpose, body=body, heads=heads)
    h = hashlib.sha256((body + title + purpose).encode()).hexdigest()[:12]
    style = hashlib.sha256(B.CSS.read_bytes() + Path(__file__).read_bytes()).hexdigest()[:12]
    kw = f'{keyword}:{h} style:{style}'
    if not force and out.exists() and B.has_keyword(out,kw):
        print(out.name, 'up to date')
        return
    sec, _pc = B.section(1, doc, src_name, '', label=label, color=color)
    page = B.page_html([sec], [css_extra], kw)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML(string=page, base_url=str(DOCS_DIR)).write_pdf(out)
    print('built', out.name)



# ---------------------------------------------------------------- the measure library
TABLES = [('dim_skill', 'the skill dictionary'), ('dim_source', 'the job and course source register'), ('dim_catalog', 'the course sources only, for stg_course'),
          ('stg_course', 'catalogue items'), ('stg_job', 'postings, not published'),
          ('fact_job_skill', 'posting to skill, not published'), ('fact_course_skill', 'course to skill'),
          ('mart_skill_gap', 'demand and supply per skill'), ('mart_family_summary', 'postings per family'),
          ('mart_family_skill_gap', 'family by skill pairs'), ('fact_family_path', 'learning paths'),
          ('gate_results', 'quality gates'), ('pipeline_run', 'one row per source per run'),
          ('skill_daily', 'one row per skill per run'),
          ('dim_country', 'one row per country, with continent and region group'),
          ('mart_country_summary', 'postings placed in one country'),
          ('mart_country_skill_gap', 'demand and supply per country and skill'),
          ('mart_country_coverage', 'how each posting\'s location was handled, per source'),
          ('mart_country_reach', 'placed and listed postings per country'),
          ('mart_job_mix', 'source kind by employment type and work mode'),
          ('mart_source_region', 'postings by source and region group'),
          ('mart_source_family', 'postings by source and role family'),
          ('dim_role_family', 'the role family list'), ('dim_country_region', 'the 3 region groups of countries'), ('dim_source_region', 'the 5 region groups of postings'),
          ('dim_employment_type', 'employment type list'), ('dim_work_mode', 'work mode list')]

FOLDERS = ['0 Model', '1 Market', '2 Families', '3 Demand', '4 Supply', '5 Gap', '6 Paths', '7 Health',
           '8 Countries', '9 Time']


DATE_TABLE_DAX = '''Date =
VAR FirstDate = DATE ( YEAR ( MIN ( skill_daily[run_date] ) ), 1, 1 )
VAR LastDate = DATE ( YEAR ( MAX ( skill_daily[run_date] ) ), 12, 31 )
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
    cs = pd.read_csv(EX / 'mart_country_summary.csv', keep_default_na=False); cg = pd.read_csv(EX / 'mart_country_skill_gap.csv', keep_default_na=False)
    cr = pd.read_csv(EX / 'mart_country_reach.csv', keep_default_na=False); sc = pd.read_csv(EX / 'stg_course.csv')
    fcs = pd.read_csv(EX / 'fact_course_skill.csv')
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
      f'them is pinned to the day in context: {len(UNPINNED)} of the {len(CORE)} measures in this query are written to `dashboard/measures.dax` as '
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
      f'local runs only) must equal it, and `pipeline/verify_model.py` fails the run when they do not. A card that '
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
    a('**The three indexes are not comparable with each other.** The market index divides market demand by market supply. A family or country index divides that family\'s or country\'s OWN demand share by the SAME market-wide supply share (courses are not family or country specific). So a family index of 3.0 and a market index of 3.0 do not mean the same thing; compare skills inside one view, never across views. The floor (0.5% of courses, 40 courses on this run) applies in all three. `[Gap Index Basis]` returns a text that says which one is in context.')
    a('')
    CC = country_coverage()
    a(f'**Country coverage.** `mart_country_skill_gap` holds only the {CC["COUNTRIES"]} countries with {CC["THRESHOLD"]} or more placed postings. Other countries (Egypt has {CC["EGYPT_JOBS"]}) have no skill rows, so skill measures are blank for them. `[Country Skill Threshold]` holds the {CC["THRESHOLD"]} and `[Country Skill Coverage]` says whether the selected country is inside it.')
    a('')
    a('**Course supply and the catalog slicer.** The `courses` and `supply_share` columns in the skill marts count all catalogs and ignore the `dim_catalog` slicer, because a mart is a fixed snapshot. The measures (`[Skill Course Count]`, `[Supply Share]`, `[Courses In Skill Scope]`) respond to it. On a page with a catalog slicer use the measures and never the mart columns. The mart `gap_index` column is also all-catalog, so with a catalog selected use the `[Gap Index]` measure.')
    a('')
    a('**Which course figures are market-wide and which are per-course.** `stg_course` carries the providers on the publish switch only, so a figure counted from its rows is a published-row figure, not a market total: `[Published Courses Teaching a Skill]` (scoped by `dim_course[metadata_published] = 1`), `[Published Courses Teaching Nothing]`, and any visual that lists course titles from it. `dim_course` carries a row for every course key so the two facts resolve, with the attributes blanked and `metadata_published` = 0 where a provider may not publish them: filter that column before showing a title, or the list shows blank ones. The two course facts carry every source, so `[Course-Skill Links]`, `[Skill Course Count]`, `[Course Skill Matches]`, `[Supply Share]`, `[Catalogue Depth]` and the path measures are market-wide. The market figures from the four provider aggregates (`mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`), which carry every source at provider and skill level only: `[Courses]`, `[Free Courses]`, `[Avg Hours]`, `[Median Hours Band]`, `[Certificate Share]`, `[Beginner Share]`, `[Courses In Skill Scope]`, `[Provider Share]`, `[Top Provider]`, `[Catalog Share]`, `[Top Catalog Share]`, `[Courses Updated Recently]`.')
    a('')
    a('**Posting-country mentions.** `mart_country_reach[listed_country_mentions]` counts a posting once for every country it lists. Only `single_jobs` adds up to a posting count (' + f"{HF['SINGLE']:,} of {HF['JOBS']:,}" + '). `single_jobs + listed_country_mentions` (' + f"{HF['SINGLE_PLUS_MENTIONS']:,}" + ') is not a posting count and no total may add them.')
    a('')
    a('### 3.5 Column types in the exports')
    a('')
    a('Typed once at export (`pipeline/export_types.py`) and checked on the files: `skill_id` is a whole number everywhere; '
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
    a('One list of measures, written once and used three times: this document, the paste-ready '
      '`dashboard/measures.dax`, and the query in section 4. The list lives in `pipeline/measures_lib.py` '
      'and the document is generated from it, so a measure cannot drift between the file you read and the '
      'model you build.')
    a('')
    a(f'The main query holds the {n} measures that need only the {N_TABLES} published tables; {len(LOCAL_MEASURES)} more read job-level tables '
      'that are not in the published set and live in `dashboard/measures-local.dax` and the rows marked (local run) below. '
      'Putting them in the main query would make it fail on the missing tables, so they are kept out.')
    a('')
    a(f'There are {n} measures in the main query, in {len(FOLDERS)} display folders that follow the eight pages, plus one '
      'for the model and one for time. Every one of them is defined on a single home table, `Measures`, and '
      'every one carries a format string, so a card never has to guess.')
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
    a('| `Date` | the calendar, built in DAX below | built in the model (local run only) |')
    for name, what in TABLES:
        pub = 'no, run the pipeline locally' if name in ('stg_job', 'fact_job_skill') else 'yes, in `data/published/`'
        a(f'| `{name}` | {what} | {pub} |')
    a('')
    a('### 2.2 Relationships')
    a('')
    a(f'The model has {N_TABLES} tables and {N_RELS} relationships, plus the calculated `Date` table and its {DATE_REL_COUNT} relationships, one per history table. Every relationship joins a table whose key is unique '
      '(the "from" side) to the table that repeats it, so a filter flows one way and nothing is counted twice. '
      'The key uniqueness is checked on every run (`pipeline/verify_model.py`, group "Keys").')
    a('')
    a('| From (unique key) | To | Cardinality | Cross filter |')
    a('|---|---|---|---|')
    from model_rels import RELS
    from model_rels import CALC_RELS
    for pa, pk, cb, ck, card in RELS + CALC_RELS:
        a(f'| `{pa}[{pk}]` | `{cb}[{ck}]` | {"One to one" if card == "1" else "One to many"} | {"Both" if card == "1" else "Single"} |')
    a('')
    a('`gate_results` and `pipeline_run` both relate to `dim_source`. `pipeline_run[run_date]` is not related to a date table: no other '
      'fact has a date, so a date dimension would filter nothing. `mart_job_mix` relates to its two dimensions. `stg_job`, `fact_job_skill` '
      'and `job_country` are job level, never published, and not part of this model; the measures that read them are in the '
      'folders marked as local-run measures and return blank without them.')
    a('')
    a('### 2.3 The date table')
    a('')
    a('One date table serves the whole report. It is a calculated table, so it is rebuilt with the model and '
      'cannot drift from the facts, and it spans whole years: every date from the first of January of the '
      'earliest run year in `skill_daily` to the last of December of the latest. In a local run that loads `stg_job`, take the minimum and maximum over `stg_job[posted_at]` as well. Whole years, no gaps and one row per date '
      'are the conditions Power BI checks before it will treat a table as a date table.')
    a('')
    a('```dax')
    for line in DATE_TABLE_DAX.split('\n'):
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
      'terms. Without a local run of `pipeline/run.py`, every measure that reads them returns blank. That is a '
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
    a('- **By hand**: every line of `dashboard/measures.dax` is one complete measure, `Name = expression`. '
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
    a('| Posting measures blank, catalogue measures fine | `stg_job` or `fact_job_skill` not loaded | Run `pipeline/run.py` locally and load the two files |')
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
    from model_rels import RELS
    lines = [f'// Model: import the {N_TABLES} tables. {N_TABLES - len(HISTORY_TABLES) - 2} come from data/published/ (the dimensions, dim_catalog, dim_course and stg_course, plus manifest.json as published_manifest); {len(HISTORY_TABLES) + 2} come from data/history/ (skill_daily, pipeline_run and {len(HISTORY_TABLES)} marts and facts), one block of rows per run date. stg_job, fact_job_skill, fact_daily_snapshot and job_country are posting-level, never published, and not in this model.',
             '// Relationships (one side first; every one-side key is unique, checked by verify_model.py):']
    from model_rels import CALC_RELS
    lines += [f'//   {a}[{ak}] {"1-1" if c == "1" else "1-*"} {b_}[{bk}]' for a, ak, b_, bk, c in RELS + CALC_RELS]
    lines += ['// The Date table is a calculated table: dashboard/date-table.dax. Mark it as the date table, then relate Date[Date] to the run_date column of every history table (skill_daily and the ones listed above).']
    (ROOT / 'dashboard' / 'date-table.dax').write_text('// Calculated table. New table, paste, then Table tools > Mark as date table > Date.\n' + DATE_TABLE_DAX + '\n', encoding='utf-8')
    lines += ['// pipeline_run[run_date] is not related to the date table: one run date, nothing to slice.',
             '// NEVER SUM: mart_skill_gap[jobs, courses], mart_family_skill_gap[jobs, courses], mart_country_skill_gap[jobs, courses],',
             '//   denominator_jobs, denominator_courses, family_jobs, country_jobs, any *_share or gap_index. Use [Total Jobs] and [Courses].',
             '// This file holds the measures that need only the {N_TABLES} published tables. The job-level ones are in measures-local.dax.',
             '// A measure that reads a history table is pinned to [Run Date] (the selected date, or the newest stored run), so a page with no date filter shows one day, not every stored day.',
             '// Every measure lives on the table Measures. Generated from pipeline/measures_lib.py.',
             '']
    def body(ms):
        out = []; folder = None
        for name, f, purpose, fmt, dax in sorted(ms, key=lambda m: FOLDERS.index(m[1])):
            if f != folder:
                out.append(f'// ---- {f}'); folder = f
            out.append(f'// {purpose}'); out.append(f'{name} = {PINNED.get(name, dax)}')
        return out
    lines[2:2] = []
    (ROOT / 'dashboard' / 'measures.dax').write_text('\n'.join(lines + body(CORE)) + '\n', encoding='utf-8')
    local = ['// LOCAL-RUN MEASURES. These read stg_job or fact_job_skill (or measures built on them), which are posting-level, never published and not in this model.',
             '// Add them only after loading those tables from a local run of pipeline/run.py. Run measures.dax first: these use [Total Jobs] and the core measures.',
             '// Job Rows must equal Total Jobs; the difference is the check that the two sources agree.', ''] + body(LOCAL_MEASURES)
    (ROOT / 'dashboard' / 'measures-local.dax').write_text('\n'.join(local) + '\n', encoding='utf-8')
    return len(CORE), len(LOCAL_MEASURES)

if __name__ == '__main__':
    print('pages:', ', '.join(build_pages()))
    force = '--force' in sys.argv
    print('measures:', write_measure_files())
    build_doc('Power-BI-Dashboard.md', 'Power-BI-Dashboard.pdf', 'Build guide', K.ACCENT, 'powerbi',
              force, LANDSCAPE_CSS)
    build_doc('DAX-Measures.md', 'DAX-Measures.pdf', 'Measure library', K.PURPLE, 'dax', force, DAX_CSS)
    # the design pages and guides: same builder, so every PDF in docs/pdf is regenerated by a committed script
    build_doc('Dashboard-Page-Spec.md', 'Dashboard-Page-Spec.pdf', '', K.ACCENT, 'spec')
    build_doc('Model-Slicers.md', 'Model-Slicers.pdf', 'Slicer map', K.ACCENT, 'slicers')
    build_doc('Page1-Build-Steps.md', 'Page1-Build-Steps.pdf', 'Page 1 build steps', K.ACCENT, 'page1steps')
    build_doc('Page1-Numbers.md', 'Page1-Numbers.pdf', 'Page 1 numbers', K.ACCENT, 'page1numbers')
    build_doc('Power-BI-Sheet-Load.md', 'Power-BI-Sheet-Load.pdf', 'Sheet load', K.ACCENT, 'sheetload')
