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


if __name__ == '__main__':
    test_requirements_are_exact(); test_python_patch_is_pinned(); test_workflow_does_not_float(); print('3 tests passed')
