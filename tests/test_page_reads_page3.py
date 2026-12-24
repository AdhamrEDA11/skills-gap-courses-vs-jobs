"""Page 3 can be read at a stored day and at a range, and says so where the model has no answer.

Page 3, Skills and pay, had no reader at all: pipeline/site/page_reads.py defined pages 1, 2, 4, 5, 6, 7 and 8, so its nine
visuals could not be read at any selection while every other page could. This holds the new read to three things: it
answers from the measures the model defines rather than from arithmetic invented here, the two visuals that read the
posting-level stg_job say why a stored day cannot answer them instead of returning a number, and a range keeps the
demand side while refusing the supply side it cannot have.

Run: python tests/test_page_reads_page3.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_values as MV  # noqa: E402
import page_reads as PR  # noqa: E402

EARLIEST, LATEST = '2026-12-05', '2026-12-18'
# The page's own visuals, from docs/Dashboard-Page-Spec.md, in the order the reader lists them.
SPEC = ('Top Skill', 'Soft Skill Share', 'Skills Ranked', 'Salary Coverage %', 'Salary Stated Jobs', 'Demand Share',
        'Supply Share', 'Family Demand Share', 'Senior to Entry', 'Salary Mid USD')
fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    shown = str(detail)
    print(f'PASS | {name}' + (f' | {shown}' if shown.startswith('reads') else ''))


def figures(day=None, range_=None):
    sel = MV.select(*range_) if range_ else MV.select(day)
    return {name: (value, source) for name, value, source in PR.read(3, sel)}


check('page 3 is registered, so the reader and the CLI can reach it', 3 in PR.PAGES, sorted(PR.PAGES))

for label, kw in (('earliest day ' + EARLIEST, dict(day=EARLIEST)), ('latest day ' + LATEST, dict(day=LATEST)),
                  ('range ' + EARLIEST + '..' + LATEST, dict(range_=(EARLIEST, LATEST)))):
    got = figures(**kw)
    named = ' '.join(f'{k} {v[1]}' for k, v in got.items())
    for measure in SPEC:
        check(f'{label}: {measure} is answered or refused by name', measure in named, 'no line names that measure')
    for figure in ('soft skill mentions', 'skills ranked (30 or more postings)', 'postings stating pay', 'pay coverage'):
        value = got[figure][0]
        check(f'{label}: {figure} answers', not isinstance(value, str), value)
    # the two that name a member of the market answer with the member and its count, not with a bare number
    for figure in ('most asked skill (the card, with the page\'s soft-skill filter)',
                   'most asked skill, no filter (the measure on its own)', 'largest family-by-skill-family cell'):
        value = got[figure][0]
        check(f'{label}: {figure} names a member and its count',
              isinstance(value, str) and any(ch.isdigit() for ch in value), value)

# The two the posting-level table answers and a stored day cannot: refused, and the refusal names the reason.
for figure in ('senior pay against entry pay', 'pay by family, midpoint'):
    value = figures(day=LATEST)[figure][0]
    check(f'a stored day refuses {figure} instead of inventing it', isinstance(value, str) and 'stg_job' in value, value)

# The measures read are the model's, checked against the tables the model reads rather than against the reader.
import csv  # noqa: E402
with open(ROOT / 'data' / 'history' / 'mart_skill_gap.csv', newline='', encoding='utf-8') as fh:
    rows = [r for r in csv.DictReader(fh) if r['run_date'] == LATEST]
soft = sum(int(r['jobs']) for r in rows if r['is_soft_skill'] == '1')
allm = sum(int(r['jobs']) for r in rows)
got = figures(day=LATEST)
check('soft skill share is soft mentions over every skill mention',
      abs(got['soft skill share of all skill mentions'][0] - round(soft / allm, 4)) < 1e-9,
      f"{got['soft skill share of all skill mentions'][0]} against {round(soft / allm, 4)}")
with open(ROOT / 'data' / 'history' / 'mart_family_summary.csv', newline='', encoding='utf-8') as fh:
    fam = [r for r in csv.DictReader(fh) if r['run_date'] == LATEST]
pay = sum(int(r['usd_salary_jobs']) for r in fam)
jobs = sum(int(r['jobs_all_sources']) for r in fam)
check('pay coverage is the stated-pay postings over every posting',
      got['postings stating pay'][0] == pay and abs(got['pay coverage'][0] - pay / jobs) < 1e-4,
      f"{got['postings stating pay'][0]} and {got['pay coverage'][0]} against {pay} and {pay / jobs}")

# The card the page draws and the sentence beside it must name the same skill: the spec's insight and this read are two
# statements about one figure, and on 18 December 2026 they disagreed (the spec said Python, the measure returns Recruiting).
spec = (ROOT / 'docs' / 'Dashboard-Page-Spec.md').read_text(encoding='utf-8')
if '{top_skill_name}' in spec:
    # The persisted guide has no daily figures. Read its selection from the
    # same day's complete skill mart, independently of the card measure.
    leaders = [row for row in rows if row['is_soft_skill'] == '0']
    spec = spec.replace('{top_skill_name}', max(leaders, key=lambda row: int(row['jobs']))['skill'])
card = figures(day=LATEST)['most asked skill (the card, with the page\'s soft-skill filter)'][0]
top_skill = card.split(':')[0]
check('the page spec\'s top-skill sentence names the skill the card returns', top_skill in spec,
      f'the card returns {top_skill} and the spec does not name it')

# A range keeps the demand side and refuses the supply side: [Supply Share] divides by [Courses].
rng = figures(range_=(EARLIEST, LATEST))
check('a range answers the demand side', not isinstance(rng['its demand share'][0], str), rng['its demand share'][0])
check('a range refuses the supply side and says why',
      isinstance(rng['its supply share'][0], str) and 'Courses' in rng['its supply share'][0], rng['its supply share'][0])

# A day inside the demand tables and outside the course window. fact_course_skill is a HEAVY history table and keeps 14
# days, so an older stored day sits inside mart_skill_gap and outside it: on 19 December 2026 the data-tests step failed
# here because 2026-12-05 had left that window, and the read raised NotStored instead of refusing the figure by name.
import csv as _csv  # noqa: E402
import os  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402


def root_without_course_day(day):
    """A checkout root whose fact_course_skill.csv has no rows for that day, everything else untouched."""
    src = ROOT / 'data'
    dst = Path(tempfile.mkdtemp())
    (dst / 'data' / 'history').mkdir(parents=True)
    shutil.copytree(src / 'published', dst / 'data' / 'published')
    for f in (src / 'history').glob('*.csv'):
        if f.name == 'fact_course_skill.csv':
            with open(f, newline='', encoding='utf-8') as fh:
                rows = list(_csv.reader(fh))
            with open(dst / 'data' / 'history' / f.name, 'w', newline='', encoding='utf-8') as fh:
                _csv.writer(fh).writerows([rows[0]] + [r for r in rows[1:] if r[0] != day])
        else:
            os.symlink(f, dst / 'data' / 'history' / f.name)
    return dst


thin = root_without_course_day('2026-12-05')
got_thin = {name: (value, source) for name, value, source in PR.read(3, MV.select('2026-12-05', root=thin))}
check('a day outside the course window refuses the supply side by name',
      isinstance(got_thin['its supply share'][0], str) and 'fact_course_skill' in got_thin['its supply share'][0],
      got_thin['its supply share'][0])
check('a day outside the course window still answers the demand side',
      not isinstance(got_thin['its demand share'][0], str), got_thin['its demand share'][0])
check('a day outside the course window still names the card\'s skill',
      isinstance(got_thin['most asked skill (the card, with the page\'s soft-skill filter)'][0], str)
      and any(ch.isdigit() for ch in got_thin['most asked skill (the card, with the page\'s soft-skill filter)'][0]),
      got_thin['most asked skill (the card, with the page\'s soft-skill filter)'][0])

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall page 3 read checks passed')
