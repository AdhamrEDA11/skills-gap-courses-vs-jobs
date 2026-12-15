"""A push that changes docs/ must change the stamp in the same push, and the stamp must not move alone.

docs/run_stamp.json records the digest of the committed documents, so it can only describe the set that lands beside it.
Breaking that produced both faults this check exists for:

  * a builder run committed docs/ without re-stamping. Four commits on 14 and 15 December 2026 did (f487084, bd3ec69,
    fd67dc3, 3b5d43e), and the daily run's documents job went red a run later: "76 file(s) hashing fd88bf63 ... the
    committed docs/ holds 76 file(s) hashing a2972c4d".
  * a stamp committed on its own asserts a run for a set it was not written with (run 116).

It reads the commits a push carries and says which files moved, which is all a git range can answer. When it cannot read
the range (a first push, a force push, a missing before sha) it stays quiet: a check that reds honest runs gets switched
off, and then it protects nothing. Data-only pushes touch nothing under docs/, so they are quiet by construction.

  python pipeline/check_docs_commit.py --before <sha> --after <sha>
  python pipeline/check_docs_commit.py                      reads GITHUB_EVENT_BEFORE and GITHUB_SHA
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAMP = 'docs/run_stamp.json'
NULL_SHA = '0' * 40


def changed(before, after, root=ROOT):
    """The paths this push changed, or None when the range cannot be read."""
    if not before or not after or before == NULL_SHA or before == after:
        return None
    run = subprocess.run(['git', 'diff', '--name-only', before, after], cwd=str(root),
                         capture_output=True, text=True)
    if run.returncode != 0:
        return None
    return [line.strip() for line in run.stdout.splitlines() if line.strip()]


def problems(paths):
    """What is wrong with this push, from the paths it touched. None means the range was unreadable."""
    if paths is None:
        return []
    documents = [p for p in paths if p.startswith('docs/') and not p.startswith('docs/pdf/')]
    stamp = STAMP in paths
    rebuilt = [p for p in documents if p != STAMP]
    out = []
    if rebuilt and not stamp:
        shown = ', '.join(rebuilt[:6]) + (f' and {len(rebuilt) - 6} more' if len(rebuilt) > 6 else '')
        out.append(f'docs/ changed in this push and {STAMP} did not, so the stamp cannot describe the set that landed '
                   f'({shown}). Rebuild the documents the way the run does, which writes the stamp last '
                   f'(pipeline/doc_stamp.py --write), and commit the stamp with them.')
    if stamp and not rebuilt:
        out.append(f'{STAMP} changed on its own: a stamp must never be committed without the documents it describes, '
                   'because it asserts a run for a set it was not written with (run 116 did exactly this).')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--before', default=os.environ.get('GITHUB_EVENT_BEFORE') or os.environ.get('BEFORE'))
    ap.add_argument('--after', default=os.environ.get('GITHUB_SHA') or os.environ.get('AFTER'))
    ap.add_argument('--root', default=None)
    a = ap.parse_args(argv)
    paths = changed(a.before, a.after, root=Path(a.root) if a.root else ROOT)
    if paths is None:
        print(f'the stamp guard cannot read the range {a.before or "(none)"}..{a.after or "(none)"}, so it says nothing')
        return 0
    found = problems(paths)
    for p in found:
        print('::error::' + p)
    if not found:
        print(f'the stamp guard read {len(paths)} changed path(s) and the stamp is consistent with them')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
