"""The record a documents rebuild reads must name the commit the run's data landed as.

On 16 December 2026 run 49709566989 committed its data as b2c3351 ("Daily data") and its pages as 7014d6a ("Daily site").
docs/run_stamp.json named b2c3351, correctly: the data commit is the one that identifies the data. The record
pipeline/collect/fetch_run_exports.py writes for a rebuild named 7014d6a, because it looked for "Daily site", so
pipeline/docs/check_stamp_commit.py failed the docs-pdf workflow on a stamp that was right.

This holds the record to the data commit, and to the pages commit only when the run made no data commit at all.

Run: python tests/test_fetch_run_exports.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import fetch_run_exports as F

DATA = 'b2c3351' + '0' * 33
SITE = '7014d6a' + '1' * 33
HEAD = 'f0fb163' + '2' * 33


def commits(*messages):
    return [{'sha': sha, 'commit': {'message': msg}} for sha, msg in messages]


def with_commits(*messages):
    """Point the module at a fake API: one run, and the commits given."""
    def call(path):
        import json
        if '/actions/runs/' in path:
            return json.dumps({'created_at': '2026-12-16T03:23:20Z'})
        if '/commits?' in path:
            return json.dumps(commits(*messages))
        raise AssertionError(f'unexpected path {path}')
    return call


def test_the_data_commit_is_named():
    original = F.call
    F.call = with_commits((SITE, 'Daily site 2026-12-16'), (DATA, 'Daily data 2026-12-16'))
    try:
        got = F.landed_commit('49709566989')
    finally:
        F.call = original
    assert got == DATA, f'the record names {got[:7]}, not the data commit {DATA[:7]}: a stamp naming the data commit '
    print('ok the data commit is the one the record names, even when the pages commit is newer')


def test_the_pages_commit_is_the_fallback():
    original = F.call
    F.call = with_commits((SITE, 'Daily site 2026-12-16'))
    try:
        got = F.landed_commit('49709566989')
    finally:
        F.call = original
    assert got == SITE, f'a run with no data commit should fall back to its pages commit, not {got!r}'
    print('ok a run that made no data commit falls back to the pages commit')


def test_nothing_known_is_empty_not_a_guess():
    original = F.call
    F.call = with_commits()
    try:
        got = F.landed_commit('49709566989')
    finally:
        F.call = original
    assert got == '', f'no commit of either kind should give an empty answer, not {got!r}'
    print('ok no commit of either kind gives an empty answer, which the caller falls back from')


if __name__ == '__main__':
    test_the_data_commit_is_named()
    test_the_pages_commit_is_the_fallback()
    test_nothing_known_is_empty_not_a_guess()
    print('3 tests passed')
