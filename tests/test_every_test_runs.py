"""Every test file the repository ships runs somewhere.

On 25 December 2026 the daily run died on a broken import and four guards that already existed could not have said
anything about it: tests/test_docs_commit_guard.py, tests/test_measure_audit_courses.py, tests/test_readme_links.py and
tests/test_stamp_commit.py are complete unit tests with their own fixtures, added by commits whose messages say they run
on a push (a357606, a24bffe, 56e3f3d, f51f523), and no workflow names any of them. A guard that nothing runs protects
nothing, and nothing in the tree said so: the two lists in daily.yml are the only place a test is named, and a test that
is in neither is invisible rather than failing.

Rule: a tests/test_*.py file that no workflow names is a failure here. Both ways a workflow names one are read - a bare
name in the loop that runs `python tests/$t.py`, and a direct `python tests/<name>.py` - and a commented-out line is not
read at all, because a line the runner never reaches does not run a test.

  python tests/test_every_test_runs.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github' / 'workflows'
TESTS = ROOT / 'tests'

# `python tests/<name>.py` anywhere in a step, and the `for t in <names>; do python tests/$t.py` loop that carries the
# two lists in daily.yml. The loop is read by its names, the direct call by its path.
CALLED = re.compile(r'tests/(test_[A-Za-z0-9_]+)\.py|for t in ([^;]+);\s*do python tests/\$t\.py')


def named():
    """The test files some workflow actually runs, from the workflow text with its comment lines removed."""
    found = set()
    for path in sorted(WORKFLOWS.glob('*.yml')):
        body = '\n'.join(line for line in path.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('#'))
        for match in CALLED.finditer(body):
            if match.group(1):
                found.add(match.group(1))
            else:
                found.update(match.group(2).split())
    return found


def main():
    shipped = {p.stem for p in TESTS.glob('test_*.py')}
    assert shipped, 'no test file was found: this check reads tests/test_*.py'
    wired = named()

    # the check must be able to fail, and it must read both ways a workflow names a test: one test is called directly
    # and one is named in a loop, so a broken parse cannot pass by finding nothing
    assert 'test_pipeline' in wired, 'a test called directly (python tests/test_pipeline.py) was not read'
    assert 'test_history' in wired, 'a test named in a loop (for t in ...; do python tests/$t.py) was not read'

    missing = sorted(shipped - wired)
    for name in missing:
        print(f'{name}: no workflow runs it')
    if missing:
        print(f'{len(missing)} test file(s) are shipped and run nowhere: add each to the list in the workflow that owns '
              'it (daily.yml\'s data tests or its documents tests, or the workflow whose step runs the guard it tests)')
        return 1
    print(f'ok: every test file is run by a workflow ({len(shipped)} files, {len(wired)} names read from the workflows)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
