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
    assert '-latest' not in t.replace('github-pages', ''), 'a floating image or runner tag is back'
    assert re.search(r'mssql/server:2022-CU\d+', t)
    assert 'runs-on: ubuntu-24.04' in t


def test_a_red_run_commits_and_deploys_nothing():
    """Every step that commits, pushes or writes outside the repository (the Google sign-in and the Sheet mirror included)
    must wait for a green pipeline and a green test run, and the deploy must wait for a green refresh. Without that, a run
    that dies after notebook 05 wrote part of a day still commits those files and the site deploys them."""
    t = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    steps = [s for s in t.split('\n      - ')[1:] if 'name:' in s]
    writers = [s for s in steps if any(k in s for k in ('git commit', 'git push', 'sheet_sync.py --live', 'google-github-actions/auth'))]
    names = [s.split('name:')[1].split('\n')[0].strip() for s in writers]
    assert len(writers) == 4, names        # the data commit, the Google sign-in, the Sheet mirror, the site commit
    for s, name in zip(writers, names):
        head = s.split('\n        run:')[0]
        assert "steps.pipeline.outcome == 'success'" in head, name
        assert "steps.tests.outcome == 'success'" in head, name
    assert "needs.refresh.result == 'success'" in t
    assert 'id: tests' in t


if __name__ == '__main__':
    test_requirements_are_exact(); test_python_patch_is_pinned(); test_workflow_does_not_float()
    test_a_red_run_commits_and_deploys_nothing(); print('4 tests passed')
