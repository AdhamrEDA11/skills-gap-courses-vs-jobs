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
from measures_lib import MEASURES

ROOT = B.ROOT
DOCS_DIR = B.DOCS_DIR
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
cs = pd.read_csv(EX / 'fact_course_skill.csv').merge(
    pd.read_csv(EX / 'dim_skill.csv')[['skill_id', 'family']], on='skill_id', how='left')

JOBS = int(fs.all_jobs.sum())
FEED = int(fs.feed_jobs.sum())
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
CLEAN = int(pr.records_clean.sum())
RAW = int(pr.records_raw.sum())
SALARY_USD = int(fs.usd_salary_jobs.sum())
UNCLASS = float(fs.loc[fs.role_family == 'Other / unclassified', 'feed_share'].iloc[0])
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
REGION_MIX = [('Himalayas', [48, 34, 15, 3]), ('Arbeitnow', [0, 0, 100, 0]),
              ('Jobicy', [53, 20, 22, 2]), ('Remote OK', [1, 90, 5, 5]),
              ('Remotive', [21, 36, 43, 0])]
REGIONS = ['North America', 'Other / mixed', 'Europe', 'Worldwide']
FAMILY_MIX = [('Arbeitnow', [14.0, 12.3, 17.4, 14.8, 10.3, 31.2]),
              ('Himalayas', [22.4, 15.0, 3.4, 6.4, 9.1, 43.7]),
              ('Jobicy', [24.7, 28.7, 0.0, 0.0, 10.2, 36.4]),
              ('Remote OK', [11.5, 25.3, 5.7, 8.0, 6.9, 42.6]),
              ('Remotive', [28.6, 7.1, 0.0, 0.0, 14.3, 50.0])]
MIX_LEGEND = ['Software', 'Sales', 'Hardware & research', 'Unclassified', 'Data & AI', 'Other families']
SALARY = [('Software Development', 133625, 151750, 195250),
          ('Product & project mgmt', 126506, 157000, 200250),
          ('Data & AI', 137425, 164000, 202575),
          ('Hardware & research', 114245, 138317, 162656),
          ('Sales & business dev.', 90000, 136538, 182419),
          ('Marketing & Content', 88826, 115000, 148625)]
SENIORITY = [('Entry', 69727), ('Mid', 94050), ('Senior', 141550), ('Director', 172925), ('Executive', 174838)]
WEEK_LABELS = ['wk of 17 Nov', 'wk of 23 Nov', 'wk of 30 Nov']
WEEKLY = [('Software', [9, 17, 22]), ('Sales', [1, 2, 13]), ('Data & AI', [1, 6, 11]),
          ('Marketing', [33, 19, 10])]
POST_DATES = [('Himalayas', '05 Nov', '03 Dec', 5568), ('Arbeitnow', '26 Nov', '03 Dec', 3657),
              ('Jobicy', '01 Dec', '02 Dec', 470), ('Remote OK', '27 Nov', '02 Dec', 87),
              ('Remotive', '02 Nov', '29 Nov', 14)]
POSTINGS_BY_SOURCE = [('Himalayas', 5568, 56.8), ('Arbeitnow', 3657, 37.3), ('Jobicy', 470, 4.8),
                      ('Remote OK', 87, 0.9), ('Remotive', 14, 0.1)]
PROVIDERS = [('MS Learn modules', 3514), ('MIT OpenCourseWare', 2592), ('MS Learn paths', 841),
             ('MITx Online', 482)]
SOURCES = ['Himalayas', 'Arbeitnow', 'Microsoft Learn', 'MIT Learn (OCW)', 'Jobicy', 'MITx Online',
           'Remote OK', 'freeCodeCamp', 'Remotive']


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
        ('Postings in the sample', kfmt(JOBS), 'unfiltered feed: ' + kfmt(FEED), K.ACCENT, 'deduplicated'),
        ('Course catalogue', kfmt(COURSES), 'four open catalogues', K.TEAL, pct(co.is_free.mean(), 0) + ' free'),
        ('Skills tracked', str(SKILLS), f'{RANKED} asked for 30+ times', K.PURPLE, f'{len(SOFT_SK)} soft'),
        ('Role families', str(FAMILIES), 'one holds what fits nowhere', K.AMBER, '14 with 30+'),
        ('Skills no course teaches', str(len(UNCOVERED)), 'asked for 30+ times', K.RED, 'gap')])
    s.append(K.hbar(28, 252, 800, 254, POSTINGS_BY_SOURCE, 'Postings by source',
                    'job boards only; each counts its own sample', sub_fmt='{v:.1f}%',
                    bar_max=6000, label_w=190, gap=10))
    s.append(K.hbar(842, 252, 730, 254, PROVIDERS, 'Course catalogue by provider',
                    'MIT and Microsoft carry almost all of it', bar_max=4800, label_w=190,
                    sub_fmt=None, gap=10))
    s.append(K.stacked100(28, 518, 800, 272, [r[0] for r in REGION_MIX], REGIONS,
                          [r[1] for r in REGION_MIX], 'Where each source posts',
                          "share of that source's location text"))
    s.append(K.listcard(842, 518, 730, 272, 'Read this page with its limits',
                        ['Remote-first and Europe-based boards: not the whole labour market',
                         'A skill is a word match in the text, a mention, not a level',
                         'Free catalogues are strong in technical fields, thin elsewhere',
                         'Pay appears only where a posting states it, in USD, never converted',
                         'Three sources refused automated access, so their catalogues are absent'],
                        'every caveat has a measured size on the page it belongs to', K.RED, pitch=28))
    s.append(K.insight(798, 'What this page says', 'The two sides are not the same size',
                       'A large posting sample meets a smaller, technical catalogue, and the gap starts on page 5'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 2
def p2():
    top = fs.sort_values('feed_jobs', ascending=False).iloc[0]
    s = kpis(2, 'Role families', 'Who hires most, and how far one job board moves the ranking', [
        ('Families with 30+ postings', '14', 'of 15 in the sample', K.ACCENT, 'ranked'),
        ('Largest family', 'Software', pct(top.feed_share) + ' of the unfiltered feed', K.TEAL, 'dev'),
        ('Fits no family', pct(UNCLASS), kfmt(int(fs.loc[fs.role_family == 'Other / unclassified', 'feed_jobs'].iloc[0])) + ' postings, kept visible', K.AMBER, 'unclassified'),
        ('Targeted-query inflation', '+' + pct(JOBS / FEED - 1, 0), kfmt(JOBS) + ' in sample, ' + kfmt(FEED) + ' unfiltered', K.PURPLE, 'bias'),
        ('Widest source gap', '9.2 pts', 'Hardware: feed 12.6% vs Himalayas 3.4%', K.RED, 'bias')])

    rows = [(short(r.role_family), int(r.feed_jobs), r.feed_share * 100)
            for r in fs.sort_values('feed_jobs', ascending=False).itertuples()]
    s.append(K.hbar(28, 252, 900, 340, rows, 'Postings per role family',
                    'unfiltered feed only; a family-targeted query would return what it asked for',
                    sub_fmt='{v:.1f}%', bar_max=1000, label_w=250, gap=6, fs=10))
    dd = [(short(r.role_family), r.feed_share * 100, r.himalayas_feed_share * 100)
          for r in fs.sort_values('feed_jobs', ascending=False).head(8).itertuples()]
    s.append(K.dumbbell(942, 252, 630, 340, dd, 'One board, two pictures',
                        'the same family, measured on two feeds', fmt='{v:+.1f} pts'))
    s.append(K.stacked100(28, 604, 900, 186, [r[0] for r in FAMILY_MIX], MIX_LEGEND,
                          [r[1] for r in FAMILY_MIX], 'Family mix inside each source',
                          'every board leans somewhere'))
    s.append(K.table(942, 604, 630, 186, ['Skill', 'Share of family postings'],
                     [('Python', '46%'), ('SQL', '33%'), ('NLP', '28%'), ('Machine Learning', '23%')],
                     'Data & AI: top skills asked', 'the family the reader selected',
                     widths=[2, 1.1], aligns=['start', 'end'], row_h=22, fs=10.5))
    s.append(K.insight(798, 'What this page says', 'The ranking is real, the board is not neutral',
                       'Himalayas and Arbeitnow disagree by more than nine points on the third-largest family'))
    s.append(K.footer(SOURCES))
    return frame(s)


# ---------------------------------------------------------------- page 3
def p3():
    s = kpis(3, 'Skill demand and pay', 'What postings ask for, and what they say they pay', [
        ('Most asked hard skill', 'Python', pct(ms.loc[ms.skill == 'Python', 'demand_share'].iloc[0]) + ' of postings', K.ACCENT, 'language'),
        ('Soft skills, share of mentions', '47%', 'Collaboration alone: 4,614 postings', K.PURPLE, 'hidden'),
        ('Skills worth ranking', str(RANKED), 'below 30 postings the index is noise', K.TEAL, 'n>=30'),
        ('Postings stating USD pay', pct(SALARY_USD / JOBS), kfmt(SALARY_USD) + ' of ' + kfmt(JOBS), K.AMBER, 'sample'),
        ('Senior pay against entry', '2.0x', 'median of stated annual USD pay', K.RED, 'spread')])

    hard = HARD[ms.jobs >= 30].nlargest(12, 'demand_share')
    rows = [(r.skill, r.demand_share * 100, r.supply_share * 100) for r in hard.itertuples()]
    s.append(K.bullet(28, 252, 780, 330, rows, 'Demand against supply, top hard skills',
                      'bar = share of postings, dot = share of courses', maxv=14, lab_w=190))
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
                        'annual USD, where stated; small groups suppressed'))
    s.append(K.vbar(822, 594, 750, 196, SENIORITY, 'Pay rises with seniority, not with volume',
                    'median stated annual USD'))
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
        ('Sources reporting', str(len(pr)), 'five boards, four catalogues', K.ACCENT, 'live'),
        ('Sources in error', str(len(err)), 'reported, never hidden', K.RED, 'flagged'),
        ('Raw to clean', pct(CLEAN / RAW, 0), kfmt(RAW) + ' rows in, ' + kfmt(CLEAN) + ' kept', K.AMBER, 'ratio'),
        ('Runs recorded', str(hist.run_date.nunique()), 'trends need two before they mean anything', K.PURPLE, 'history')])
    s.append(K.linechart(28, 252, 900, 310, WEEK_LABELS, WEEKLY,
                         'Share of Himalayas postings, by family, by week',
                         'three weeks only: too short to call a trend, long enough to see one forming',
                         pct=True, ymax=36, right_note='n = 338 · 1,236 · 3,980'))
    s.append(K.table(942, 252, 630, 310, ['Source', 'Earliest', 'Newest', 'Postings'],
                     [(n, a, b, kfmt(c)) for n, a, b, c in POST_DATES], 'Posting dates per source',
                     'feeds list current openings, so older weeks thin out',
                     widths=[1.6, 1, 1, 1], aligns=['start', 'start', 'start', 'end'], row_h=42, fs=10.5))
    SLAB = {'mit_ocw': 'MIT OCW', 'mitx_online': 'MITx', 'ms_learn': 'MS Learn',
            'freecodecamp': 'freeCodeCamp', 'himalayas': 'Himalayas', 'arbeitnow': 'Arbeitnow',
            'jobicy': 'Jobicy', 'remoteok': 'Remote OK', 'remotive': 'Remotive'}
    rows = [(SLAB.get(r.source, r.source), int(r.records_clean))
            for r in pr.sort_values('records_clean', ascending=False).itertuples()]
    s.append(K.vbar(28, 574, 760, 216, rows, 'Rows kept per source, this run',
                    'before gates, after cleaning', fs=9))
    s.append(K.donut(802, 574, 770, 216, [('Passed', GATES_OK, K.TEAL), ('Failed', GATES - GATES_OK, K.RED)],
                     'Quality gates, this run', 'G1 to G9 and R1, every source',
                     center_top=f'{GATES_OK}', center_bottom='of ' + str(GATES)))
    s.append(K.t(820, 776, '46 checks: rows loaded · empty titles and URLs · duplicate keys · future dates · salary '
                 'range · skill hit rate · families · source fields · dictionary · dropped rows', 9, K.FAINT))
    s.append(K.insight(798, 'What this page says', 'Trust the page, then trust the number',
                       'One source is down and the history is two runs deep, so the trends are a shape, not a forecast'))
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
    if not force and out.exists() and kw.encode() in out.read_bytes():
        print(out.name, 'up to date')
        return
    sec, _pc = B.section(1, doc, src_name, '', label=label, color=color)
    page = B.page_html([sec], [css_extra], kw)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML(string=page, base_url=str(DOCS_DIR)).write_pdf(out)
    print('built', out.name)



# ---------------------------------------------------------------- the measure library
TABLES = [('dim_skill', 'the skill dictionary'), ('dim_source', 'the source register'),
          ('stg_course', 'catalogue items'), ('stg_job', 'postings, not published'),
          ('fact_job_skill', 'posting to skill, not published'), ('fact_course_skill', 'course to skill'),
          ('mart_skill_gap', 'demand and supply per skill'), ('mart_family_summary', 'postings per family'),
          ('mart_family_skill_gap', 'family by skill pairs'), ('fact_family_path', 'learning paths'),
          ('gate_results', 'quality gates'), ('pipeline_run', 'one row per source per run'),
          ('skill_daily', 'one row per skill per run')]

FOLDERS = ['0 Model', '1 Market', '2 Families', '3 Demand', '4 Supply', '5 Gap', '6 Paths', '7 Health',
           '8 Time']


DATE_TABLE_DAX = '''Date =
VAR FirstDate = DATE ( YEAR ( MIN ( stg_job[posted_at] ) ), 1, 1 )
VAR LastDate = DATE ( YEAR ( MAX ( stg_job[posted_at] ) ), 12, 31 )
RETURN
ADDCOLUMNS (
    CALENDAR ( FirstDate, LastDate ),
    "Year", YEAR ( [Date] ),
    "Quarter Number", QUARTER ( [Date] ),
    "Quarter", "Q" & QUARTER ( [Date] ),
    "Year Quarter", YEAR ( [Date] ) & " Q" & QUARTER ( [Date] ),
    "Year Quarter Sort", YEAR ( [Date] ) * 10 + QUARTER ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMMM" ),
    "Month Short", FORMAT ( [Date], "MMM" ),
    "Year Month", FORMAT ( [Date], "yyyy-MM" ),
    "Year Month Sort", YEAR ( [Date] ) * 100 + MONTH ( [Date] ),
    "Month Year", FORMAT ( [Date], "MMM yyyy" ),
    "Day of Month", DAY ( [Date] ),
    "Day of Year", DATEDIFF ( DATE ( YEAR ( [Date] ), 1, 1 ), [Date], DAY ) + 1,
    "Day Name", FORMAT ( [Date], "dddd" ),
    "Day Short", FORMAT ( [Date], "ddd" ),
    "Day of Week", WEEKDAY ( [Date], 2 ),
    "Is Weekend", WEEKDAY ( [Date], 2 ) > 5,
    "Is Working Day", WEEKDAY ( [Date], 2 ) <= 5,
    "Week of Year", WEEKNUM ( [Date], 2 ),
    "ISO Week", WEEKNUM ( [Date], 21 ),
    "ISO Year", YEAR ( [Date] - WEEKDAY ( [Date], 2 ) + 4 ),
    "Year Week", YEAR ( [Date] - WEEKDAY ( [Date], 2 ) + 4 ) & "-W" & FORMAT ( WEEKNUM ( [Date], 21 ), "00" ),
    "Year Week Sort", YEAR ( [Date] - WEEKDAY ( [Date], 2 ) + 4 ) * 100 + WEEKNUM ( [Date], 21 ),
    "Start of Week", [Date] - WEEKDAY ( [Date], 2 ) + 1,
    "Start of Month", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "End of Month", EOMONTH ( [Date], 0 ),
    "Start of Quarter", DATE ( YEAR ( [Date] ), ( QUARTER ( [Date] ) - 1 ) * 3 + 1, 1 ),
    "End of Quarter", EOMONTH ( DATE ( YEAR ( [Date] ), QUARTER ( [Date] ) * 3, 1 ), 0 ),
    "Start of Year", DATE ( YEAR ( [Date] ), 1, 1 ),
    "End of Year", DATE ( YEAR ( [Date] ), 12, 31 ),
    "Is Today", [Date] = TODAY (),
    "Is Past", [Date] < TODAY (),
    "Is Future", [Date] > TODAY (),
    "Day Offset", DATEDIFF ( TODAY (), [Date], DAY ),
    "Month Offset", DATEDIFF ( TODAY (), [Date], MONTH )
)'''


def dax_query():
    """The one query: every measure defined on the Measures table, then evaluated in one row."""
    lines = ['DEFINE']
    for name, folder, purpose, fmt, dax in MEASURES:
        lines.append(f'    // {folder} · {purpose}')
        lines.append(f'    MEASURE \'Measures\'[{name}] =')
        lines.append(f'        {dax}')
    lines.append('EVALUATE')
    pairs = ', '.join(f'"{n}", [{n}]' for n, *_ in MEASURES)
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
    for name, folder, purpose, fmt, dax in MEASURES:
        rows.append(f'            {{ "{name}", "{folder}", "{fmt}", "{purpose}" }}')
    return ('EVALUATE\n'
            'DATATABLE(\n'
            '    "Measure", STRING,\n'
            '    "Page", STRING,\n'
            '    "Format", STRING,\n'
            '    "What it answers", STRING,\n'
            '    {\n' + ',\n'.join(rows) + '\n    }\n'
            ')\n')


def dax_markdown():
    n = len(MEASURES)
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
    a('- [3. The query that builds every measure](#3-the-query-that-builds-every-measure)')
    a('- [4. The table named Measures](#4-the-table-named-measures)')
    a('- [5. Measure reference](#5-measure-reference)')
    a('- [6. Spot checks](#6-spot-checks)')
    a('- [7. If a measure comes back blank](#7-if-a-measure-comes-back-blank)')
    a('')
    a('<!-- /toc -->')
    a('')
    a('## 1. What this file is')
    a('')
    a('One list of measures, written once and used three times: this document, the paste-ready '
      '`dashboard/measures.dax`, and the query in section 3. The list lives in `pipeline/measures_lib.py` '
      'and the document is generated from it, so a measure cannot drift between the file you read and the '
      'model you build.')
    a('')
    a(f'There are {n} measures, in {len(FOLDERS)} display folders that follow the seven pages, plus one '
      'for the model and one for time. Every one of them is defined on a single home table, `Measures`, and '
      'every one carries a format string, so a card never has to guess.')
    a('')
    a('No measure contains a literal figure. Every number a measure returns comes from a column, from a '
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
    a('| `Date` | the calendar, built in DAX below | built in the model |')
    for name, what in TABLES:
        pub = 'no, run the pipeline locally' if name in ('stg_job', 'fact_job_skill') else 'yes, in `data/exports`'
        a(f'| `{name}` | {what} | {pub} |')
    a('')
    a('### 2.2 Relationships')
    a('')
    a('| From | To | Cardinality | Cross filter |')
    a('|---|---|---|---|')
    a('| `dim_skill[skill_id]` | `fact_job_skill[skill_id]` | One to many | Single |')
    a('| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single |')
    a('| `stg_job[job_key]` | `fact_job_skill[job_key]` | One to many | Single |')
    a('| `stg_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single |')
    a('| `dim_source[source]` | `stg_job[source]` | One to many | Single |')
    a('| `dim_source[source]` | `stg_course[source]` | One to many | Single |')
    a('| `Date[Date]` | `stg_job[posted_at]` | One to many | Single |')
    a('| `Date[Date]` | `skill_daily[run_date]` | One to many | Single |')
    a('')
    a('The marts and the operations tables stay stand-alone. They are already aggregated, and a relationship '
      'would double every number that reads them.')
    a('')
    a('### 2.3 The date table')
    a('')
    a('One date table serves the whole report. It is a calculated table, so it is rebuilt with the model and '
      'cannot drift from the facts, and it covers whole years: every date from the first of January of the '
      'earliest posting year to the last of December of the latest. Whole years, no gaps and one row per date '
      'are the conditions a date table has to meet before Power BI will treat it as one.')
    a('')
    a('```dax')
    for line in DATE_TABLE_DAX.split('\n'):
        a(line)
    a('```')
    a('')
    a('**Mark it.** Select the table, then Table tools, Mark as date table, and choose `Date`. Until it is '
      'marked, the time intelligence functions do not resolve against it and quietly fall back to the hidden '
      'auto date tables that Power BI adds per column.')
    a('')
    a('**Relate it.** `Date[Date]` one-to-many to `stg_job[posted_at]` and to `skill_daily[run_date]`, single '
      'direction. Both columns arrive from the warehouse as text, so set their type to Date when you import '
      'them; a text date cannot be the many side of a date relationship.')
    a('')
    a('**Sort the names.** A text column sorts alphabetically, so April would come before January. Each label '
      'below is set in Column tools, Sort by column:')
    a('')
    a('| Column | Sort by | Why |')
    a('|---|---|---|')
    a('| `Month` | `Month Number` | January first, not April |')
    a('| `Month Short` | `Month Number` | the same order in an axis |')
    a('| `Year Month` | `Year Month Sort` | runs across years, so a month number alone would repeat |')
    a('| `Month Year` | `Year Month Sort` | the label that reads best on a card |')
    a('| `Quarter` | `Quarter Number` | Q1 to Q4 |')
    a('| `Year Quarter` | `Year Quarter Sort` | quarters across years |')
    a('| `Day Name` | `Day of Week` | Monday first |')
    a('| `Day Short` | `Day of Week` | the same order in a narrow column |')
    a('| `Year Week` | `Year Week Sort` | ISO week across years |')
    a('')
    a('**Hide the sort keys.** `Year Month Sort`, `Year Quarter Sort` and `Year Week Sort` exist only to sort '
      'the labels above them. Hide them so the field list stays readable, and leave the visible labels as the '
      'only month and day columns anyone can drag.')
    a('')
    a('**Two things the columns are for.** `Is Working Day` and `Is Weekend` turn the weekend question into a '
      'filter instead of an assumption, which is what `Postings per Working Day` and `Weekend Share` read. '
      '`Day Offset` and `Month Offset` give a relative window without a hard-coded range: a page can show a rolling '
      'window by filtering the offset, and that window moves with the calendar rather than with the day '
      'someone edited a visual.')
    a('')
    a('**The today columns are as fresh as the refresh.** `Is Today`, `Is Past`, `Is Future`, `Day '
      'Offset` and `Month Offset` are computed when the model refreshes, not when a page is opened. A report '
      'left open past midnight keeps yesterday as today until the next refresh, which matters for a card that '
      'says "today" and for a rolling window measured from it.')
    a('')
    a('**ISO week, not calendar week.** `Week of Year` counts weeks from 1 January in the Monday-first '
      'convention; `ISO Week` follows ISO 8601, where the week belongs to the year that holds its Thursday. '
      'They disagree at a year boundary, so `Year Week` pairs the ISO week with the ISO year rather than the '
      'calendar year, which is what keeps a week label from repeating.')
    a('')
    a('### 2.4 What is not published')
    a('')
    a('`stg_job` and `fact_job_skill` carry posting text and are excluded from the repository by the job APIs\' '
      'terms. Without a local run of `pipeline/run.py`, every measure that reads them returns blank. That is a '
      'missing table, not a broken measure: the checks in section 6 tell the two apart.')
    a('')
    a('## 3. The query that builds every measure')
    a('')
    a('### 3.1 Run it once')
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
    a('### 3.2 The query')
    a('')
    a('```dax')
    for line in dax_query().split('\n'):
        a(line)
    a('```')
    a('')
    a('### 3.3 What you should see')
    a('')
    a('One row, one column per measure, in the order of section 5. A value or a blank in every cell. A blank '
      'means the current filter context has no rows for that measure, not that the measure is wrong: check it '
      'against the table it reads before you change anything.')
    a('')
    a('### 3.4 Without DAX query view')
    a('')
    a('If your build of Power BI Desktop has no DAX query view, you have two other routes to the same model:')
    a('')
    a('- **DAX Studio**: connect to the file, open *Advanced > Define Measures*, paste the `DEFINE MEASURE` '
      'lines without the `EVALUATE` block, and execute. DAX Studio writes them to the model.')
    a('- **By hand**: every line of `dashboard/measures.dax` is one complete measure, `Name = expression`. '
      'Paste one into the formula bar with the `Measures` table selected, press Enter, and repeat. Slower, '
      'and the only route that works in every version.')
    a('')
    a('## 4. The table named Measures')
    a('')
    a('### 4.1 Why a table, not just measures')
    a('')
    a('Measures have to live on a table, and putting all of them on one named table buys three things: one '
      'place to look in the model, a table a reader can filter and search by what a measure answers, and a '
      'stable home that survives a refresh and a rename.')
    a('')
    a('The catalogue below is that table. It holds the name, the page it belongs to, its format and the '
      'question it answers. The expression itself lives in the model, where Power BI keeps it.')
    a('')
    a('### 4.2 The query')
    a('')
    a('Run it in DAX query view, then **Update model**. Rename the resulting table `Measures` if Power BI '
      'names it `Table`; the measures from section 3 attach to it either way.')
    a('')
    a('```dax')
    for line in catalogue_query().split('\n'):
        a(line)
    a('```')
    a('')
    a('### 4.3 After it loads')
    a('')
    a('1. Rename the table to `Measures` and set the column widths so the four columns are readable.')
    a('2. Sort `Page` by a small sort table, or by a numeric prefix column, so the folders read in page order.')
    a('3. Hide the key column and set `Page` as the table\'s default group, so the model view groups by page.')
    a('4. Add a table visual of the catalogue on a hidden help page: a reader who asks "what does this number '
      'mean" gets the answer from the model itself.')
    a('')
    a('## 5. Measure reference')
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
            a(f'| `{name}` | `{fmt or "text"}` | {purpose} |')
        a('')
    a('## 6. Spot checks')
    a('')
    a('Three short queries. Run them after section 3 and compare against the page the measure belongs to.')
    a('')
    a('### 6.1 The sample')
    a('')
    a('```dax')
    a('EVALUATE')
    a('ROW(')
    a('    "Postings", [Jobs],')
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
    a('### 6.2 The gap')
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
    a('### 6.3 The pipeline')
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
    a('## 7. If a measure comes back blank')
    a('')
    a('| What you see | What it usually is | What to do |')
    a('|---|---|---|')
    a('| Posting measures blank, catalogue measures fine | `stg_job` or `fact_job_skill` not loaded | Run `pipeline/run.py` locally and load the two files |')
    a('| One skill measure blank, its neighbours fine | A relationship missing on `fact_job_skill` or `fact_course_skill` | Check the six relationships in 2.2 |')
    a('| Salary blank for one family | The sample is under the suppression threshold | Read the count column: blank is the rule working |')
    a('| `Skill Share Change` blank | No marked date table, or `skill_daily` not related to it | Build the date table in 2.3 |')
    a('| The time measures blank | The date table is not marked, or `posted_at` is text rather than a date | Mark the table, then set the column type |')
    a('| `Measures In Model` errors | The `Measures` table does not exist yet | Run the query in section 4 |')
    a('| A card shows a number with no format | The measure was created by hand and lost its format string | Re-apply the format from section 5 |')
    a('')
    a('---')
    a('')
    a('The DAX in this document is written against the column names in `data/exports` and checked with '
      'equivalent SQL against the warehouse. It has not been executed in Power BI Desktop, which was not '
      'available while the report was designed, so the first run in the product is the real test.')
    return '\n'.join(out) + '\n'


def write_measure_files():
    (DOCS_DIR / 'DAX-Measures.md').write_text(dax_markdown(), encoding='utf-8')
    lines = ['// Model: import data/exports/*.csv (stg_job and fact_job_skill are job-level and not published; '
             'run the pipeline locally to get them).',
             '// Relationships (single direction, dim -> fact):',
             '// dim_skill[skill_id] 1-* fact_job_skill[skill_id];  dim_skill[skill_id] 1-* fact_course_skill[skill_id]',
             '// stg_job[job_key] 1-* fact_job_skill[job_key];      stg_course[course_key] 1-* fact_course_skill[course_key]',
             '// dim_source[source] 1-* stg_job[source] and 1-* stg_course[source]',
             '// Date[Date] 1-* stg_job[posted_at] and 1-* skill_daily[run_date]; Date is marked as the date table',
             '// mart_* and fact_family_path are stand-alone tables (no relationships needed).',
             '// Every measure lives on the table Measures. Generated from pipeline/measures_lib.py.',
             '']
    folder = None
    for name, f, purpose, fmt, dax in MEASURES:
        if f != folder:
            lines.append(f'// ---- {f}')
            folder = f
        lines.append(f'// {purpose}')
        lines.append(f'{name} = {dax}')
    (ROOT / 'dashboard' / 'measures.dax').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(MEASURES)


if __name__ == '__main__':
    print('pages:', ', '.join(build_pages()))
    force = '--force' in sys.argv
    print('measures:', write_measure_files())
    build_doc('Power-BI-Dashboard.md', 'Power-BI-Dashboard.pdf', 'Build guide', K.ACCENT, 'powerbi',
              force, LANDSCAPE_CSS)
    build_doc('DAX-Measures.md', 'DAX-Measures.pdf', 'Measure library', K.PURPLE, 'dax', force, DAX_CSS)
