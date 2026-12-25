"""Every notebook reaches every pipeline module it imports.

On 25 December 2026 the daily run died in notebook 01 with ModuleNotFoundError: No module named 'source_coverage'. The
24 December split (a8bb141) moved the modules into pipeline/collect, warehouse, model, docs, site and ops, and every
module puts those six folders on sys.path itself, so the flat imports between modules still resolve. The notebooks were
left naming pipeline/ alone, so the first import in the first cell of the first notebook failed and the run stopped
before it collected a row: nothing downstream could report it either, because nothing downstream ran.

Rule: the sys.path lines a notebook carries must reach every pipeline module that notebook imports. This replays exactly
those statements, in the order the notebook runs them, with only the notebook's own folder on the path to begin with,
and then asks importlib whether each module the notebook names can be found. No module is executed, so the check needs
nothing but the tree and answers in a second.

  python tests/test_notebook_imports.py
"""
import ast
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / 'notebooks'
PIPELINE = ROOT / 'pipeline'


def local_modules():
    """Every module the pipeline ships, by name: what an import in a notebook has to be able to reach."""
    return {p.stem for p in PIPELINE.glob('*/*.py') if p.stem.isidentifier()}


def code_cells(path):
    """The code cells of a notebook, in order, as source text. A notebook is read as JSON, so no kernel is needed."""
    nb = json.loads(Path(path).read_text(encoding='utf-8'))
    return [''.join(c.get('source') or '') for c in nb.get('cells', []) if c.get('cell_type') == 'code']


def statements(cells):
    """(path statements, imported module names) from the cells, in the order the notebook runs them.

    A cell that does not parse as Python carries an IPython magic, and a magic holds no import and no path line, so it is
    skipped rather than failed: this check is about what the notebook imports, not about how it is written.
    """
    paths, imports = [], []
    for src in cells:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in tree.body:
            segment = ast.get_source_segment(src, node) or ''
            if 'sys.path.insert' in segment:
                paths.append(segment)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports += [a.name.split('.')[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module.split('.')[0])
    return paths, imports


def reachable(path, modules):
    """The pipeline modules this notebook imports that its own sys.path lines cannot reach.

    The replay starts from the notebook's folder alone: the repository's own pipeline folders are taken off the path
    first, so only the lines the notebook carries can make a module reachable. Anything else would let this check pass on
    the environment the test happens to run in, which is not what the run has.
    """
    paths, imports = statements(code_cells(path))
    saved = list(sys.path)
    namespace = {'sys': sys, '_sys': sys, 'ROOT': ROOT, 'Path': Path}
    try:
        sys.path[:] = [str(NOTEBOOKS)] + [p for p in saved if not str(p).startswith(str(ROOT))]
        for segment in paths:
            exec(segment, namespace)
        return [name for name in sorted(set(imports) & modules) if importlib.util.find_spec(name) is None]
    finally:
        sys.path[:] = saved


def main():
    modules = local_modules()
    assert modules, 'no pipeline module was found: the split moved them, and this check reads pipeline/*/'

    # the check must be able to fail. With pipeline/ alone on the path - what every notebook did before the fix - the
    # module that stopped the 25 December run is not reachable, so a notebook that names it is reported.
    saved = list(sys.path)
    try:
        sys.path[:] = [str(NOTEBOOKS), str(PIPELINE)]
        assert importlib.util.find_spec('source_coverage') is None, \
            'source_coverage is reachable from pipeline/ itself, so this check could not catch the 25 December failure'
    finally:
        sys.path[:] = saved

    notebooks = sorted(NOTEBOOKS.glob('[0-9][0-9]_*.ipynb'))
    assert notebooks, 'no notebook was found'
    bad = []
    for nb in notebooks:
        missing = reachable(nb, modules)
        if missing:
            bad.append((nb.name, missing))
    for name, missing in bad:
        print(f'{name}: its sys.path lines do not reach {", ".join(missing)}')
    if bad:
        print(f'{len(bad)} notebook(s) import pipeline modules their own sys.path lines cannot reach: add the six pipeline '
              'folders (collect, warehouse, model, docs, site, ops) to the notebook\'s path lines, the way every module '
              'and pipeline/ops/run.py already do')
        return 1
    print(f'ok: every notebook reaches the pipeline modules it imports ({len(notebooks)} notebooks, {len(modules)} modules)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
