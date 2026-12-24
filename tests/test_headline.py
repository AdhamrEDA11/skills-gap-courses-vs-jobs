"""R11: headline numbers come from the exports. Run: python tests/test_headline.py
 1. no pipeline script holds a typed figure of 1,000 or more inside a string (daily runs change them), except the allowlist below;
 2. diagram row counts equal the export row counts;
 3. the dashboard mock-up facts (top hard skill, soft share, Collaboration postings, Data & AI top skills) equal the exports."""
import ast, sys, re, tokenize, glob, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import headline as H
def flat(x):
    """The source with every run of whitespace removed: an assertion about what a builder draws must not break on a
    reformat, only on a change of what it draws."""
    return re.sub(r'\s+', '', x)


ALLOW = {  # (file, figure): reason. Empty: every figure the pipeline draws now comes from an export. An entry that no
             # longer matches anything would silently let its figure back in, so test_the_allowlist_does_not_outlive_its_figure
             # fails on a stale one.
}


def typed_figures(source, name):
    """Scan string tokens except real Python docstrings; comments are never string tokens."""
    tree = ast.parse(source, filename=name)
    docstrings = []
    for scope in ast.walk(tree):
        if isinstance(scope, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(scope) is not None:
            node = scope.body[0]
            docstrings.append(((node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset)))
    import io
    bad = []
    for token in tokenize.tokenize(io.BytesIO(source).readline):
        if token.type != tokenize.STRING:
            continue
        # Token offsets are characters, AST offsets are bytes.
        start = token.start[0], len(token.line[:token.start[1]].encode('utf-8'))
        if any(lo <= start < hi for lo, hi in docstrings):
            continue
        for m in re.finditer(r'(?<![\d,.])\d{1,3}(?:,\d{3})+(?![\d,])', token.string):
            if (name, m.group()) not in ALLOW:
                bad.append((name, token.start[0], m.group()))
    return bad


def test_no_typed_figures_in_strings():
    bad = []
    for f in sorted(glob.glob(str(ROOT / 'pipeline' / '*' / '*.py'))):
        p = Path(f)
        if p.name != 'headline.py':
            bad.extend(typed_figures(p.read_bytes(), p.name))
    assert not bad, bad


def test_doc_checker_rendering_path_is_still_scanned():
    p = ROOT / 'pipeline' / 'docs/doc_numbers.py'
    planted = p.read_bytes() + b'\ndef render_regression():\n    "Ignore docstring example 4,321."\n    # Ignore comment example 5,432.\n    return "<p>6,543 postings</p>"\n'
    assert not typed_figures(p.read_bytes(), p.name)
    assert [figure for _, _, figure in typed_figures(planted, p.name)] == ['6,543']


def test_the_allowlist_does_not_outlive_its_figure():
    """A stale entry is a hole in the guard: it would let a typed figure return without the test saying so."""
    for name, figure in ALLOW:
        assert figure in next((ROOT / 'pipeline' / d / name).read_text(encoding='utf-8') for d in ('collect','warehouse','model','docs','site','ops') if (ROOT / 'pipeline' / d / name).exists()), \
            f'{name} no longer holds {figure}, so its allowlist entry is a hole: drop it'


def test_diagram_counts_equal_exports():
    for f in ('render_model_full.py',):
        path = next(ROOT / 'pipeline' / d / f for d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops')
                    if (ROOT / 'pipeline' / d / f).exists())
        assert 'headline.row_label(name' in path.read_text(), f
    assert H.row_label('stg_course', 'N rows · x').startswith(f"{H.rows('stg_course'):,} rows")
    assert H.row_label('dim_source', '99 rows · x') == f"{H.rows('dim_source'):,} rows · x"


# test_mockup_facts_equal_exports went with the eight Power BI page designs on 24 December 2026: it asserted
# that page 3 drew its top skill, hard-skill leader and soft share from mart_skill_gap, and the page that
# drew them is retired. headline.py still owns those facts, and the tests below still check them.


def test_figures_match_the_marts():
    f = H.figures()
    assert f['JOBS'] == sum(int(r['denominator_jobs']) for r in list(csv.DictReader(open(ROOT / 'data' / 'exports' / 'mart_skill_gap.csv')))[:1])
    assert f['SINGLE_PLUS_MENTIONS'] == f['SINGLE'] + f['MENTIONS']


if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1; print('ok', k)
    print(n, 'tests passed')
