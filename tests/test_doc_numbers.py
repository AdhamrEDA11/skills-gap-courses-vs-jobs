"""The four documents that describe the run must quote the run's figures (pipeline/docs/doc_numbers.py).

The check exists because nothing compared them: on 9 Dec 2026 the documents still carried the 4 December run's
postings, courses and coverage while every generated figure was current. These tests prove the comparison bites, that
--write makes a stale document current, and that a figure the check cannot find is a failure rather than a pass.
"""
import csv
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import doc_numbers as DN
import run_manifest as RM

# Every figure line the check knows, written with values no run would produce, in the sentence the check looks for.
STALE = {
    'docs/Dashboard-Page-Spec.md': [
        '1. The sample is 1 current postings against 2 courses; 3 of the 4 tracked skills have 30 or more postings.',
        'numbers from the 4 December 2026 run.',
        '1. 1 of 2 postings (50.0%) are placed in one country; 1 (50.0%) are not, mostly a location naming several '
        'countries (1), text no country could be read from (1) and region-only phrases (0).',
        '1. 1 of 2 quality gates passed in the 4 December run.',
        '2. 1 sources reported (all ok); 1 of 2 raw rows (50.0%) survived cleaning.',
        '3. The history holds 1 run dates (1 January to 2 January), so the trend lines show a shape forming, not a trend.',
        'The United States holds 1.0% of placed postings, Germany 2.0%, the United Kingdom 3.0%; the top five hold 4.0%.',
        '5 countries appear only inside postings that list several countries; work mode is stated for 6.0% of postings '
        'and employment type for 7.0%.',
        '2. Only 1 items (9.9%) end in a certificate of completion; every other item either states none or does not say.',
        # 18 December 2026: the page's top-skill sentence now states what the card's measure returns with soft skills
        # hidden, so the fixture carries that shape too, with figures no run would produce.
        "1. With soft skills hidden - the page's default filter - the card's `[Top Skill]` is Recruiting (9,999 "
        "postings, 99.9%), then Generative AI (8,888, 88.8%) and Python (7,777 postings, 77.7%); SQL is at 66.6% "
        "(5,555). Recruiting is a role-family skill (family `hr`) rather than a soft one.",
        # 12 December 2026: figures typed by hand with no rule, passing only because the site's inline SVG coordinates
        # contained those digits. Each is a rule now, so --write keeps them the run's.
        "3. The postings are not one market: Arbeitnow's 1 postings are all in Europe, while Greenhouse's 2 North "
        'American postings are its largest block and 3 of its postings are other or mixed.',
        '2. Hardware, research and engineering is 1.0% of the feed (2) but only 3 postings on Himalayas: the two '
        'pictures disagree.',
        '3. 1 of the 2 family and skill pairs are thinly covered; Data & AI has the most, 3.',
        '1 items carry a certificate of completion (2.0% of the catalogue); the rest state none or do not say.',
        'Only 1 postings state usable annual USD pay (9.9% of the sample)',
        'The path does not close the gap: it covers 1 of the 2 required skills, and the other 3 have no course in the '
        'publishable pool at all',
        '1. Sales and business development holds 1.0% of the unfiltered feed (1 postings) and software development 2.0% '
        '(2).',
        '1. Python (1 postings, 1.0%), Generative AI (2, 2.0%) and APIs (3, 3.0%) lead the technical skills; SQL is at '
        '4.0% (4).',
        '2. Soft skills are 1.0% of all skill mentions, which is why the page hides them by default.',
        '2. AWS appears in 1 postings (1.0%) and 2 courses: a gap index of 1.0, against 2.0 for SQL, which has 3 courses.',
        '3. 11.3% of the feed (2,185 postings) fits no family, so the unclassified group is shown, not hidden.',
        # a skill name with a space: the rule must still find the sentence on a day a multi-word skill ranks first
        '1. 3 skills with 30 or more postings have no course in the catalogue; the largest is Lighthouse Keeping with '
        '1 postings (1.0%).',
    ],
    'docs/Model-Slicers.md': [
        'Per family it equals `mart_family_summary[jobs_all_sources]` in all 1 family rows (2 named plus the '
        'unclassified bucket), 3 in total',
        'All three sum to 1',
        'Supply is market-wide by design (the same 2 courses in the denominator).',
        'only `single_jobs` sums to postings (1 of 2). The listed mentions sum to 3, which is not a posting count.',
        "Checked against the 28 relationships (and the Date table's one) in `pipeline/warehouse/model_rels.py` and the 4 December "
        '2026 exports.',
        '`mart_source_family_skill` (source x family x skill, one row per pair per source in the 4 December 2026 '
        'export, 2 job sources) is kept as history',
        'for every one of the 3 family and skill pairs.',
        '`mart_source_country` (source x country, 4 rows in the 4 December 2026 export, 5 job sources, 6 countries). Its '
        'jobs sum to 7, the same as `mart_country_summary[jobs]`.',
        'with no blanks: 8.0% and 9.0% are the shares of that member and the columns sum to 100%.',
    ],
    'docs/Power-BI-Dashboard.md': [
        'Panel 2 was added after checking the table: `fact_family_path` holds 1 rows across 2 families on the 2020-01-01 '
        'run, and for most families only the last steps.',
        '- 1 of 2 quality gates pass and no blocking gate fails; the three advisory failures are named',
        '| 1 of 2 gates pass and no blocking gate failed | the three that fail are advisory and named, not hidden |',
        'The model has 1 data tables and 2 relationships, plus the calculated `Date` table and its 3: 4 tables and 5 '
        'relationships in all.',
        '- The ranking is partly a board effect: hardware and research is 9.9% of the sample and 3.1% of one board, a '
        'seven point swing.',
        '| What you do with it | Never quote a family share without its board | hardware is 9.9% of the sample and 3.1% '
        'of one board |',
        'which is the tension the rest of the report lives in: 1 postings against 2 courses.',
        '| What this page says | 1 postings meet 2 courses |',
        'a share of 1 is a different claim from a share of 2',
        'Two families hold 1.0% of the unfiltered feed: sales and business development 2.0% and software development '
        '3.0%.',
        'Two families hold 4.0% of the unfiltered feed |',
        # 12 December 2026: this sentence was typed by hand and went stale - the guide said 8.8% while the run said
        # 8.3%, so the documents step died at doc_figures with the line number and the figure, and the day's documents
        # were never committed. It is a rule now, so --write keeps it the run's.
        "- Pay is visible in a usable annual USD figure for 1.0% of postings, and the panels show each posting's own "
        "currency, so they describe a sample of a sample and say so.",
        '- 1.0% of postings fit no family, and the page shows them rather than hiding them, because a hidden bucket '
        'inflates every other share.',
        '| What it is worth | 1.0% fits no family | a classifier that hid them would overstate every other family |',
        '| What it is worth | 1 items (2.0%) carry a certificate | so a recommendation from this report costs a learner time, not money |',
        'The posting sample is not a census: himalayas is read at a fixed depth, the most recent 1 of the 2 records the board reports (3.0%), so its rows are a recency window on that board rather than its total.',
        'without it the 1.0% card is a number a reader has to trust',
        '- The catalogue is built for the technical half: Recruiting is the most asked hard skill at 1.0% and is '
        "taught by 1 of the catalogue's courses.",
        '- The catalogue is deep in cloud, analysis and support, and absent where sales and HR demand sits: Recruiting '
        'is asked for in 1 postings and has no course.',
        '- 34 skills are asked for 30+ times and taught by nothing collected; the largest is Recruiting at 1 postings.',
        '- 1 of the 2 family-skill pairs are thin, so the catalogue is broad and shallow exactly where the demand is '
        'deep.',
        '| What it is worth | 1 of the 2 family-skill pairs are thin | the catalogue is broad and shallow exactly where '
        'the demand is deep |',
        '| 3 | Thin pairs | `[Thin Coverage %]` | `[Thin Coverage Skills]` | of `2` family-skill pairs |',
        'Collaboration is named by 1.0% of postings, and the five most asked skills are all soft: 2.0% of every skill '
        'mention is a soft skill.',
        'Collaboration is named by 3.0% of postings |',
        '| 4.0% of all demand |',
        'The catalogue is 1 items, 2 of them (3.0%) with a certificate, and it states a length only where the source '
        'does.',
        '| 3 items, 4 with a certificate |',
        'Communication sits at 1.0, because it is named in 2.0% of postings and has 3 courses.',
    ],
    'docs/Page1-Build-Steps.md': [
        '    "Total Jobs",            [Total Jobs],            -- 1',
        '    "Courses",               [Courses],               -- 2',
        '    "Unassigned Share",      [Unassigned Share],      -- 0.5000',
        '    "Skills Ranked",         [Skills Ranked],         -- 3',
        '    "Uncovered Skills",      [Uncovered Skills],      -- 4',
        '    "Over-Represented",      [Over-Represented Skills], -- 6',
        '    "Placed Jobs",           [Placed Jobs],           -- 6',
        '    "Several Countries",     [Several Countries Jobs], -- 7',
        '    "Not Placeable",         [Not Placeable Jobs],    -- 8',
        '    "Salary Stated",         [Salary Stated Jobs],    -- 9',
        '    "Gates",                 [Gates Passed Text]      -- Quality gates passed (1/2)',
        'and create the 6 relationships listed in the model section of `DAX-Measures`',
    ],
    'docs/README.md': [
        '| Load the model into Power BI | Loading all 1 tables from the public repository over the Web connector, one CSV '
        'link per table, and setting the 2 relationships. |',
        "checked against the 3 relationships and the last run's exports",
    ],
    'README.md': [
        'tests/ 2 distinct plain-script tests named by the daily workflow.',
    ],
}

# The load guide's checklist states one row count per table; two of them, typed from the wrong file, are two problems.
ROW_LINE = '**7.** Check the row counts in Data view: `dim_source` 1, `stg_course` 2.'
ROW_EXPECTED = 2
# problems: the stale lines that disagree and cannot be rewritten mechanically, plus the Model-Slicers line that
# carries two checks. The planted top-skill line is rewritable, so it counts in the changes below and not here.
EXPECTED = sum(len(v) for v in STALE.values()) + ROW_EXPECTED   # one of the planted lines is rewritable
# one problem per planted line, plus the Model-Slicers line that carries both a dated run label and the relationship
# count (two checks read it), plus the two row counts in the load guide's checklist: 10 + 9 + 1 + 4 + 12 + 2 + 1 + 2


def fixture(tmp):
    """A copy of the run's data files and page-1 numbers, with the four documents carrying the figures above."""
    root = Path(tmp)
    (root / 'docs').mkdir(parents=True, exist_ok=True)
    (root / 'data' / 'history').mkdir(parents=True, exist_ok=True)
    for src in sorted((ROOT / 'data' / 'history').glob('*.csv')):      # every history file the manifest reads
        shutil.copy(src, root / 'data' / 'history' / src.name)
    (root / 'data' / 'published').mkdir(parents=True, exist_ok=True)     # the files the model loads, for the checklist
    for src in sorted((ROOT / 'data' / 'published').glob('*.csv')):
        shutil.copy(src, root / 'data' / 'published' / src.name)
    (root / 'reference').mkdir(parents=True, exist_ok=True)             # the role families the manifest counts
    shutil.copy(ROOT / 'reference' / 'role_families.csv', root / 'reference' / 'role_families.csv')
    # and the contract: since 01dc80c the manifest takes the tables a document may quote from it, not from whatever
    # is on disk, so a fixture without it has no declared key set and every count fails to resolve
    shutil.copy(ROOT / 'reference' / 'model_contract.json', root / 'reference' / 'model_contract.json')
    (root / 'dashboard').mkdir(parents=True, exist_ok=True)             # the model the manifest counts tables in
    shutil.copy(ROOT / 'dashboard' / 'model.bim', root / 'dashboard' / 'model.bim')
    # the run's own catalogue export: two certificates among the publishable providers, and one from a provider whose
    # rows may not be published, which must not be counted
    (root / 'data' / 'exports').mkdir(parents=True, exist_ok=True)
    # the declared set needs a file for every table the model loads, counted from the exports: the ten dimensions the
    # run publishes are the same files, so the fixture gives them an export copy instead of leaving them missing
    for src in sorted((root / 'data' / 'published').glob('dim_*.csv')):
        shutil.copy(src, root / 'data' / 'exports' / src.name)
    (root / 'data' / 'exports' / 'stg_course.csv').write_text(
        'course_key,source,provider,certificate\n'
        'a:1,mit_ocw,MIT OpenCourseWare,No Certificate\n'
        'a:2,mit_ocw,MIT OpenCourseWare,Certificate of Completion\n'
        'b:1,mitx_online,MITx Online,Certificate of Completion\n'
        'c:1,ms_learn,Microsoft Learn,Certificate of Completion\n', encoding='utf-8')
    shutil.copy(ROOT / 'docs' / 'Page1-Numbers.md', root / 'docs' / 'Page1-Numbers.md')
    # the coverage record the sampled-board sentence reads: written here rather than copied, so the fixture does not
    # depend on a run having written data/history/source_coverage.csv into this checkout
    run = max(r['run_date'] for r in csv.DictReader(open(root / 'data' / 'history' / 'pipeline_run.csv',
                                                        newline='', encoding='utf-8')))
    (root / 'data' / 'history' / 'source_coverage.csv').write_text(
        'run_date,source,reported_total,records_read,coverage,share,note\n'
        f'{run},himalayas,122682,7800,sampled,0.0636,a fixed depth of a bigger board\n'
        f'{run},arbeitnow,,4525,full,,read to the end of its list, and it reports no total\n', encoding='utf-8')
    for doc, lines in STALE.items():
        (root / doc).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (root / 'docs' / 'Power-BI-Sheet-Load.md').write_text(ROW_LINE + '\n', encoding='utf-8')
    return root


root = fixture(tempfile.mkdtemp())
manifest = RM.build(root)
assert manifest['postings'] > 0 and manifest['courses'] > 0, manifest


def write_hardware_lines(root, manifest):
    """Put the guide's two hardware lines at this fixture's own figures.

    They were copied from the live guide with the day they were read, 9.9% of the sample and 3.1% of one board, and the
    board share moves: on 13 December 2026 the run's was 2.3% and the swing was eight points, so the fixture reported
    those two lines as stale on top of the 77 it breaks on purpose (79 problems, expected 77, run 49070325832). Raising
    the count would have hidden a real mismatch behind a bigger number, and loosening the rule would have stopped it
    biting. Written from the manifest the fixture just built, the lines are current and the count stays the number of
    lines the fixture deliberately breaks.
    """
    swing = round(manifest['hardware_sample_share'] - manifest['hardware_himalayas_share'])
    guide = root / 'docs' / 'Power-BI-Dashboard.md'
    text = guide.read_text(encoding='utf-8')
    text = re.sub(r'hardware is [\d.]+% of the sample and [\d.]+% of one board',
                  f"hardware is {manifest['hardware_sample_share']}% of the sample and "
                  f"{manifest['hardware_himalayas_share']}% of one board", text)
    text = re.sub(r'hardware and research is [\d.]+% of the sample and [\d.]+% of one board, a \w+ point swing',
                  f"hardware and research is {manifest['hardware_sample_share']}% of the sample and "
                  f"{manifest['hardware_himalayas_share']}% of one board, a {DN.WORDS.get(swing, str(swing))} point "
                  'swing', text)
    guide.write_text(text, encoding='utf-8')


write_hardware_lines(root, manifest)
# a board that reports no total is a record with no total in it, not a crash and not a zero
assert manifest['source_coverage']['arbeitnow']['reported_total'] is None, manifest['source_coverage']
assert manifest['source_coverage']['arbeitnow']['records_read'] == 4525, manifest['source_coverage']

problems, changes = DN.check(root=root)
assert len(problems) == EXPECTED, f'{len(problems)} problems, expected {EXPECTED}:\n' + '\n'.join(problems)
assert not changes, 'a check must not rewrite anything'
assert any('Dashboard-Page-Spec' in p and 'postings' in p for p in problems), problems
assert any('Page1-Build-Steps' in p and 'Placed Jobs' in p for p in problems), problems

problems, changes = DN.check(root=root, write=True)
assert len(changes) == EXPECTED, f'{len(changes)} lines rewritten, expected {EXPECTED}'
problems, _ = DN.check(root=root)
assert problems == [], '\n'.join(problems)

# the figures are the run's, and a second --write has nothing left to do
text = (root / 'docs' / 'Dashboard-Page-Spec.md').read_text(encoding='utf-8')
assert f"The sample is {manifest['postings']:,} current postings against {manifest['courses']:,} courses" in text, text
assert not DN.check(root=root, write=True)[1], 'a document that is current must not be rewritten'

# a sentence the check cannot find is a failure: it cannot vouch for a figure it cannot read
(root / 'docs' / 'Model-Slicers.md').write_text('All three sum to the run\'s total.\n', encoding='utf-8')
problems, _ = DN.check(root=root)
assert any('cannot be found' in p for p in problems), problems

# the manifest refuses to choose between two files that disagree
root2 = fixture(tempfile.mkdtemp())
page1 = root2 / 'docs' / 'Page1-Numbers.md'
# the figure is whatever the run wrote: read it and move it by one, so this stays a test of the disagreement
text = page1.read_text(encoding='utf-8')
m = re.search(r'(\| KPI 1\.1 \| Current postings \| )([\d,]+)( \|)', text)
assert m, 'Page1-Numbers.md has no KPI 1.1 current-postings row to disagree with'
moved = f'{int(m.group(2).replace(",", "")) + 1:,}'
page1.write_text(text[:m.start(2)] + moved + text[m.end(2):], encoding='utf-8')
try:
    RM.build(root2)
except SystemExit as exc:
    assert 'postings' in str(exc), exc
else:
    raise AssertionError('a manifest built from two files that disagree must stop the run')

# the gate tally: the approved reader caveat is accepted, a different count pair and a malformed tally are not
def with_gates(root3, line):
    page = root3 / 'docs' / 'Page1-Numbers.md'
    text = page.read_text(encoding='utf-8')
    m = re.search(r'(\| Header \| Quality gates passed \| )([^|]+)( \|)', text)
    assert m, 'Page1-Numbers.md has no quality-gates row'
    page.write_text(text[:m.start(2)] + line + text[m.end(2):], encoding='utf-8')
    try:
        RM.build(root3)
    except SystemExit as exc:
        return str(exc)
    return None

root3 = fixture(tempfile.mkdtemp())
_g = RM.build(root3)
pair = f"{_g['gates_passed']}/{_g['gates_run']}"
assert with_gates(root3, pair) is None, 'a bare count pair that matches the run must be accepted'
assert with_gates(root3, f'{pair} (counted by the run, not audited)') is None, 'the approved caveat must be accepted'
assert 'quality gates' in (with_gates(root3, f"{_g['gates_passed'] + 1}/{_g['gates_run']}") or ''), \
    'a count pair that disagrees with the run must stop it'
assert 'quality gates' in (with_gates(root3, f'{pair} (audited)') or ''), \
    'an unrecognised suffix must not be read as a tally of the run'

# the record-only path: the write that happens at the data commit, before the documents are rebuilt. It must succeed
# with the previous day's document still in place, and it must not carry that document's figures under this run's name.
# The cross-check it skips runs in the documents step, where docs/ is this run's, so the check is moved and not dropped.
with_gates(root3, f'{pair} (audited)')          # leave a document that disagrees behind, the way a data commit finds one
record = RM.build(root3, cross_check=False)
assert record['run_date'] == _g['run_date'], (record['run_date'], _g['run_date'])
assert record['postings'] == _g['postings'], (record['postings'], _g['postings'])
nulls = [k for k, v in record.items() if v is None]
assert not nulls, f'the record holds an empty figure {nulls}, which no reader of it can use'
assert with_gates(root3, f'{pair} (audited)') is not None, 'the cross-check must still stop the run where it runs'
workflow = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
assert 'run_manifest.py --write --record-only' in workflow, (
    'the data commit no longer writes the record from the run alone, so it will fail against the previous day\'s '
    'documents and leave data/history/run_manifest.json naming yesterday')

# every rule must find its figure in the documents the repository actually carries: on 11 December 2026 the
# model-counts sentence in docs/Power-BI-Dashboard.md was rewritten and the rule kept looking for the old wording, so
# --write refused with "0 lines match the model counts pattern" and the documents step failed without a run stamp. The
# tests above all ran on documents they wrote themselves, so none of them read the real ones.
missing = []
for entry in DN.SPEC:
    text = (ROOT / entry['doc']).read_text(encoding='utf-8')
    hits = list(re.compile(entry['pattern']).finditer(text))
    if not hits and entry['doc'] in DN.FIGURE_FREE:
        continue        # a document that states no figures has nothing for its rule to find, and that is the point
    if len(hits) != 1:
        missing.append(f"{entry['doc']}: {len(hits)} match(es) for the {entry['name']} rule")
assert not missing, ('a rule cannot find its figure in the document it belongs to, so the figure is unchecked: '
                     + '; '.join(missing))

print(f'ok: {EXPECTED} stale figures are reported, --write makes them current, a missing sentence fails, '
      'a manifest whose two sources disagree stops the run, and the gate tally accepts the approved caveat and nothing else')
