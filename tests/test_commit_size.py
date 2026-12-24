"""A run that would add more than the ceiling to the repository fails here, before it commits.

On 11 December 2026 the repository was 183 MB, up 104 MB in six days, at 15 to 24 MB a daily commit, and every one of
those days passed every gate: nothing in the pipeline measured what a commit costs. This is that measurement, and it
fails with the files that fill it rather than with a number.

The ceiling sits above today's churn on purpose. It is a tripwire for a jump, and it comes down when the regenerated
binaries stop being committed; a test that failed every run today would be turned off within a week.

Run: python tests/test_commit_size.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import commit_size


def repo():
    """A throwaway git repository with one committed file, so 'what a commit would carry' means something."""
    root = Path(tempfile.mkdtemp())
    run = lambda *a: subprocess.run(['git', '-C', str(root), *a], capture_output=True, text=True, check=True)
    run('init', '-q')
    run('config', 'user.email', 'a@b')
    run('config', 'user.name', 'a')
    (root / 'kept.txt').write_text('one\n', encoding='utf-8')
    run('add', '.')
    run('commit', '-qm', 'init')
    return root, run


def main():
    root, run = repo()
    assert commit_size.changed(root) == [], 'a clean tree reports a change'

    (root / 'kept.txt').write_text('one\ntwo\n', encoding='utf-8')
    rows = commit_size.changed(root)
    assert [p for p, _ in rows] == ['kept.txt'], rows

    (root / 'new.pdf').write_bytes(b'x' * (2 * 1024 * 1024))
    rows = commit_size.changed(root)
    assert [p for p, _ in rows][0] == 'new.pdf', rows
    assert commit_size.total_mb(rows) > 1.9, rows
    assert commit_size.over(rows, limit_mb=30) == '', 'a 2 MB change was reported as over a 30 MB ceiling'
    why = commit_size.over(rows, limit_mb=1)
    assert why, 'a 2 MB change under a 1 MB ceiling was not reported'
    assert 'new.pdf' in why and '1 MB ceiling' in why, why

    # a file the commit would not carry is not counted, so the number is about the commit and not about the disk
    run('add', 'new.pdf')
    assert commit_size.changed(root, tracked_only=True), 'a staged file was not counted'

    # the real tree, at its ceiling: today it fits, and the number is printed so the trend is visible in every run
    rows = commit_size.changed(ROOT)
    why = commit_size.over(rows)
    assert why == '', why
    print(f'ok: a commit over the ceiling is named with its largest files; this tree would add '
          f'{commit_size.total_mb(rows):.1f} MB in {len(rows)} files (ceiling {commit_size.LIMIT_MB} MB)')


if __name__ == '__main__':
    main()
