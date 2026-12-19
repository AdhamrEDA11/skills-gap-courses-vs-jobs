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
    """The documents must never be able to cost the day its data (run 66, 7 December 2026), and the checks that judge them
    must be their own step. Since 16 December 2026 the build runs after the data commit, so it cannot hold the data back at
    all; what it must still do is skip a day whose data tests failed, because rebuilding documents for a day that did not
    land is how a document comes to describe a page nobody can read."""
    t, jobs = _jobs()
    steps = _steps(jobs['refresh'])
    docs = [s for s in steps if 'Documents and the model diagram' in s]
    assert len(docs) == 1, docs
    assert 'continue-on-error: true' in docs[0], 'the documents step is a gate on publication again'
    docs_head = docs[0].split('run:')[0]
    assert "steps.tests.outcome == 'success'" in docs_head, \
        'the documents are rebuilt for a day whose data tests failed, so they can describe a day that did not land'
    doc_checks = [s for s in steps if 'Tests (the documents' in s]
    assert len(doc_checks) == 1, doc_checks
    checks_head = doc_checks[0].split('run:')[0]
    assert "steps.tests.outcome == 'success'" in checks_head, 'the document checks run on a day whose data tests failed'
    assert 'always()' in checks_head, ('the document checks are skipped when the build before them failed, which is the '
                                       'case they exist for')
    data_tests = [s for s in steps if 'Tests (the data)' in s]
    assert len(data_tests) == 1 and 'check_pdfs' not in data_tests[0], data_tests
    writers = [s for s in steps if any(k in s for k in ('git commit', 'git push', 'sheet_sync.py --live'))]
    assert writers, 'no committing step found'
    for w in writers:
        assert 'steps.docs' not in w.split('run:')[0], 'a committing step waits on the documents step'


def test_the_documents_are_built_once():
    """One build, and it is the one that ships. Until 16 December 2026 the documents step built and tested a set, then the
    site commit rebuilt them after publish so the PDFs printed the data commit, and the rebuild changed three dashboard
    SVGs. The tests had judged a set nobody shipped and the documents job failed the day by name."""
    t, jobs = _jobs()
    steps = _steps(jobs['refresh'])
    builders = [s for s in steps if 'build_docs.py' in s or 'build_powerbi.py' in s]
    assert len(builders) == 1, [s.split('\n')[0].strip() for s in builders]
    assert 'build_docs.py --force' not in t and 'build_powerbi.py --force' not in t, \
        'a step outside the documents build rebuilds the documents, so the tested set and the shipped set can differ again'
    # the stamp is written before the builders (so the PDFs print the data commit) and again after them (so its digest is
    # the finished tree's). Both writes name the commit the data landed as.
    stamps = [l.strip() for l in t.splitlines() if 'doc_stamp.py --write' in l]
    assert len(stamps) == 2, stamps
    assert all('--commit' in s for s in stamps), stamps


def test_the_model_definition_step_needs_the_exports():
    """build_bim reads this run's exports, so on a day the pipeline skipped it failed the run for having nothing to read."""
    t, jobs = _jobs()
    bim = [s for s in _steps(jobs['refresh']) if 'Model definition (.bim)' in s]
    assert len(bim) == 1, bim
    assert "steps.pipeline.outputs.skipped != 'true'" in bim[0].split('run:')[0], 'the .bim step still runs on a skipped day'



def test_the_replay_inputs_do_not_depend_on_the_run_reaching_them():
    """On 19 December 2026 the run died at the model guard in notebook 04 and the day's raw data went with the runner: both
    steps that keep a replay input were gated on the notebooks step having succeeded, so a failure anywhere after the
    collection threw the day away. They carry always() now, and a day with neither of them is a red run, not a sentence
    on a page."""
    t, jobs = _jobs()
    steps = _steps(jobs['refresh'])
    keepers = [s for s in steps
               if 'run: python pipeline/job_raw_backup.py --encrypt' in s or 'run: python pipeline/raw_snapshot.py' in s]
    assert len(keepers) == 2, [s.split('\n')[0].strip() for s in keepers]
    for s in keepers:
        head = s.split('run:')[0]
        assert 'always()' in head, f'a replay-input step still depends on the run reaching it: {s.splitlines()[0].strip()}'
        assert "steps.pipeline.outputs.skipped != 'true'" in head, s.splitlines()[0].strip()
    verdict = [s for s in steps if 'has no replay input' in s]
    assert len(verdict) == 1, [s.split('\n')[0].strip() for s in steps if 'replay' in s]
    assert 'always()' in verdict[0].split('run:')[0], 'the replay-input check does not run after a failure'


if __name__ == '__main__':
    test_requirements_are_exact(); test_python_patch_is_pinned(); test_workflow_does_not_float()
    test_a_red_run_commits_and_deploys_nothing(); test_a_documents_failure_cannot_lose_the_day()
    test_the_documents_are_built_once()
    test_the_model_definition_step_needs_the_exports()
    test_the_replay_inputs_do_not_depend_on_the_run_reaching_them(); print('8 tests passed')
