"""The daily workflow must not float: pinned requirements, a fixed SQL Server image tag, a fixed runner image. Run: python tests/test_pins.py"""
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline' / 'ops'))
import workflow_steps as WF  # noqa: E402

STEPS = WF.load('daily.yml')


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
    # Found by id: a step's sentence is prose a reader may rewrite, and a comment that quotes another step's name must
    # not change what this counts (28 December 2026: a new step's comment quoted the data tests' name and this counted two).
    docs = WF.by_id(STEPS, 'docs')['text']
    assert 'continue-on-error: true' in docs, 'the documents step is a gate on publication again'
    docs_head = docs.split('run:')[0]
    assert "steps.tests.outcome == 'success'" in docs_head, \
        'the documents are rebuilt for a day whose data tests failed, so they can describe a day that did not land'
    checks_head = WF.by_id(STEPS, 'docs_tests')['text'].split('run:')[0]
    assert "steps.tests.outcome == 'success'" in checks_head, 'the document checks run on a day whose data tests failed'
    assert 'always()' in checks_head, ('the document checks are skipped when the build before them failed, which is the '
                                       'case they exist for')
    data_tests = WF.by_id(STEPS, 'tests')['text']
    assert 'check_pdfs' not in data_tests, 'the data tests read the documents'
    steps = _steps(jobs['refresh'])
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
    """On 19 December 2026 the run died at the model guard in notebook 04 and the day's raw data went with the runner. Both
    steps that write a replay input were gated on the notebooks step having succeeded; then the three steps that actually
    keep one were gated on ready == 'true' with no always(), and GitHub puts an implicit success() into every condition,
    so a failure still threw the day away after the files had been written. Every step on that path carries always() now,
    the verdict counts what left the runner, and a day with neither input is a red run with the day named."""
    t, jobs = _jobs()
    steps = _steps(jobs['refresh'])

    def head(s):
        return s.split('run:')[0]

    keepers = [s for s in steps
               if 'run: python pipeline/collect/job_raw_backup.py --encrypt' in s or 'run: python pipeline/collect/raw_snapshot.py' in s]
    assert len(keepers) == 2, [s.splitlines()[0].strip() for s in keepers]
    for s in keepers:
        assert 'always()' in head(s), f'a replay-input step still depends on the run reaching it: {s.splitlines()[0].strip()}'
        assert "steps.pipeline.outputs.skipped != 'true'" in head(s), s.splitlines()[0].strip()

    # the steps that keep the inputs outside the runner: the two uploads and the release
    retention = [s for s in steps if 'upload-artifact' in s and ('job-raw-' in s or 'raw-snapshot-' in s)]
    retention += [s for s in steps if 'gh release create' in s and 'raw-' in s]
    assert len(retention) == 3, [s.splitlines()[0].strip() for s in retention]
    for s in retention:
        assert 'always()' in head(s), f'a retention step is skipped after a failure: {s.splitlines()[0].strip()}'
        assert 'ready == \'true\'' in head(s), s.splitlines()[0].strip()

    # the verdict counts what left the runner, not what was written on it
    verdict = [s for s in steps if 'has no replay input outside the runner' in s]
    assert len(verdict) == 1, [s.splitlines()[0].strip() for s in steps if 'replay' in s]
    body = verdict[0]
    assert 'always()' in head(body), 'the replay-input check does not run after a failure'
    for token in ('steps.rawjob_artifact.outputs.artifact-id', 'steps.rawsnap_artifact.outputs.artifact-id',
                  'steps.rawsnap_release.outputs.kept'):
        assert token in body, f'the verdict does not read {token}, so it counts files written on the runner'
    # and the release reads its own asset back, so "kept" is a confirmed asset and not a create that exited 0
    release = retention[-1]
    assert 'gh release view' in release and '.assets[].name' in release, 'the release is not read back'
    assert 'kept=true' in release, 'the release reports nothing the verdict can read'


if __name__ == '__main__':
    test_requirements_are_exact(); test_python_patch_is_pinned(); test_workflow_does_not_float()
    test_a_red_run_commits_and_deploys_nothing(); test_a_documents_failure_cannot_lose_the_day()
    test_the_documents_are_built_once()
    test_the_model_definition_step_needs_the_exports()
    test_the_replay_inputs_do_not_depend_on_the_run_reaching_them(); print('8 tests passed')
