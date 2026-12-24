"""How much a run would add to the repository, measured before it commits, so growth is caught the day it happens.

The repository stood at 183 MB on 11 December 2026, up 104 MB in six days, with 15 to 24 MB added by each daily commit.
Almost none of that is source: it is regenerated PDFs and history tables, re-committed in full every day. Nothing measured
it, so the only signal was the number at the top of the repository page.

This measures what the next commit would carry - every file the working tree changed or added, at its current size, which
is what a new blob costs when the file changed - and the test beside it fails the run above a ceiling. The ceiling is a
tripwire, not a target: it sits above today's churn so it does not fail on the current design, and it comes down when the
binaries stop being committed.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import subprocess
from pathlib import Path

LIMIT_MB = 30          # today's daily commits run 15 to 24 MB; this catches a jump, it does not endorse the level


def _git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, check=True).stdout


def changed(root, tracked_only=False):
    """[(path, bytes)] for what a commit would carry: changed tracked files and, unless asked otherwise, new ones."""
    root = Path(root)
    out = _git(root, 'status', '--porcelain', '-z')
    paths, parts, i = [], out.split('\0'), 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        if status.startswith('R') or status.startswith('C'):      # rename: the old path follows the new one
            i += 1
        if status == '??' and tracked_only:
            continue
        paths.append(path)
    rows = []
    for path in paths:
        p = root / path
        if p.is_file():
            rows.append((path, p.stat().st_size))
    return sorted(rows, key=lambda r: -r[1])


def total_mb(rows):
    return sum(n for _, n in rows) / (1024 * 1024)


def over(rows, limit_mb=LIMIT_MB):
    """'' when the change fits, otherwise a sentence naming the ceiling and the files that fill it."""
    mb = total_mb(rows)
    if mb <= limit_mb:
        return ''
    biggest = ', '.join(f'{p} {n / 1048576:.1f} MB' for p, n in rows[:5])
    return (f'this run would add {mb:.1f} MB in {len(rows)} files, over the {limit_mb} MB ceiling for one commit. '
            f'The largest: {biggest}. Growth that size is almost always regenerated files committed in full: publish '
            'them as artifacts or release assets, or make the table append-only, rather than committing them again.')
