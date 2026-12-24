"""The step that commits the last-attempt record must not fail a run over a missing file, and must not break the tree.

Run 48760778074 failed this step with exit 128, a bare git error with no statement of what was wrong. The step carries
the footer's second sentence to the pages, so it has to be as careful as the day's data commit: a clean tree before the
pull, no autostash (8 December 2026), retries, and a check that the pull left no unmerged path. It also has to say what
it could not find rather than dying on a git error, and a missing record must warn rather than fail a job whose alert has
already gone out.

This proves both halves: the step's shape, and what it actually does when the record is there and when it is not.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'daily.yml'
STEP = 'Record the attempt so the site can say why its data stops where it does'


def step():
    """The named step's `run:` block, read out of daily.yml without a YAML library.

    This file used to import a YAML parser. requirements.txt installs none, so in CI the import raised
    ModuleNotFoundError and the step-14 loop died before a single assertion ran: run 48796310833 failed its data tests on
    a missing parser, not on data, while the same file passed on a machine that happened to have one installed. The
    block is found by indentation, which is all this test needs, and the result cannot differ between machines."""
    lines = WORKFLOW.read_text(encoding='utf-8').splitlines()
    for i, line in enumerate(lines):
        if line.strip() == f'- name: {STEP}':
            indent = len(line) - len(line.lstrip())
            block = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                block.append(nxt)
            for j, l in enumerate(block):
                if l.strip() == 'run: |':
                    run_indent = len(l) - len(l.lstrip())
                    out = []
                    for l2 in block[j + 1:]:
                        if l2.strip() and len(l2) - len(l2.lstrip()) <= run_indent:
                            break
                        out.append(l2[run_indent + 2:] if len(l2) > run_indent else '')
                    return {'run': chr(10).join(out)}
            raise AssertionError(f'the step {STEP!r} has no run block')
    raise AssertionError(f'no step named {STEP!r} in the notify job')


def body():
    return re.sub(r'\$\{\{[^}]*\}\}', 'TESTRUN', step()['run'])


b = body()
assert '--autostash' not in b, 'the step autostashes a pull; a conflicting reapply is left in the tree'
assert 'git pull --rebase -X theirs origin main' in b, 'the step does not pull the way the day commit does'
assert '[ ! -f site/last_attempt.json ]' in b, 'the step adds a path without checking the file is there'
assert '::warning::' in b, 'a missing record must warn, not die on a git error'
assert 'git ls-files -u' in b, 'the step does not check that the pull left no unmerged path'
assert 'for i in 1 2 3 4 5' in b, 'the step does not retry a rejected push'


def run(tmp, with_record):
    """Run the step's shell body in a throwaway repo with a local origin. Returns (exit code, output)."""
    origin = Path(tmp) / 'origin.git'
    work = Path(tmp) / 'work'
    subprocess.run(['git', 'init', '-q', '--bare', str(origin)], check=True)
    subprocess.run(['git', 'clone', '-q', str(origin), str(work)], check=True)
    for cmd in (['git', 'config', 'user.email', 'a@b'], ['git', 'config', 'user.name', 'a']):
        subprocess.run(cmd, cwd=work, check=True)
    (work / 'site').mkdir(exist_ok=True)
    # the step rewrites the page's attempt sentence with pipeline/ops/last_attempt.py, so the fixture carries the pipeline:
    # without it the step died on a missing file and this test read that as the step failing with the record present
    (work / 'pipeline').mkdir(exist_ok=True)
    for src in sorted((ROOT / 'pipeline').rglob('*.py')):
        if src.parent == (ROOT / 'pipeline'): continue
        dst = work / 'pipeline' / src.parent.name / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding='utf-8'), encoding='utf-8')
    (work / 'README').write_text('x', encoding='utf-8')
    subprocess.run(['git', 'add', '.'], cwd=work, check=True)
    subprocess.run(['git', 'commit', '-qm', 'init'], cwd=work, check=True)
    subprocess.run(['git', 'branch', '-M', 'main'], cwd=work, check=True)
    subprocess.run(['git', 'push', '-q', 'origin', 'HEAD:main'], cwd=work, check=True)
    if with_record:
        (work / 'site' / 'last_attempt.json').write_text('{"outcome": "failure"}\n', encoding='utf-8')
    env = dict(os.environ, GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL='a@b', GIT_COMMITTER_NAME='a', GIT_COMMITTER_EMAIL='a@b')
    r = subprocess.run(['bash', '-e', '-c', b], cwd=work, capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout + r.stderr)


with tempfile.TemporaryDirectory() as t:
    code, out = run(t, with_record=False)
    assert code == 0, f'a missing record failed the job ({code}): {out}'
    assert '::warning::' in out, out

with tempfile.TemporaryDirectory() as t:
    code, out = run(t, with_record=True)
    assert code == 0, f'the step failed with the record present ({code}): {out}'
    assert 'attempt record pushed' in out, out

print('ok: the attempt-record step warns when the record is missing, commits and pushes it when it is there, and never autostashes')
