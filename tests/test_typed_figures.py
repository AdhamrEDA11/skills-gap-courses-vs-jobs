"""No figure typed into a rendering template.

The 36-row label in render_model_full.py, "46 gates pass" in the pipeline diagram, "7.9% of postings" and "783 state none"
in the Power BI document were all numbers someone typed into a template once; the generator never changed, so no
comparison with its own output ever noticed that the run had moved on.

Rule: in the text a rendering template or builder produces, a numeric literal that is not a design constant is a failure.
Design constants are listed in ALLOW below, each with the reason it is one. There is no known-defect category and no budget:
a figure the run owns is computed from the run, or the sentence goes. Add an ALLOW entry only for a number that is part of
the design (a section number, a threshold named in the same file's query, a geometry value), and say why.
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Only a builder that is in the tree: render_model1.py and build_page1_numbers.py were retired (the page-one document
# went on 24 December 2026) and stayed here, where a missing target was skipped rather than reported.
TARGETS = ['pipeline/docs/build_poster.py', 'pipeline/model/render_model_full.py',
           'pipeline/model/build_pipeline_canvas.py', 'pipeline/model/build_drawio.py',
           'pipeline/model/build_diagrams.py', 'pipeline/docs/build_powerbi.py',
           'pipeline/docs/build_master.py', 'pipeline/docs/build_docs.py',
           'notebooks/06_site_and_docs.ipynb', 'poster/poster.template.html']

NUM = re.compile(r'(?<![\w.#/-])(\d[\d,]*\.\d+|\d{1,3}(?:,\d{3})+|\d{2,})(%?)(?![\w-])')
COUNT = re.compile(r'(?<![\w.#/-])(\d+)\s+(?!(?:of|to|or|and|in|on|at|px|pt|mm|h)\b)[A-Za-z]{3,}')   # any count of anything: '6 probed', '4 catalogs'


def prose(s):
    """The reader-visible text of one string literal: tags, CSS and placeholders out."""
    s = re.sub(r'<style.*?</style>|<script.*?</script>', ' ', s, flags=re.S)
    s = re.sub(r'<[^>]*>', ' ', s)
    s = re.sub(r'[\w:-]+="[^"]*"?', ' ', s)           # attribute assignments of a tag split across literals
    s = re.sub(r'\b[MLCZ]\d[\d.,\s LMCZz-]*', ' ', s)    # svg path data
    s = re.sub(r'\{[^{}]*\}', ' ', s)
    s = re.sub(r'[\w-]+\s*:\s*[^;"]*;', ' ', s)
    if not re.search(r'[A-Za-z]{4,}', s):
        return ''
    return s


def literals(rel):
    p = ROOT / rel
    if rel.endswith('.html'):
        yield 0, p.read_text()
        return
    if rel.endswith('.ipynb'):
        cells = json.loads(p.read_text())['cells']
        src = '\n'.join(''.join(c['source']) for c in cells if c['cell_type'] == 'code')
    else:
        src = p.read_text()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            yield n.lineno, n.value


def hits(rel):
    for line, s in literals(rel):
        p = prose(s)
        if not re.search(r'[A-Za-z]{4,}', p):
            continue
        for rx in (NUM, COUNT):
            for m in rx.finditer(p):
                yield rel, m.group(0), p[max(0, m.start() - 40):m.end() + 40].replace('\n', ' ')


# (file regex, context regex, reason). The context regex must match the 80 characters around the literal.
ALLOW = []


def allow(files, context, reason):
    ALLOW.append((re.compile(files), re.compile(context), reason))

allow(r'build_poster|render_model|build_drawio|build_pipeline_canvas', r'--window-size=|arcSize=|;size=\d|strokeWidth=|fontSize=|opacity=|lifelinePerimeter',
      'rendering geometry: browser window size and drawing-style attributes, not text a reader sees')
allow(r'build_poster', r'page is 1800 x 1500|CSS px and the PNG is captured',
      'the fixed CSS page size the poster is rendered at, stated in the builder so the two output sizes can be checked: rendering geometry, not a figure of the run')
allow(r'render_model', r'\+ \d+ more columns', 'placeholder the card() function overwrites from the model contract before drawing')
allow(r'build_pipeline_canvas', r'notebooks 01 to 06|Notebook 0[45] raises',
      'notebook numbers: the names of the six notebooks in the repository, fixed by their file names')
allow(r'build_drawio|build_diagrams', r'canvas is 900 units|about 0\.2 mm|6\.5 pt|16 x 9 mini glyph',
      'drawing scale stated in the module docstring: canvas width and unit size are the design of the diagram builder')
allow(r'build_diagrams', r'04  Quality gates', 'figure number in the diagram title')
allow(r'build_diagrams', r'cron 00:17 UTC', 'the first slot in .github/workflows/daily.yml; tests/test_readme_run and the workflow own it')
allow(r'build_diagrams', r'403 to automated|403 on robots|returns 403|403 with its|403, approved|405, no published|200, no key|'
                         r'Public JSON API, 100 per page|Public JSON, 300 per page',
      'HTTP status or page size a source documents or returned when its terms were read (SOURCES-AND-TERMS.md), part of the source register, not of a run')
allow(r'build_powerbi', r'WEEKNUM|run_date\] \) \), 12, 31|DATE \(|CALENDAR', 'DAX date-table arithmetic: week numbering system and the last day of the year')
allow(r'build_powerbi', r'40 or more|40 h', 'the open top bucket of the course-length bands, fixed by the band definition in the mart SQL')
allow(r'build_powerbi', r'### \d+\.\d+ |in \d\.\d|from \d\.\d|Paste the query from', 'section numbers of the generated document and the references to them')
allow(r'.', r'\d+\+ (postings|placed|times)|Families with 30\+|>= 30\b|threshold \(30\)|minimum group size \(10\)|\b30\+',
      'the posting-count floor (MIN_JOBS = 30) and minimum group size (10) the pages apply; they are the design thresholds stated beside the query that applies them')
allow(r'build_page1_numbers', r'High above 15, Medium above 8|skill ranking threshold|gap signal bands',
      'the gap-signal bands and thresholds the page applies: design constants')
allow(r'build_powerbi|build_diagrams', r'index of 40\+, amber 20 to 40|index of 3\.0|asked for 30\+|under 5 courses|over 45 days|of 12\b',
      'thresholds and top-N the pages apply (gap-index bands, thin coverage under 5 courses, 45-day advisory ceiling, top 12), or an illustration of the index')
allow(r'build_powerbi|build_diagrams', r'0\.5%|0\.005', 'the gap-index supply floor, defined in the mart SQL and named in [Gap Floor]')
allow(r'build_powerbi', r'Dec 2026', 'an example of the date label format, not a figure')
allow(r'build_powerbi|build_load_docs', r'### \d\.\d|Paste the query|in \d\.\d|2\.\d|3\.\d', 'section numbers of the generated document')
allow(r'build_load_docs', r'Encoding = 65001|60 requests an hour', 'the UTF-8 code page in the M query, and the unauthenticated rate limit GitHub documents')
allow(r'build_master', r'<(rect|text) x=', 'SVG attribute coordinates')
allow(r'build_docs', r'run 79 failed', 'a dated incident record (run id) kept in the document, not a figure of the current run')
allow(r'build_page1_numbers', r'from 10 Dec 2026|HTTP 200', 'a dated event about a source and an HTTP status the source returned, recorded as history')
allow(r'06_site_and_docs', r'\(403|403 to automated|403\)', 'HTTP status a blocked catalogue returned when its terms were read (SOURCES-AND-TERMS.md): the source register, not a run')
allow(r'06_site_and_docs', r'CC BY-NC-SA 4\.0', 'the licence version, part of its name')
allow(r'06_site_and_docs', r'select top \d+|top \d+ |salary_min|10,000 or over 1,000,000|Top \d+ |top \d+ skills|\(top \d+',
      'display limits and the salary sanity bounds, written in the query beside the sentence that states them')
allow(r'06_site_and_docs', r'year_taught>=2015|2015 on|duration_hours<\d+|jobs>=\d+|family_jobs>=\d+|demand_share>=0\.08|substring\(posted_at|varchar\(10\)|'
                          r'10\+ courses|at least 5 postings|under 30 postings|10 or more postings|30 or more postings|than 5 courses|top 12|0\.5%',
      'thresholds and bands the queries on the page apply (written in the SQL beside the sentence), the first year the catalogue dates, and the gap-index supply floor')
allow(r'06_site_and_docs', r'Notebook 0[45]|notebook 0[45]', 'notebook file numbers')
allow(r'06_site_and_docs', r'<rect x=|width="100%"', 'SVG and HTML layout attributes')
allow(r'06_site_and_docs', r'Middle 50%', 'the definition of the interquartile range band')
allow(r'06_site_and_docs', r'about 40 courses', 'what the source register recorded when the catalogue was probed (low value, not collected); a dated note, not a run figure')
allow(r'poster.template', r'2 Dec 2026', 'the project start date on the poster timeline')
allow(r'build_pipeline_canvas', r'PNG at 1600 px', 'output width of the canvas image: rendering geometry')
allow(r'build_drawio', r'font-weight:700', 'CSS weight in a drawio label style')
allow(r'.', r'\b(order by|group by|then|else|end|when|where|desc|asc)\b|is_soft_skill=\d|\d desc|=\d order',
      'SQL: column ordinals in ORDER BY and 0/1 flags, in a query shown or run by the builder')
allow(r'.', r'(?i)(section|page|block|blocks|notebook|figure|step) \d|\d (data model|build|numbers|with the measure|first|prove|tell|attach|has the table|means free)',
      'a reference to a numbered section, page, block or notebook, or the gap-index definition (above 1 means under-served)')
allow(r'build_powerbi|06_site_and_docs', r'^\s*\d (Model|Market|Families|Demand|Supply|Gap|Paths|Coverage|Health|Countries|Time|Role|Skill|Course|Trends)',
      'page and folder numbers in the navigation: the order of the pages, which the page list defines')
allow(r'build_diagrams', r'4 calls a day', 'the call budget the collector for that source is written to; stated in its source note')
allow(r'build_powerbi|build_load_docs', r'= 0 where', 'the 0/1 value of the metadata_published flag')


def main():
    # the scan must see what it exists to catch
    for planted in ('Pay is stated by 7.9% of postings', '36 rows · coverage path', '46 gates pass', 'about 783 state none',
                    '<p>It covers 45 of the 162 skills</p>', 'a 6 probed, blocked'):
        p = prose(planted)
        assert NUM.search(p) or COUNT.search(p), f'the scan would not see a typed figure in {planted!r}'
    assert not (NUM.search(prose('<rect x="18" y="64" width="120"/>')) or COUNT.search(prose('<rect x="18"/>')))

    # A target that is not in the tree is a failure, not a skip: render_model1.py and build_page1_numbers.py were
    # retired and stayed in this list, so the check went on passing over two files it never read (25 December 2026).
    missing = [rel for rel in TARGETS if not (ROOT / rel).exists()]
    assert not missing, ('a target this check scans is not in the tree, so the check would pass over a file it never '
                         'read: ' + ', '.join(missing))

    bad = []
    for rel in TARGETS:
        for f, lit, ctx in hits(rel):
            if not any(a.search(f) and b.search(ctx) for a, b, _ in ALLOW):
                bad.append((f, lit, ctx))
    if bad:
        for f, lit, ctx in bad[:60]:
            print(f'TYPED FIGURE {f}: {lit!r} in "...{ctx}..."')
        print(f'{len(bad)} numeric literal(s) in rendering templates are not design constants: compute them from the run, '
              'remove the sentence, or (for a real design constant) add an ALLOW entry with its reason')
        return 1
    print(f'ok: no figure typed into a template ({len(TARGETS)} templates and builders scanned, {len(ALLOW)} design-constant rules)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
