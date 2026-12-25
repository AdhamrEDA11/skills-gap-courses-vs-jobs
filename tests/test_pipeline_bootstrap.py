"""Every module and notebook puts the same six pipeline folders on sys.path.

On 24 December 2026 pipeline/ became six folders - collect, warehouse, model, docs, site, ops - and every module puts
them on sys.path itself so the flat imports between modules still resolve. The list is copied into every module and every
notebook: 89 copies under pipeline/ and 6 in notebooks/ on 25 December 2026. Nothing checked that the copies agreed.

The 25 December outage was one copy that did not: the notebooks were left naming pipeline/ alone, and the run died at the
first import before it collected a row. A rename, or a seventh folder that reaches most copies and not all of them, fails
the same way: at import time, in whichever module runs first, and the traceback names an import rather than the copy that
disagrees.

Rule: every copy is the same six names, each name is a directory under pipeline/, and no module sits outside them. A
failure names the file and the list it carries, so a reader does not have to go looking for the copy that disagrees.

  python tests/test_pipeline_bootstrap.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ('collect', 'warehouse', 'model', 'docs', 'site', 'ops')
# the line every module carries, and the same line in a notebook cell: `for _d in ('collect', 'warehouse', ...)`
COPY = re.compile(r"for _d in \(([^)]*)\)")


def names(inside):
    return tuple(re.findall(r"'([^']+)'", inside))


def copies():
    """(where, the tuple the file carries) for every copy of the list, in a module and in a notebook."""
    for path in sorted((ROOT / 'pipeline').glob('*/*.py')):
        for match in COPY.finditer(path.read_text(encoding='utf-8')):
            yield path.relative_to(ROOT), names(match.group(1))
    for path in sorted((ROOT / 'notebooks').glob('[0-9][0-9]_*.ipynb')):
        notebook = json.loads(path.read_text(encoding='utf-8'))
        for cell in notebook.get('cells', []):
            if cell.get('cell_type') != 'code':
                continue
            for match in COPY.finditer(''.join(cell.get('source') or '')):
                yield path.relative_to(ROOT), names(match.group(1))


def main():
    found = list(copies())
    # the check must see the copies it exists for: a broken parse would otherwise pass having read nothing
    assert len(found) > 50, f'only {len(found)} copies of the sys.path list were found, so the parse is broken'

    problems = [f'{where}: its sys.path line lists {got}, not {FOLDERS}'
                for where, got in found if got != FOLDERS]

    for folder in FOLDERS:
        if not (ROOT / 'pipeline' / folder).is_dir():
            problems.append(f'pipeline/{folder} is in the list every module carries and is not a directory, so every '
                            f'import of a module in it fails')
    for directory in sorted(p for p in (ROOT / 'pipeline').iterdir() if p.is_dir()):
        if directory.name not in FOLDERS and any(directory.glob('*.py')):
            problems.append(f'pipeline/{directory.name} holds python modules and is not one of the six, so no copy of '
                            f'the sys.path list reaches them')
    strays = sorted(p.name for p in (ROOT / 'pipeline').glob('*.py'))
    if strays:
        problems.append(f'pipeline/{strays[0]} sits outside the six folders and no copy of the sys.path list reaches '
                        f'it: {" ".join(strays)}')

    for problem in problems:
        print(problem)
    if problems:
        print(f'{len(problems)} problem(s) with the pipeline sys.path list: every copy has to carry the same six '
              'folders, and each of them has to exist')
        return 1
    print(f'ok: {len(found)} copies of the sys.path list carry the same six folders, and all six exist')
    return 0


if __name__ == '__main__':
    sys.exit(main())
