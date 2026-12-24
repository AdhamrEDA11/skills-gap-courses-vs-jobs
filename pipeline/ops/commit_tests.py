import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Run the daily run's data tests on a commit, without the warehouse, and say what could not run.

Why. Two commits landed on main on the night of 15 December 2026 that broke the next 01:17 UTC run: 94b232c moved the
measures onto pandas reads that lose the country code NA, and 19e1451 pointed the README at a committed PDF while
leaving its test behind. Both were caught by the daily run's guards, which is the guards working, but they were caught
four hours later on a site that has to stay correct while nobody is watching. This runs the same list on the commit
itself.

What it does. Reads the test list out of `.github/workflows/daily.yml` - the one list, so this cannot drift from the run
it stands in for - runs each test in its own process, and sorts the outcomes:

  PASS      the test ran here and passed
  NOT RUN   the test needs an input a fresh clone does not have (this run's exports, the SQL Server warehouse), so it
            cannot answer here; the reason is printed, and it is not counted as a pass or as a failure
  FAIL      the test ran and something is wrong

Exit 1 only on a FAIL. A test that cannot run must never block a commit for a reason it cannot prove, and the subset that
did run is printed with the count, so the report never implies more than it checked.

  python pipeline/ops/commit_tests.py            run the list, print the three groups and the total
  python pipeline/ops/commit_tests.py --list     print the list it would run
  python pipeline/ops/commit_tests.py --only test_pdf_release test_na_country
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github' / 'workflows' / 'daily.yml'
TIMEOUT = 600

# A test that cannot run here says so in one of these ways. They are about a missing input, never about a wrong answer:
# a missing export file, a missing warehouse driver, a missing table. An assertion about the data is a FAIL.
MISSING = ('FileNotFoundError', "No module named 'pyodbc'", "No module named 'pymupdf'", 'is missing', 'No such file',
           'cannot connect', 'Login failed', 'no rows stored', 'not stored', 'the warehouse')

# Tests that answer only with the run's own exports, stated as the file each one needs. Without them the check they
# perform has nothing to read (the execution audit's planted breaks cannot be caught when every table it reads is
# missing), so they are NOT RUN here and the daily run is where they answer. A test whose input is present and still
# fails is a FAIL: the input is the only thing this list excuses.
NEEDS = {
    'test_execution_audit': 'data/exports/stg_course.csv',
    'test_headline': 'data/exports/stg_course.csv',
    'test_model_guard': 'data/exports/dim_source.csv',
    # a documents test, in the list this now reads: it classifies every export by the load guides, so with no exports
    # it has nothing to classify. Without this it failed here on a fresh clone for an input it cannot have.
    'test_load_docs_classify': 'data/exports/stg_course.csv',
}

# What the daily workflow runs before the test loop. The site write guard compares the tree with a snapshot taken at
# --start; without it the guard cannot compare and says so rather than passing, so it is taken here too.
PREAMBLE = [('tests/test_site_write_guard.py', '--start')]


def tests_from_workflow(path=WORKFLOW):
    """The names in every `for t in ...; do python tests/$t.py; done` line in the daily run, in its order.

    There is more than one list in that workflow: the data tests, and the documents tests the documents step runs. This
    read only the first, so the documents tests were never run on a commit, and on 22 December 2026 a broken notebook
    reached the daily run: tests/test_site_footer.py execs a slice of notebook 06, the stale-copy guard had been added
    inside that slice, and the documents tests died with NameError while commit-tests stayed green. Every list is read
    now, and the two are one list here because they are one run there.
    """
    text = Path(path).read_text(encoding='utf-8')
    names = []
    for line in text.splitlines():
        m = re.search(r'for t in ([^;]+);\s*do python tests/\$t\.py', line)
        if m:
            for name in m.group(1).split():
                if name not in names:
                    names.append(name)
    if not names:
        raise SystemExit(f'commit_tests: no "for t in ..." test loop in {path}, so there is nothing to run. The lists '
                         'live in the daily workflow on purpose: one place, so this cannot drift from the run it stands '
                         'in for.')
    return names


def run(name):
    """(verdict, detail) for one test: PASS, NOT RUN or FAIL."""
    path = ROOT / 'tests' / f'{name}.py'
    if not path.exists():
        return 'FAIL', f'{path} does not exist'
    need = NEEDS.get(name)
    if need and not (ROOT / need).exists():
        return 'NOT RUN', f'it reads {need}, which a fresh clone does not carry'
    try:
        p = subprocess.run([sys.executable, str(path)], cwd=str(ROOT), capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return 'FAIL', f'it did not finish in {TIMEOUT}s'
    if p.returncode == 0:
        return 'PASS', ''
    out = (p.stdout or '') + (p.stderr or '')
    # The last meaningful line names what went wrong; the first MISSING marker decides whether it was an input.
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    tail = lines[-1] if lines else f'exit {p.returncode} with no output'
    if any(marker in out for marker in MISSING):
        return 'NOT RUN', tail[:300]
    return 'FAIL', tail[:300]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args(argv)
    names = tests_from_workflow()
    if a.only:
        unknown = [n for n in a.only if n not in names]
        if unknown:
            raise SystemExit(f'commit_tests: {unknown} are not in the daily list, so this command does not run them')
        names = a.only
    if a.list:
        print('\n'.join(names))
        return 0
    passed, not_run, failed = [], [], []
    for args in PREAMBLE:
        p = subprocess.run([sys.executable, *args], cwd=str(ROOT), capture_output=True, text=True)
        print(f'{"PASS" if p.returncode == 0 else "FAIL":7s} {" ".join(args)}'
              + ('' if p.returncode == 0 else '  ' + ((p.stdout or '') + (p.stderr or '')).strip().splitlines()[-1][:300]))
        if p.returncode != 0:
            failed.append((' '.join(args), 'the step the daily run takes before its test loop'))
    for name in names:
        verdict, detail = run(name)
        {'PASS': passed, 'NOT RUN': not_run, 'FAIL': failed}[verdict].append((name, detail))
        print(f'{verdict:7s} {name}' + (f'  {detail}' if detail else ''), flush=True)
    print('')
    print(f'{len(names)} tests in the daily run\'s list: {len(passed)} passed here, {len(not_run)} could not run here, '
          f'{len(failed)} failed')
    if not_run:
        print('')
        print('Could not run on a fresh clone, so they are neither a pass nor a failure here. The daily run is where '
              'they answer:')
        for name, detail in not_run:
            print(f'  {name}: {detail}')
    if failed:
        print('')
        print('FAILED:')
        for name, detail in failed:
            print(f'  {name}: {detail}')
        return 1
    print('')
    print('no test failed on this commit' + ('' if not not_run else '; the ones above need the run\'s own data'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
