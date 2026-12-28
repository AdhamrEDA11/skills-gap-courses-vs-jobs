"""The README's run line must follow the run, must not churn, and must never cost the day its site.
Run: python tests/test_readme_run.py"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
from readme_run import line_for, minutes, stamp, stamp_test_count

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
    new, note = stamp(readme, manifest, run='2026-12-10')
    assert note == 'written', note
    assert 'from the run of 10 December 2026' in new, new
    assert 'published data generated 2026-12-10T01:05Z' in new, new
    assert new.endswith('is the current run or an earlier one.'), new
    assert readme.read_text(encoding='utf-8') == HEAD + new + TAIL, 'a line other than the run line changed'
    assert not list(readme.parent.glob('*.tmp')), 'a temporary file was left behind'


def test_the_same_date_leaves_the_file_alone():
    readme, manifest = repo()
    before = readme.read_text(encoding='utf-8')
    new, note = stamp(readme, manifest, run='2026-12-09')
    assert (new, note) == (None, 'already'), (new, note)
    assert readme.read_text(encoding='utf-8') == before, 'the file changed on a quiet day'


def test_second_publication_on_the_same_day():
    readme, manifest = repo()
    manifest.write_text(json.dumps({'run_date': '2026-12-09', 'generated_at': '2026-12-09T19:12:24Z'}), encoding='utf-8')
    new, note = stamp(readme, manifest, run='2026-12-09')
    assert note == 'written' and '2026-12-09T19:12Z' in new
    assert readme.read_text(encoding='utf-8') == HEAD + new + TAIL
    assert stamp(readme, manifest, run='2026-12-09') == (None, 'already')


def test_a_manifest_from_another_run_keeps_the_old_line():
    """Publish failed, so the manifest still belongs to yesterday: the line keeps its old date rather than take a new
    date with no publish behind it."""
    readme, manifest = repo(manifest_run='2026-12-09', generated_at='2026-12-09T00:38:00Z')
    before = readme.read_text(encoding='utf-8')
    new, note = stamp(readme, manifest, run='2026-12-11')
    assert (new, note) == (None, 'no-manifest'), (new, note)
    assert readme.read_text(encoding='utf-8') == before, 'the line moved without a publish for that run'


def test_a_missing_or_unreadable_manifest_keeps_the_old_line():
    readme, manifest = repo()
    before = readme.read_text(encoding='utf-8')
    manifest.unlink()
    assert stamp(readme, manifest, run='2026-12-12') == (None, 'no-manifest'), 'a missing manifest was accepted'
    assert readme.read_text(encoding='utf-8') == before, 'the line moved with no manifest'
    manifest.write_text('{not json', encoding='utf-8')
    assert stamp(readme, manifest, run='2026-12-12') == (None, 'no-manifest'), 'an unreadable manifest was accepted'
    assert readme.read_text(encoding='utf-8') == before, 'the line moved on an unreadable manifest'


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


def test_the_step_cannot_cost_the_day_its_site():
    """A stamp that fails must leave the run standing: continue-on-error on the step, and the site commit below it
    stages README.md, so the line rides in the day's own commit and a failure leaves the old line in the log."""
    text = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text()
    steps = text.split('\n      - ')
    stamp_step = [s for s in steps if 'Stamp the README with the run it describes' in s]
    assert len(stamp_step) == 1, stamp_step
    assert 'continue-on-error: true' in stamp_step[0].split('run:')[0], 'a failed stamp would fail the run'
    assert 'python pipeline/site/readme_run.py' in stamp_step[0]
    site_commit = [s for s in steps if 'Commit the site and notebooks every day' in s]
    assert len(site_commit) == 1, site_commit
    assert 'git add site notebooks dashboard README.md' in site_commit[0], 'the README would never be committed'


def test_workflow_count_uses_distinct_executed_scripts():
    readme,_=repo()
    readme.write_text('tests/ 39 plain-script tests; the daily workflow runs all 39 of them.\n')
    wf=readme.parent/'.github/workflows/daily.yml'
    wf.parent.mkdir(parents=True)
    wf.write_text('python tests/test_a.py\nfor t in test_a test_b; do python tests/$t.py; done\n')
    assert stamp_test_count(readme, readme.parent)==2
    assert readme.read_text()=='tests/ 2 distinct plain-script tests named by the daily workflow.\n'


def test_general_readme_stays_general():
    readme, _ = repo()
    general = 'tests/          the tests the daily workflow runs\n'
    readme.write_text(general, encoding='utf-8')
    assert stamp_test_count(readme, ROOT) > 0
    assert readme.read_text(encoding='utf-8') == general
    for text in (general * 2, 'tests/ 12 broken count\n', ''):
        readme.write_text(text, encoding='utf-8')
        try:
            stamp_test_count(readme, ROOT)
        except SystemExit:
            pass
        else:
            raise AssertionError('missing, duplicate or malformed test entry accepted')
        assert readme.read_text(encoding='utf-8') == text


if __name__ == '__main__':
    test_general_readme_stays_general()
    test_second_publication_on_the_same_day()
    test_the_line_follows_the_run_and_touches_nothing_else(); test_the_same_date_leaves_the_file_alone()
    test_a_manifest_from_another_run_keeps_the_old_line(); test_a_missing_or_unreadable_manifest_keeps_the_old_line()
    test_a_missing_line_is_a_fault_not_a_rewrite(); test_the_timestamp_quotes_the_minute()
    test_the_step_cannot_cost_the_day_its_site(); test_workflow_count_uses_distinct_executed_scripts(); print('10 tests passed')
