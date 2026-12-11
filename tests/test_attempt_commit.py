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
import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'daily.yml'
STEP = 'Record the attempt so the site can say why its data stops where it does'


def step():
    wf = yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))
    for s in wf['jobs']['notify']['steps']:
        if s.get('name') == STEP:
            return s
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
