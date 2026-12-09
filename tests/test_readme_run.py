"""The README's run line must follow the run and must not churn: same date, same file, every other line untouched.
Run: python tests/test_readme_run.py"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from readme_run import line_for, minutes, stamp

HEAD = '# Skills Gap: Courses vs Jobs\n\nWhat jobs ask for, against what free courses teach.\n\n'
TAIL = '\n- Live site: https://example.test/\n\n## Folder map\n```\nREADME.md\n```\n'


def repo(date='2026-12-09', generated_at='2026-12-09T00:38:00Z', manifest_run='2026-12-09'):
    """A temp README carrying the line for `date`, and a manifest for `manifest_run`, so nothing real is touched."""
    d = Path(tempfile.mkdtemp())
    readme = d / 'README.md'
    readme.write_text(HEAD + line_for(date, generated_at) + TAIL, encoding='utf-8')
    manifest = d / 'manifest.json'
    manifest.write_text(json.dumps({'run_date': manifest_run, 'generated_at': generated_at}), encoding='utf-8')
    return readme, manifest


def test_the_line_follows_the_run_and_touches_nothing_else():
    readme, manifest = repo(manifest_run='2026-12-10', generated_at='2026-12-10T01:05:00Z')
    new = stamp(readme, manifest, run='2026-12-10')
    assert new and 'from the run of 10 December 2026' in new, new
    assert 'published data generated 2026-12-10T01:05Z' in new, new
    assert readme.read_text(encoding='utf-8') == HEAD + new + TAIL, 'a line other than the run line changed'


def test_the_same_date_leaves_the_file_alone():
    readme, manifest = repo()
    before = readme.read_text(encoding='utf-8')
    assert stamp(readme, manifest, run='2026-12-09') is None, 'the line was rewritten for the date it already names'
    assert readme.read_text(encoding='utf-8') == before, 'the file changed on a quiet day'


def test_a_manifest_from_another_run_supplies_no_timestamp():
    readme, manifest = repo(manifest_run='2026-12-09', generated_at='2026-12-09T00:38:00Z')
    new = stamp(readme, manifest, run='2026-12-11')
    assert new and 'from the run of 11 December 2026' in new, new
    assert 'generated' not in new, 'a stale publish timestamp rode along'


def test_the_sentence_that_makes_the_date_a_check_survives():
    readme, manifest = repo(manifest_run='2026-12-10', generated_at='2026-12-10T01:05:00Z')
    new = stamp(readme, manifest, run='2026-12-10')
    assert new.endswith('is the current run or an earlier one.'), new


def test_a_missing_line_is_a_fault_not_a_rewrite():
    d = Path(tempfile.mkdtemp())
    readme = d / 'README.md'
    readme.write_text(HEAD + TAIL, encoding='utf-8')
    try:
        stamp(readme, d / 'manifest.json', run='2026-12-10')
    except SystemExit:
        pass
    else:
        raise AssertionError('a README with no run line was accepted')
    assert readme.read_text(encoding='utf-8') == HEAD + TAIL, 'the file was rewritten without a line to rewrite'


def test_the_timestamp_quotes_the_minute():
    assert minutes('2026-12-09T00:38:00Z') == '2026-12-09T00:38Z'
    assert minutes(None) is None


if __name__ == '__main__':
    test_the_line_follows_the_run_and_touches_nothing_else(); test_the_same_date_leaves_the_file_alone()
    test_a_manifest_from_another_run_supplies_no_timestamp(); test_the_sentence_that_makes_the_date_a_check_survives()
    test_a_missing_line_is_a_fault_not_a_rewrite(); test_the_timestamp_quotes_the_minute()
    print('6 tests passed')
