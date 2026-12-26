"""A commit may not carry pages and marts that disagree.

Why this exists: the site commit is the only step that stages site/, and it rebases onto origin/main with `-X theirs`
before every push attempt. That rebase is where one run's pages and another run's marts can end up in the same tree:
when a second run has already pushed its data commit, the rebase takes the remote's data/history and data/published and
keeps our site/ wherever the remote did not touch it. The two page tests run early, in the data tests step, on the tree
as it was before that rebase, so nothing looked again at the bytes about to be pushed.

On 18 December 2026 the served page said 23,302 postings for the day while every stored table said 23,098, and the two
counts sat on surfaces a reader can open side by side. A commit where the page and the table are two different days is
that fault, made permanent.

This is the same comparison the two page tests make, run in the place the tree is final: after the rebase, before the
push. It is not a second copy of them - it runs them - so the rule cannot drift from the checks that already hold the
pages to the marts. A missing test file is a problem, not a pass: a check that cannot run says so.

Run: python pipeline/ops/check_commit_order.py [--root DIR]
Exit: 0 when the pages in this tree are the marts in this tree, 1 otherwise, naming what disagreed.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (file, what it holds together) - the pair that failed on 18 December 2026 and the block beside it
CHECKS = (
    ('tests/test_site_course_commit.py', 'the course cards, prices and free comparison'),
    ('tests/test_site_headline_is_the_model.py', 'the posting headline against the day\'s mart'),
    ('tests/test_site_sources_match_the_model.py', 'the per-source block against the day\'s mart'),
)


def problems(root=None):
    """What disagrees in this tree, as sentences. Empty means the pages and the marts are one day and one figure."""
    root = Path(root or ROOT)
    found = []
    for rel, what in CHECKS:
        path = root / rel
        if not path.exists():
            found.append(f'{rel} is not in this tree, so nothing compared {what}')
            continue
        run = subprocess.run([sys.executable, str(path)], cwd=str(root), capture_output=True, text=True)
        if run.returncode == 0:
            continue
        fails = [ln.strip() for ln in (run.stdout or '').splitlines() if ln.strip().startswith('FAIL')]
        detail = '; '.join(fails) if fails else f'it exited {run.returncode} without naming a check'
        found.append(f'{rel} disagrees: {detail}')
    return found


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = None
    if argv[:1] == ['--root']:
        root = argv[1] if len(argv) > 1 else None
    found = problems(root)
    if found:
        print('the pages and the marts in this tree disagree, so this tree must not be pushed:')
        for f in found:
            print(f'  {f}')
        return 1
    print('ok commit order: the pages in this tree state the marts in this tree, so one commit may carry both')
    return 0


if __name__ == '__main__':
    sys.exit(main())
