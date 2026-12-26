"""Every figure a document states must be one the run owns, or the check fails.

`doc_numbers.py` compares the figures it already knows about, and that is its limit: a claim it was never told to read
passes unnoticed. On 10 December 2026 an outside reader found ten contradictions that every existing check had let
through, including a gate tally of 153 that the site itself printed as 148, a salary count of 1,950 against the site's
1,941, and a row-count checklist that named 8,026 rows where the model loads 3,261.

So this is the other half: not "is this figure right" but "does the run own this figure at all". The manifest is the
owner. A figure a document states passes when

  * it is a figure the manifest computes (a total, a share, a gate tally, a table's row count, the model's counts), or
    the sentence it sits in is one doc_numbers binds to a named key, in which case that key is the only owner it has:
  * it is a figure the site published this run (the site is drawn from the warehouse in the same run, so every figure it
    prints is the run's), or
  * it is listed here with the reason it is not the run's to own: a structural constant, a stated parameter, or a dated
    snapshot the text itself labels as dated.

Anything else fails, naming the file, the line and the figure. Adding a figure to a document therefore means either
deriving it from the manifest or writing down why it is not the run's.

  python pipeline/docs/doc_figures.py           check; exit 1 on any figure the run does not own
  python pipeline/docs/doc_figures.py --show    print the figures the run owns
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_manifest as RM
from salary_policy import ANNUAL_USD_MIN, ANNUAL_USD_MAX

ROOT = Path(__file__).resolve().parents[2]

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
    """{figure: who owns it} in the forms a document would print it.

    The owner is the manifest key that computes the figure (``postings``, ``table_rows[dim_course]``) or the site that
    printed it. Membership is what a document figure is checked against; the label is what makes a failure answerable.
    On 10 December 2026 the load guide printed 8,029 rows for dim_course while the manifest owned 8,031, and the check
    could only say the figure was nobody's: it could not say that two builders were counting two different files for the
    same line. With the label, it can.
    """
    out = {}

    def add(value, label):
        if isinstance(value, bool) or value is None:
            return
        forms = ()
        if isinstance(value, int):
            forms = (f'{value:,}', str(value))
        elif isinstance(value, float):
            forms = (f'{value:g}', f'{value:.1f}', f'{value:.1f}%', f'{value * 100:.1f}%', f'{value:.4f}',
                     f'{value * 100:.2f}%')
        elif isinstance(value, str) and re.fullmatch(r'[\d.,/%]+', value.strip()):
            forms = (value.strip(),)
        for form in forms:
            out.setdefault(form, label)

    def walk(value, label):
        if isinstance(value, dict):
            for key, item in value.items():
                walk(item, f'{label}.{key}' if label else str(key))
        elif isinstance(value, (list, tuple)):
            for i, item in enumerate(value):
                walk(item, f'{label}[{i}]')
        else:
            add(value, label)

    for key, value in manifest.items():
        if key in ('site_figures', 'table_rows'):
            continue
        walk(value, key)
    for table, rows in manifest.get('table_rows', {}).items():
        add(rows, f'table_rows[{table}]')
    for figure in manifest.get('site_figures', ()):
        out.setdefault(figure, 'the site')
    return out


# Documents a builder writes. A figure in one of these is the builder's to own, so a count that disagrees with the
# manifest is reported as a conflict that names the builder and the key, instead of reading like a person typed a wrong
# number. A generated document left out of this map is checked as if a person typed it, which is what happened to
# docs/Power-BI-Sheet-Load.md: its row counts are written by build_load_docs, and the check could not tell.
GENERATED = {}   # the one generated document, Power-BI-Sheet-Load.md, was retired on 24 December 2026

# A table and the count a generated document prints for it: "`dim_course` 8,029".
COUNT_CELL = re.compile(r'`([a-z_][a-z0-9_]*)`\s+(\d{1,3}(?:,\d{3})*|\d+)')


def bound(doc, text, manifest):
    """[(start, end, sentence)] for every sentence in `doc` that doc_numbers binds to named manifest keys.

    `sentence` is what those keys render now. A sentence that no longer matches it is not the run's, whatever its
    figures happen to be: until 11 December 2026 a figure only had to be digits the manifest printed somewhere, so on
    10 December the unclassified sentence said 11.3% of the feed while the run put 11.1% in that row, and it passed
    because an unrelated value printed 11.3. Comparing the sentence is what makes the owner checkable, and it covers the
    counts a sentence spells in words, which no figure scan can see.
    """
    import doc_numbers as DN
    out = []
    for spec in DN.SPEC:
        if spec['doc'] != doc:
            continue
        for hit in re.finditer(spec['pattern'], text, re.DOTALL):
            try:
                rendered = spec['template'].format(**{key: DN.fmt(manifest, key, kind)
                                                      for key, kind in spec['kinds'].items()})
            except KeyError:
                # The run does not compute a key this sentence names, so this sentence has no owner here. doc_numbers
                # fails on the same missing key, so the run cannot be green while it is missing.
                continue
            out.append((hit.start(), hit.end(), rendered))
    return out


def scan(root=ROOT, manifest=None):
    """[(document, line number, what is wrong)] for every figure the run does not own."""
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
        text = path.read_text(encoding='utf-8')
        spans = bound(doc, text, manifest)
        for start, end, rendered in spans:
            written = ' '.join(text[start:end].split())
            if written != ' '.join(rendered.split()):
                problems.append((doc, text.count('\n', 0, start) + 1,
                                 f'the sentence is not what its keys render now. It says "{written}"; the run says '
                                 f'"{rendered}"'))
        for hit in FIGURE.finditer(text):
            if any(start <= hit.start() < end for start, end, _ in spans):
                continue          # the sentence check above owns every figure in a bound sentence
            figure = hit.group(0)
            if figure in allowed or figure in have:
                continue
            problems.append((doc, text.count('\n', 0, hit.start()) + 1, figure))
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


def generated_counts(root=ROOT, manifest=None):
    """[(document, line, message)] for every row count a generated document prints that is not the manifest's.

    This is the check that would have named 10 December's fault in one line: the guide printed 8,029 for dim_course, the
    manifest owned 8,031, and the two numbers came from two files written by two scripts.
    """
    root = Path(root)
    manifest = manifest or RM.build(root)
    rows = manifest.get('table_rows', {})
    problems = []
    for doc, builder in GENERATED.items():
        path = root / doc
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for table, figure in COUNT_CELL.findall(line):
                if table not in rows:
                    continue
                want = f'{rows[table]:,}'
                if figure != want:
                    problems.append((doc, number,
                                     f'{figure} for {table} where the manifest owns {want} (table_rows[{table}]); '
                                     f'{builder} writes this line, so it and run_manifest.table_rows are counting '
                                     f'different files'))
    return problems


def check(root=ROOT):
    problems, manifest = scan(root)
    out = [('UNOWNED', doc, number, figure) for doc, number, figure in problems]
    out += [('UNOWNED', doc, number, figure) for doc, number, figure in words(root, manifest)]
    out += [('CONFLICT', doc, number, text) for doc, number, text in generated_counts(root, manifest)]
    return out, manifest


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--show' in argv:
        _, manifest = scan()
        for figure, label in sorted(owned(manifest).items()):
            print(f'{figure}  <-  {label}')
        return 0
    problems, manifest = check()
    for kind, doc, number, text in problems:
        print(f'{kind}: {doc}:{number}: {text}')
    if problems:
        print(f'{len(problems)} figure(s) in the documents are not the run\'s (run {manifest["run_date"]}): the manifest '
              'computes a figure or the site publishes it; anything else needs a reason in pipeline/docs/doc_figures.py')
        return 1
    print(f'every figure in the {len(DOCS)} hand-written documents is the run\'s or declared '
          f'(run {manifest["run_date"]}: {len(owned(manifest)):,} figures owned)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
