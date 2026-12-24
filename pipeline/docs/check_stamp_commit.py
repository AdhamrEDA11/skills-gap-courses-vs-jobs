"""The stamp and the released documents must name the same commit for the same run.

Two records of one fact, written in two places, drift apart silently. On 15 December 2026 docs/run_stamp.json named
aefcef5, the head the daily run was dispatched from, while every released PDF named b5fa189, the commit the day's data
landed as: the daily run stamps before its data commit exists, and the docs-pdf rebuild resolves the data commit from the
run's own record. Same run id, same day, two SHAs a reader can put side by side.

The data commit is the one that identifies the data, so that is what both must name. This reads the two records where
both are available and fails when they disagree about the commit for a run. When the run's own record is absent there is
nothing to compare, and it stays quiet rather than guess.

  python pipeline/docs/check_stamp_commit.py
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAMP = 'docs/run_stamp.json'
RECORD = Path('data') / 'exports' / 'published_run.json'


def read(path):
    try:
        return json.loads((Path(path)).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def problems(stamp, record):
    """What disagrees, from the two records. An absent record means nothing to compare, not a fault."""
    if not isinstance(stamp, dict) or not isinstance(record, dict):
        return []
    if not record.get('run_id') or not record.get('sha'):
        return []
    if str(stamp.get('run_id')) != str(record['run_id']):
        # a stamp for another run is the stale-stamp fault, which doc_stamp --check reports; this check is about one
        # run recorded two ways, so it says nothing here rather than two faults for one cause
        return []
    named = str(stamp.get('commit') or '')
    landed = str(record['sha'])
    if not named or named == landed:
        return []
    return [f'{STAMP} names commit {named[:7]} for run {record["run_id"]}, and the run\'s own record says its data landed '
            f'as {landed[:7]}. The data commit is the one that identifies the data, so the stamp must name it: rebuild '
            f'the documents where that record is present (the docs-pdf workflow fetches it) rather than where the run '
            f'was dispatched from.']


def main(argv=None, root=None):
    base = Path(root) if root else ROOT
    stamp = read(base / STAMP)
    record = read(base / RECORD)
    if stamp is None:
        print(f'{STAMP} is missing, so there is nothing to compare')
        return 0
    if record is None:
        print('the run\'s own record is not in this tree, so the stamp commit cannot be compared and nothing is claimed')
        return 0
    found = problems(stamp, record)
    for p in found:
        print('::error::' + p)
    if not found:
        print(f'the stamp and the run\'s record name the same commit for run {stamp.get("run_id")}')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
