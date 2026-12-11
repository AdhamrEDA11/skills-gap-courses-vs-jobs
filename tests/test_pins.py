"""The daily workflow must not float: pinned requirements, a fixed SQL Server image tag, a fixed runner image. Run: python tests/test_pins.py"""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def test_requirements_are_exact():
    lines = [l.strip() for l in (ROOT / 'requirements.txt').read_text().splitlines() if l.strip() and not l.startswith('#')]
    assert lines and all(re.fullmatch(r'[A-Za-z0-9_.\-]+==\d[\w.]*', l) for l in lines), lines


def test_python_patch_is_pinned():
    """Every workflow names an exact Python patch, never a floating 3.12: 3.12.3 is the version the ubuntu-24.04 image ships."""
    for p in sorted((ROOT / '.github' / 'workflows').glob('*.yml')):
        for v in re.findall(r'python-version:\s*"([^"]+)"', p.read_text()):
            assert re.fullmatch(r'\d+\.\d+\.\d+', v), (p.name, v)


def test_workflow_does_not_float():
    t = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    # Only the places a tag can float are read: the runner image and the container image. A bare
    # '-latest' search also caught `gh release create --latest=false`, which is the flag that keeps the document PDFs
    # from becoming the repository's latest release, so the release step failed a pin test it had nothing to do with.
    for value in re.findall(r'(?:runs-on|image):\s*(\S+)', t):
        assert not value.endswith('-latest'), f'a floating image or runner tag is back: {value}'
    assert re.search(r'mssql/server:2022-CU\d+', t)
    assert 'runs-on: ubuntu-24.04' in t


def _jobs():
    """{job name: its block of text} from daily.yml, so a check can be scoped to the job it is about."""
    t = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    return t, {name: body for name, body in re.findall(r'\n  (\w+):\n(.*?)(?=\n  \w+:\n|\Z)', t, re.S)}


def test_a_red_run_commits_and_deploys_nothing():
    """Every step that commits, pushes or writes outside the repository (the Google sign-in and the Sheet mirror included)
    must wait for a green pipeline and a green test run, and the deploy must wait for a green refresh. Without that, a run
    that dies after notebook 05 wrote part of a day still commits those files and the site deploys them."""
    t, jobs = _jobs()
    assert {'refresh', 'poster', 'deploy', 'notify'} <= set(jobs), sorted(jobs)
    refresh = jobs['refresh']
    steps = [s for s in refresh.split('\n      - ')[1:] if 'name:' in s]
    writers = [s for s in steps if any(k in s for k in ('git commit', 'git push', 'sheet_sync.py --live', 'google-github-actions/auth'))]
    names = [s.split('name:')[1].split('\n')[0].strip() for s in writers]
    assert len(writers) == 4, names        # the data commit, the Google sign-in, the Sheet mirror, the site commit
    for s, name in zip(writers, names):
        head = s.split('\n        run:')[0]
        assert "steps.pipeline.outcome == 'success'" in head, name
        assert "steps.tests.outcome == 'success'" in head, name
    assert "needs.refresh.result == 'success'" in jobs['deploy']
    assert "needs.refresh.result == 'success'" in jobs['poster']   # the poster never runs on a red refresh
    assert 'id: tests' in refresh


def test_no_step_swallows_its_failure():
    """continue-on-error turns a failed push or a poster that will not render into a green run with stale output."""
    t, jobs = _jobs()
    for name, body in jobs.items():
        assert 'continue-on-error' not in body, name
    assert 'continue-on-error' not in t




def _steps(job_body):
    return [s for s in job_body.split('\n      - ')[1:] if 'name:' in s]


def test_a_documents_failure_cannot_lose_the_day():
    """The documents step sits in front of the data commit and the Sheet mirror, so a broken builder there used to throw
    away a good day's data (run 66, 7 December 2026). It must stay non-blocking, the document-currency checks must be
    their own step that only runs when the documents were rebuilt, and no committing step may wait on it."""
    t, jobs = _jobs()
    steps = _steps(jobs['refresh'])
    docs = [s for s in steps if 'Documents and the model diagram' in s]
    assert len(docs) == 1, docs
    assert 'continue-on-error: true' in docs[0], 'the documents step is a gate on publication again'
    doc_checks = [s for s in steps if 'Tests (the documents' in s]
    assert len(doc_checks) == 1, doc_checks
    assert "steps.docs.outcome == 'success'" in doc_checks[0].split('run:')[0], 'the document checks run without a build'
    data_tests = [s for s in steps if 'Tests (the data)' in s]
    assert len(data_tests) == 1 and 'check_pdfs' not in data_tests[0], data_tests
    writers = [s for s in steps if any(k in s for k in ('git commit', 'git push', 'sheet_sync.py --live'))]
    assert writers, 'no committing step found'
    for w in writers:
        assert 'steps.docs' not in w.split('run:')[0], 'a committing step waits on the documents step'


def test_the_model_definition_step_needs_the_exports():
    """build_bim reads this run's exports, so on a day the pipeline skipped it failed the run for having nothing to read."""
    t, jobs = _jobs()
    bim = [s for s in _steps(jobs['refresh']) if 'Model definition (.bim)' in s]
    assert len(bim) == 1, bim
    assert "steps.pipeline.outputs.skipped != 'true'" in bim[0].split('run:')[0], 'the .bim step still runs on a skipped day'


if __name__ == '__main__':
    test_requirements_are_exact(); test_python_patch_is_pinned(); test_workflow_does_not_float()
    test_a_red_run_commits_and_deploys_nothing(); test_a_documents_failure_cannot_lose_the_day()
    test_the_model_definition_step_needs_the_exports(); print('6 tests passed')
