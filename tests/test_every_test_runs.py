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

The same lists have a second way to hide a fault: a loop that runs `python tests/$t.py` without recording which name
failed stops at the first failure under the runner's `bash -e`, so every test behind it is never executed and the log
cannot say what else was wrong. The data list learned that on 19 December 2026 and the documents list still had it on
25 December, so every loop in every workflow is held to the same shape here: `failed=''` before it, `|| failed="$failed
$t"` in it, and a line after it that names the files and exits non-zero.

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


# `for t in <names>; do python tests/$t.py<tail>; done` - the tail is what the loop does with a failure
LOOP = re.compile(r'for t in [^;]+;\s*do python tests/\$t\.py(.*)$')


def loop_problems(lines):
    """What is wrong with the test loops in one file's lines: each must record a failure and report the names after it."""
    problems = []
    for i, line in enumerate(lines):
        match = LOOP.search(line)
        if not match:
            continue
        tail = match.group(1)
        before, after = lines[max(0, i - 8):i], lines[i + 1:i + 4]
        where = f'line {i + 1}'
        if '||' not in tail or 'failed' not in tail:
            problems.append(f'{where}: the loop does not record which test failed, so the first failure ends the step '
                            'and every test behind it is never run (no || failed=)')
        if not any(l.strip().startswith("failed=''") for l in before):
            problems.append(f'{where}: nothing clears failed="" before the loop')
        if not any(re.search(r'if \[ -n "\$failed" \]', l) for l in after):
            problems.append(f'{where}: nothing names the failed files after the loop')
    return problems


def triggers_on_its_own(path):
    """True when the workflow starts by itself - a push, a schedule or a pull request - and not only by a manual dispatch."""
    lines = [l for l in path.read_text(encoding='utf-8').splitlines() if not l.lstrip().startswith('#')]
    return any(re.match(r'^  (push|schedule|pull_request):', l) for l in lines)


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
    # the loop shape, over every workflow: the same lists that run the tests must report every failure, not the first
    bad_loop = loop_problems(['          failed=5', '          for t in a b; do python tests/$t.py; done'])
    assert bad_loop and 'does not record' in bad_loop[0], 'this check would not see a loop that swallows its failures'
    good_loop = loop_problems(["          failed=''",
                               '          for t in a b; do python tests/$t.py || failed="$failed $t"; done',
                               '          if [ -n "$failed" ]; then echo "::error::x$failed"; exit 1; fi'])
    assert good_loop == [], good_loop
    loops = [(p.name, i + 1) for p in sorted(WORKFLOWS.glob('*.yml'))
             for i, line in enumerate(p.read_text(encoding='utf-8').splitlines()) if LOOP.search(line)]
    assert len(loops) >= 2, f'the test loops were not found ({loops}): daily.yml runs two lists'
    problems = []
    for name in sorted(WORKFLOWS.glob('*.yml')):
        for problem in loop_problems(name.read_text(encoding='utf-8').splitlines()):
            problems.append(f'{name.name} {problem}')
    for problem in problems:
        print(problem)
    if problems:
        print(f'{len(problems)} test loop(s) would stop at the first failure: give each the failed="" line, the '
              '|| failed="$failed $t" in the loop, and the line after it that names the files and exits non-zero')
        return 1

    # a check that only a dispatch-only workflow runs is not run: check_readme_links was in exactly that position on
    # 25 December 2026 - docs-pdf runs it, and docs-pdf has no trigger but workflow_dispatch, so a push that broke a
    # README link was checked only if someone happened to start a document build by hand
    runners = [path.name for path in sorted(WORKFLOWS.glob('*.yml'))
               if 'check_readme_links' in path.read_text(encoding='utf-8') and triggers_on_its_own(path)]
    if not runners:
        print('pipeline/docs/check_readme_links.py: no workflow that starts by itself runs it (a push, a schedule or a '
              'pull request), so the READMEs are unchecked until someone starts a document build by hand')
        return 1

    print(f'ok: every test file is run by a workflow ({len(shipped)} files, {len(wired)} names read from the workflows), '
          f'every test loop reports each failure ({len(loops)} loops), and the README link check runs on its own '
          f'({", ".join(runners)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
