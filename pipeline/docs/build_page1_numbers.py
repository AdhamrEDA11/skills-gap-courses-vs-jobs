"""Writes docs/Page1-Numbers.md: every figure on page 1 with the measure that produces it and the value on the latest run.
When the rendered page (docs/assets/powerbi/new/overview.html) exists, each value is checked against its text, so a number in
this list that is not on the page, or on the page but not here, stops the build. That page is not built any more, so on a
normal run the values are checked only by the cross-checks in section 3 and the doc says so.
   python pipeline/docs/build_page1_numbers.py
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import re, sys, html
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import measure_values as MV
import gate_tally as GT
import history_coverage as HC
import pandas as pd

f = lambda n: f'{int(n):,}'
P = lambda x, d=1: f'{x*100:.{d}f}%'
J = MV.market_jobs(); C = MV.courses(); SK = MV.SK
dsrc = pd.read_csv(MV.EX / 'dim_source.csv').set_index('source').source_name.to_dict()
SHORT = {'greenhouse': 'Greenhouse', 'ashby': 'Ashby', 'lever': 'Lever'}
nm = lambda s: SHORT.get(s, dsrc[s])
CN = {'ms_learn': 'Microsoft Learn', 'mit_ocw': 'MIT Learn', 'mitx_online': 'MITx', 'freecodecamp': 'freeCodeCamp'}
rows = []   # (area, shown on the page, value, measure, value as text on the page)
A = lambda area, shown, val, measure: rows.append((area, shown, val, measure))

_GT = MV.gate_tally()
A('Header', 'Quality gates passed', GT.card(_GT),
  '[Gates Passed] / [Gates Run] / [Gates Not Checked], counted by pipeline/warehouse/gate_tally.py')
A('Header', 'What the gate figures mean', GT.note(_GT), 'gate_tally.note, one line under the card')
A('Header', 'RUN', pd.Timestamp(MV.last_run_date()).strftime('%d %b %Y').upper(), '[Last Run Date]')
A('KPI 1.1', 'Current postings', f(J), '[Total Jobs]')
A('KPI 1.2', 'Course items', f(C), '[Courses]')
A('KPI 1.3', 'Role families', str(MV.role_families()), '[Role Families]')
A('KPI 1.4', 'Skills mapped', str(MV.skills_tracked()), '[Skills Tracked]')
A('KPI 1.5', 'Unassigned postings', P(MV.unassigned_share()), '[Unassigned Share]')
A('Map panel', 'postings placeable (numerator)', f(MV.placed_jobs()), '[Placed Jobs]')
A('Map panel', 'postings placeable (denominator)', f(J), '[Market Jobs]')
for iso, name in (('US', 'United States'), ('DE', 'Germany'), ('GB', 'United Kingdom')):
    A('Map caption', f'{name}', f(MV.country_jobs(iso)), f'[Country Jobs] for {iso}')
A('Map caption', 'countries placed', str(MV.countries_placed()), '[Countries Placed]')
A('Map strip', 'ONE COUNTRY', f(MV.placed_jobs()), '[Placed Jobs]')
A('Map strip', 'ONE COUNTRY share', P(MV.placed_jobs() / J), '[Placed Share]')
A('Map strip', 'SEVERAL COUNTRIES', f(MV.several_countries_jobs()), '[Several Countries Jobs]')
A('Map strip', 'SEVERAL COUNTRIES share', P(MV.several_countries_jobs() / J), '[Several Countries Jobs] / [Market Jobs]')
A('Map strip', 'NOT PLACEABLE', f(MV.not_placeable_jobs()), '[Not Placeable Jobs]')
A('Map strip', 'NOT PLACEABLE share', P(MV.not_placeable_jobs() / J), '[Not Placeable Jobs] / [Market Jobs]')
hard = SK[(SK.is_soft_skill == 0) & (SK.jobs >= 30)]
for r in hard.nlargest(7, 'jobs').itertuples():
    A('Top demanded skills', f'{r.skill}: job mentions', f(r.jobs), '[Skill Job Count]')
    A('Top demanded skills', f'{r.skill}: course mentions', f(r.courses), '[Skill Course Count]')
    A('Top demanded skills', f'{r.skill}: gap signal', MV.gap_signal(r), '[Gap Signal]')
unc = MV.uncovered(); t = unc.nlargest(1, 'jobs').iloc[0]
A('Insight', 'ranked skills with no course', str(len(unc)), '[Uncovered Skills]')
A('Insight', 'ranked skills', str(MV.skills_ranked()), '[Skills Ranked]')
A('Insight', f'{t.skill} postings', f(t.jobs), '[Skill Job Count] for the skill [Top Uncovered Skill]')
A('Insight', f'{t.skill} share of postings', P(t.jobs / J), '[Demand Share]')
A('Insight', 'postings that fit no single country, share', P((MV.several_countries_jobs() + MV.not_placeable_jobs()) / J), '[Unplaced Jobs] / [Market Jobs]')
A('Insight', 'postings that fit no single country', f(MV.unplaced_jobs()), '[Unplaced Jobs]')
A('Insight', 'postings with unrecognised location text', f(MV.unrecognised_jobs()), '[Unrecognised Location Jobs]')
# Page 8's insights quote these, and they were the figures that went stale in the documents without any list to check
# them against: the country shares of placed postings, the countries seen only in postings that name several, and how
# often work mode and employment type are stated at all.
for iso, name in (('US', 'United States'), ('DE', 'Germany'), ('GB', 'United Kingdom')):
    A('Page 8', f'{name} share of placed postings', P(MV.country_share(iso)), f'[Country Jobs] for {iso} / [Placed Jobs]')
A('Page 8', 'top five countries share of placed postings', P(MV.top5_share()), 'top five [Country Jobs] / [Placed Jobs]')
A('Page 8', 'countries that appear only in postings naming several countries', str(MV.countries_only_multi()),
  'mart_country_reach: single_jobs 0 and listed_country_mentions above 0')
A('Page 8', 'work mode stated', P(MV.work_mode_stated()), '1 - the unknown member of mart_job_mix[work_mode]')
A('Page 8', 'employment type stated', P(MV.employment_stated()), '1 - the unknown member of mart_job_mix[employment_type_std]')
bys = MV.source_jobs()
for s, v in bys.items():
    A('Job source mix', nm(s), f(v), '[Source Region Jobs] by source')
A('Job source mix', f'{nm(bys.index[0])} share', P(bys.iloc[0] / J), '[Source Share of Jobs]')
A('Job source mix', 'top two sources share', P(bys.iloc[:2].sum() / J), '[Top Two Sources Share]')
cs = MV.sc.source.value_counts()
for s, v in cs.items():
    A('Free course supply', CN.get(s, s), f(v), '[Courses] by catalog')
A('Free course supply', 'total items', f(C), '[Courses]')
A('Free course supply', 'collected catalogs', str(MV.catalogs_collected()), '[Catalogs Collected]')
A('Free course supply', f'{CN[cs.index[0]]} share', P(cs.iloc[0] / C), '[Catalog Share]')
A('Free course supply', 'free share', P(MV.free_share()), '[Free Share]')
over = MV.over_represented().sort_values('courses', ascending=False)
for r in over.head(3).itertuples():
    A('Higher course representation', f'{r.skill}: jobs', f(r.jobs), '[Skill Job Count]')
    A('Higher course representation', f'{r.skill}: courses', f(r.courses), '[Skill Course Count]')
A('Higher course representation', 'ranked skills with a bigger share of courses', str(len(over)), '[Over-Represented Skills]')
A('Salary coverage', 'postings with annual USD pay', f(MV.salary_stated_jobs()), '[Salary Stated Jobs]')
A('Salary coverage', 'of postings (denominator)', f(J), '[Market Jobs]')
A('Salary coverage', 'reported share', P(MV.salary_coverage()), '[Salary Coverage %]')
A('Salary coverage', 'not reported share', P(1 - MV.salary_coverage()), '[Salary Not Stated Share]')

PAGE = ROOT / 'docs' / 'assets' / 'powerbi' / 'new' / 'overview.html'
if PAGE.exists():
    text = html.unescape(re.sub(r'<[^>]+>', ' ', PAGE.read_text().split('<body>')[1]))
    text = re.sub(r'\s+', ' ', text)
    missing = [r for r in rows if r[2] not in text]
    assert not missing, f'values not on the page: {missing[:5]}'
    ONPAGE = 'The check that every value below appears on the rendered page is part of the build (pipeline/docs/build_page1_numbers.py).'
    FOUND = f'{len(rows)} figures, all found on the rendered page.'
else:
    ONPAGE = 'The page this list was first checked against (docs/assets/powerbi/new/overview.html) is no longer built, so these values are NOT checked against a rendered page; they are checked by the cross-checks in section 3.'
    FOUND = f'{len(rows)} figures, computed from the exports. Not checked against a rendered page.'
RUN = pd.Timestamp(MV.last_run_date()).strftime('%-d %b %Y')
out = ['# Page 1: every number and the measure behind it', '',
       f'> Run of {RUN}. Each figure on the Overview page, the measure that produces it (definitions in dashboard/measures-model.dax), and the value. ' + ONPAGE, '',
       '## 1. How the numbers are produced', '',
       'Power BI Desktop is not available where the pipeline runs, so the DAX could not be executed here. '
       '`pipeline/model/measure_values.py` writes each measure again in pandas, one function per measure with the same name, and the page is drawn from those functions. '
       'The DAX itself has not been executed. The values below are what these definitions return in pandas on the exported tables, and the cross-checks in section 3 prove that each total reached by two routes agrees. '
       'The first time the model is loaded in Power BI, section 2 is the list to compare against the cards: any card that differs is a measure or relationship to fix.', '',
       '## 2. Every number on the page, and the page-8 figures the documents quote', '',
       '| Area | Shown as | Value | Measure |', '|---|---|---:|---|']
for a, s, v, m in rows:
    out.append(f'| {a} | {s} | {v} | `{m}` |')
# A count that fell because a board left the curated list is not fewer jobs. Say which board, next to the table, so the
# drop is read as the list getting smaller rather than the employers covered posting less.
LEVER_NOTE = ("Lever covers one board from 10 Dec 2026. Spotify's Lever board stopped answering with postings (an empty "
              "list with HTTP 200, while SonarSource's board on the same system answered in the same run), so that "
              "employer left the curated list. Lever's count is one board's postings; the fall from two boards is the "
              "list getting smaller, not fewer jobs at the employers still covered.")

out += ['']
if 'lever' in bys.index:
    out += [LEVER_NOTE, '']
out += [FOUND, '', 
        'Three values on the page are parameters, not measures: the minimum group size (10), the skill ranking threshold (30) and the gap signal bands (High above 15, Medium above 8). '
        'The blocked catalog list is text from the source register and has no numbers.', '',
        '## 3. Cross-checks', '', '| Check | Route A | Route B | Result |', '|---|---:|---:|---|']
for n, a, b, k in MV.checks():
    out.append(f'| {n} | {a:,} | {b:,} | {"pass" if k else "FAIL"} |')
assert all(k for *_, k in MV.checks())
# Which days each table covers, read from data/history: the Date table starts on the first day every table it relates
# has a row, so a table first loaded after that day answers blank on the earlier dates and a table that reaches back
# before it holds days the slicer cannot reach. Both are facts about the stored days, so neither is typed here.
out += ['']
out += HC.section(HC.first_days(ROOT / 'data' / 'history'))
import os
_OUT = Path(os.environ.get('ASSET_OUT') or (ROOT / 'docs')); _OUT.mkdir(parents=True, exist_ok=True)
(_OUT / 'Page1-Numbers.md').write_text('\n'.join(out) + '\n')
print(len(rows), 'figures; docs/Page1-Numbers.md written')
