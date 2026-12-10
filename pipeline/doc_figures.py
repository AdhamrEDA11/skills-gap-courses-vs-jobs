"""Every figure a document states must be one the run owns, or the check fails.

`doc_numbers.py` compares the figures it already knows about, and that is its limit: a claim it was never told to read
passes unnoticed. On 10 December 2026 an outside reader found ten contradictions that every existing check had let
through, including a gate tally of 153 that the site itself printed as 148, a salary count of 1,950 against the site's
1,941, and a row-count checklist that named 8,026 rows where the model loads 3,261.

So this is the other half: not "is this figure right" but "does the run own this figure at all". The manifest is the
owner. A figure a document states passes when

  * it is a figure the manifest computes (a total, a share, a gate tally, a table's row count, the model's counts), or
  * it is a figure the site published this run (the site is drawn from the warehouse in the same run, so every figure it
    prints is the run's), or
  * it is listed here with the reason it is not the run's to own: a structural constant, a stated parameter, or a dated
    snapshot the text itself labels as dated.

Anything else fails, naming the file, the line and the figure. Adding a figure to a document therefore means either
deriving it from the manifest or writing down why it is not the run's.

  python pipeline/doc_figures.py           check; exit 1 on any figure the run does not own
  python pipeline/doc_figures.py --show    print the figures the run owns
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_manifest as RM
from salary_policy import ANNUAL_USD_MIN, ANNUAL_USD_MAX

ROOT = Path(__file__).resolve().parents[1]

# The documents that state the run's figures in prose, typed by a person. Generated documents are not listed: every
# figure in them is written by the builder that owns it, so a stale one is a builder fault and the builders are checked
# against the same manifest by doc_numbers.py.
DOCS = ('README.md', 'docs/README.md', 'docs/Dashboard-Page-Spec.md', 'docs/Model-Slicers.md',
        'docs/Page1-Build-Steps.md', 'docs/Power-BI-Dashboard.md', 'docs/Power-BI-Sheet-Load.md',
        'poster/poster.template.html')

# The shape of a figure a document quotes: a number with a thousands separator, or a percentage. A bare small integer is
# not scanned: it is a section number, a count of items in a list, or a threshold the text is stating.
FIGURE = re.compile(r'\b\d{1,3}(?:,\d{3})+\b|\b\d+(?:\.\d+)?%')

# Counts a document spells out in words rather than digits.
WORDS = [(doc, pattern) for doc in DOCS for pattern in ()]
WORD_CLAIMS = (
    ('docs/Power-BI-Dashboard.md', r'the (?P<word>\w+) pages\b'),
    ('docs/Power-BI-Dashboard.md', r'all (?P<word>\w+) pages\b'),
    ('docs/README.md', r'the (?P<word>\w+)-page report\b'),
)

# Figures a document may state that the run does not produce. Every entry carries the reason. A figure that is the
# run's belongs in the manifest instead: this list is for what is not a measurement of the run.
LITERALS = {
    'docs/Page1-Build-Steps.md': {
        f'{ANNUAL_USD_MAX:,}': 'the usable salary range the page states as its own rule',
        f'{ANNUAL_USD_MIN:,}': 'the usable salary range the page states as its own rule',
    },
    'docs/Power-BI-Dashboard.md': {
        f'{ANNUAL_USD_MAX:,}': 'the usable salary range the page states as its own rule',
        f'{ANNUAL_USD_MIN:,}': 'the usable salary range the page states as its own rule',
        '1920': 'the canvas size, a setting the reader types into Power BI',
        '1080': 'the canvas size, a setting the reader types into Power BI',
    },
    'poster/poster.template.html': {},
    'docs/Dashboard-Page-Spec.md': {},
    'docs/Model-Slicers.md': {},
    'docs/README.md': {},
    'README.md': {},
    'docs/Power-BI-Sheet-Load.md': {},
}


def owned(manifest):
    """Every figure the run owns, in the forms a document would print it."""
    out = set()

    def add(value):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, int):
            out.add(f'{value:,}')
            out.add(str(value))
        elif isinstance(value, float):
            out.update({f'{value:g}', f'{value:.1f}', f'{value:.1f}%', f'{value * 100:.1f}%', f'{value:.4f}',
                        f'{value * 100:.2f}%'})
        elif isinstance(value, str) and re.fullmatch(r'[\d.,/%]+', value.strip()):
            out.add(value.strip())

    def walk(value):
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        else:
            add(value)

    for key, value in manifest.items():
        if key in ('site_figures', 'table_rows'):
            continue
        walk(value)
    for rows in manifest.get('table_rows', {}).values():
        add(rows)
    out.update(manifest.get('site_figures', ()))
    return out


def scan(root=ROOT, manifest=None):
    """[(document, line number, figure)] for every figure the run does not own."""
    root = Path(root)
    manifest = manifest or RM.build(root)
    have = owned(manifest)
    problems = []
    for doc in DOCS:
        path = root / doc
        if not path.exists():
            problems.append((doc, 0, 'the document is missing'))
            continue
        allowed = LITERALS.get(doc, {})
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for figure in FIGURE.findall(line):
                if figure in have or figure in allowed:
                    continue
                problems.append((doc, number, figure))
    return problems, manifest


def words(root=ROOT, manifest=None):
    """The counts a document spells out: "the eight pages" against the pages the site publishes."""
    root = Path(root)
    manifest = manifest or RM.build(root)
    problems = []
    for doc, pattern in WORD_CLAIMS:
        path = root / doc
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for hit in re.finditer(pattern, line):
                if hit.group('word') != manifest['pages_word']:
                    problems.append((doc, number, f'{hit.group(0)} (the site publishes {manifest["pages"]} pages)'))
    return problems


def check(root=ROOT):
    problems, manifest = scan(root)
    problems += words(root, manifest)
    return problems, manifest


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--show' in argv:
        _, manifest = scan()
        for figure in sorted(owned(manifest)):
            print(figure)
        return 0
    problems, manifest = check()
    for doc, number, figure in problems:
        print(f'UNOWNED: {doc}:{number}: {figure}')
    if problems:
        print(f'{len(problems)} figure(s) in the documents are not the run\'s (run {manifest["run_date"]}): the manifest '
              'computes a figure or the site publishes it; anything else needs a reason in pipeline/doc_figures.py')
        return 1
    print(f'every figure in the {len(DOCS)} hand-written documents is the run\'s or declared '
          f'(run {manifest["run_date"]}: {len(owned(manifest)):,} figures owned)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
