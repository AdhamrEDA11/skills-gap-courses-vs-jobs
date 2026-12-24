"""A footer line that names a run must survive that run's own conclusion.

On 16 December 2026 the live page read "Documents built from the 2026-12-16 data (run 49709566989)" while that run's
documents job had failed its own check and the PDFs a reader downloads had been rebuilt by docs-pdf run 49734365067 at
06:23 UTC. Two separate faults put it there, and both are tested here:

  * the line was written by the documents step, before the run knew how its documents job ended, and nothing rewrote it
    when the job failed;
  * site/last_attempt.json had lost the failure entirely, because the 05:47 slot's no-refresh run overwrote the day's
    record with documents_conclusion "skipped" - which reads like an answer and is not one.

Run: python tests/test_documents_note.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAMP = {'run_id': '49709566989', 'run_date': '2026-12-16', 'commit': 'b2c3351', 'data_cutoff': '2026-12-16',
         'built_at': '2026-12-16T04:02:55Z', 'complete': True}
LINE = 'Documents built from the 2026-12-16 data (run 49709566989).'
PAGE = ("<html><body><p>Data collected 2026-12-16. <span id='attempt'>Last refresh attempt: 16 December 2026, "
        "04:06 UTC, the refresh job succeeded but the documents job failed (run 49709566989). </span> "
        f"<span id='docstamp'>{LINE}</span></p></body></html>")


def tree(record):
    """A throwaway repository shaped like the one the notify job commits in."""
    root = Path(tempfile.mkdtemp())
    (root / 'pipeline').mkdir()
    for name in ('ops/last_attempt.py', 'docs/doc_stamp.py'):
        (root / 'pipeline' / Path(name).parent).mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / 'pipeline' / name, root / 'pipeline' / name)
    (root / 'docs').mkdir()
    (root / 'docs' / 'run_stamp.json').write_text(json.dumps(STAMP), encoding='utf-8')
    (root / 'site').mkdir()
    (root / 'site' / 'index.html').write_text(PAGE, encoding='utf-8')
    if record is not None:
        (root / 'site' / 'last_attempt.json').write_text(json.dumps(record), encoding='utf-8')
    return root


def call(root, code):
    # The modules live in pipeline/ops and pipeline/docs now, so the throwaway tree needs them on the path explicitly:
    # an inherited PYTHONPATH would otherwise import the real repository's copies and write to the real site.
    import os
    env = {'PATH': os.environ.get('PATH', ''), 'PYTHONPATH': os.pathsep.join(
        str(root / 'pipeline' / d) for d in ('ops', 'docs', 'collect', 'warehouse', 'model', 'site'))}
    proc = subprocess.run([sys.executable, '-c', code], cwd=root / 'pipeline', capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    return proc.stdout.strip()


def page(root):
    return (root / 'site' / 'index.html').read_text(encoding='utf-8')


def failed_documents(repair=None):
    record = {'run': '49735334800', 'outcome': 'no refresh needed', 'refresh': 'skipped',
              'refresh_conclusion': 'skipped', 'attempted_at_display': '16 December 2026, 06:30 UTC',
              'data_through': '2026-12-16', 'documents_conclusion': 'failure',
              'documents_conclusion_run': '49709566989', 'documents_repair': repair,
              'last_publication': {'run': '49709566989', 'run_date': '2026-12-16',
                                   'run_url': 'https://github.com/x/actions/runs/49709566989'}}
    return record


def a_failed_documents_job_is_not_credited_with_the_set():
    root = tree(failed_documents())
    note = call(root, 'import last_attempt;print(last_attempt.documents_note())')
    assert "failed its own check" in note, note
    assert 'rebuilt' not in note, f'a rebuild is claimed that nothing recorded: {note}'
    changed = call(root, 'import last_attempt;print(",".join(last_attempt.stamp_documents()))')
    assert changed == 'index.html', changed
    body = page(root)
    assert "That run's documents job failed its own check" in body, body
    # the line itself still says what the bytes are; the note beside it says what became of the build
    assert LINE in body, body
    # and the restamp is idempotent: a second pass changes nothing, so the commit step cannot fight itself
    again = call(root, 'import last_attempt;print(",".join(last_attempt.stamp_documents()))')
    assert again == '', f'the second restamp rewrote the page again: {again}'
    assert page(root).count('docstamp_note') == 1, page(root)


def a_repair_names_both_runs():
    repair = {'run': '49734365067', 'at': '2026-12-16T06:23:00Z', 'at_display': '16 December 2026, 06:23 UTC',
              'after_run': '49709566989', 'kind': 'pdf'}
    root = tree(failed_documents(repair))
    call(root, 'import last_attempt;last_attempt.stamp_documents()')
    body = page(root)
    assert "That run's documents job failed its own check" in body, body
    assert 'rebuilt at 16 December 2026, 06:23 UTC by run 49734365067' in body, body


def a_failure_about_another_run_is_not_attached_to_this_one():
    # the page names run 49709566989; a failure recorded for a different run says nothing about the set on this page
    record = failed_documents()
    record['documents_conclusion_run'] = '49999999999'
    root = tree(record)
    note = call(root, 'import last_attempt;print(last_attempt.documents_note())')
    assert note == '', f'a note was attached to a run it is not about: {note}'
    assert 'docstamp_note' not in page(root), page(root)


def a_clean_run_takes_the_note_away():
    root = tree(failed_documents())
    call(root, 'import last_attempt;last_attempt.stamp_documents()')
    assert 'docstamp_note' in page(root), page(root)
    record = failed_documents()
    record['documents_conclusion'] = 'success'
    record['run'] = '49709566989'
    (root / 'site' / 'last_attempt.json').write_text(json.dumps(record), encoding='utf-8')
    call(root, 'import last_attempt;last_attempt.stamp_documents()')
    assert 'docstamp_note' not in page(root), f'a note survived a clean documents job: {page(root)}'


def a_skip_keeps_the_day_documents_answer():
    """The 05:47 slot must not replace the day's documents failure with its own "skipped"."""
    root = tree(failed_documents())
    (root / 'data' / 'history').mkdir(parents=True)
    (root / 'data' / 'history' / 'run_daily.csv').write_text('run_date,rows\n2026-12-16,40\n', encoding='utf-8')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('NTFY_', 'GITHUB_', 'JOB_RAW', 'REFRESH_',
                                                                     'SKIPPED', 'PREFLIGHT_', 'RAW_READY',
                                                                     'DOCUMENTS_', 'DEPLOY_', 'RUN_DATE'))}
    env.update({'REFRESH_RESULT': 'skipped', 'SKIPPED': 'true', 'DOCUMENTS_RESULT': 'skipped',
                'GITHUB_RUN_ID': '49735334800', 'GITHUB_REPOSITORY': 'AdhamrEDA11/skills-gap-courses-vs-jobs'})
    shutil.copy(ROOT / 'pipeline' / 'ops/notify.py', root / 'pipeline' / 'notify.py')
    proc = subprocess.run([sys.executable, 'pipeline/ops/notify.py'], cwd=root, env=env, capture_output=True, text=True)
    assert 'Traceback' not in proc.stdout + proc.stderr, proc.stdout + proc.stderr
    data = json.loads((root / 'site' / 'last_attempt.json').read_text(encoding='utf-8'))
    assert data['outcome'] == 'no refresh needed', data
    assert data['documents_conclusion'] == 'failure', f"the skip erased the day's documents answer: {data}"
    assert data['documents_conclusion_run'] == '49709566989', data
    # and the page restamped by the same commit step still says what became of that build
    call(root, 'import last_attempt;last_attempt.stamp_documents()')
    assert "failed its own check" in page(root), page(root)


def main():
    tests = [value for name, value in sorted(globals().items()) if name.endswith('_') is False
             and callable(value) and name not in ('tree', 'call', 'page', 'failed_documents', 'main')
             and getattr(value, '__module__', '') == '__main__']
    for test in tests:
        test()
        print(f'ok  {test.__name__}')
    print(f'{len(tests)} passed')


if __name__ == '__main__':
    main()
