"""notify.py must leave site/last_attempt.json behind: that file is the only thing that lets a page say a refresh was
attempted and how it went.

Run 48796310833 is the reason this exists. The record call was in send_docs_stale(), where `result` and `skipped` do not
exist, so the notify job never wrote the file (its step warned and stayed green) and the documents step raised NameError
inside the guard. Nothing in the tree said so: the function was there, the step was green, and the site kept a data date
with no sign of a failed refresh. A function nothing calls looks exactly like a working one from outside, so this runs
the real script the way the workflow does instead of importing it.

Run: python tests/test_notify_records_attempt.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_notify(env_extra):
    """Run pipeline/ops/notify.py in a throwaway tree shaped like the repo, with no ntfy topic, as the failure path does."""
    root = Path(tempfile.mkdtemp())
    (root / 'pipeline').mkdir()
    for name in ('ops/notify.py', 'ops/last_attempt.py'):
        (root / 'pipeline' / Path(name).parent).mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / 'pipeline' / name, root / 'pipeline' / name)
    hist = root / 'data' / 'history'
    hist.mkdir(parents=True)
    (hist / 'run_daily.csv').write_text('run_date,rows\n2026-12-08,40\n2026-12-10,42\n', encoding='utf-8')
    drop = ('NTFY_', 'GITHUB_', 'JOB_RAW', 'REFRESH_', 'SKIPPED', 'PREFLIGHT_', 'RAW_READY')
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    env.update(env_extra)
    proc = subprocess.run([sys.executable, 'pipeline/ops/notify.py'], cwd=root, env=env, capture_output=True, text=True)
    return root, proc


def record(root):
    path = root / 'site' / 'last_attempt.json'
    assert path.is_file(), f'notify.py left no record at {path}, so no page can say a refresh failed'
    return json.loads(path.read_text(encoding='utf-8'))


def failed_run_records_the_attempt():
    root, proc = run_notify({'REFRESH_RESULT': 'failure', 'GITHUB_RUN_ID': '48796310833',
                             'GITHUB_REPOSITORY': 'AdhamrEDA11/skills-gap-courses-vs-jobs'})
    data = record(root)
    assert data['outcome'] == 'failure', data
    assert data['data_through'] == '2026-12-10', data
    assert data['run'] == '48796310833', data
    assert data['run_url'].endswith('/actions/runs/48796310833'), data
    assert data['attempted_at_display'], data
    assert 'Traceback' not in proc.stdout + proc.stderr, proc.stdout + proc.stderr


def failed_documents_still_published_the_data():
    # run 112 published its data, deployed the site, and then failed its documents job and its poster job. The record
    # must say the data landed: the footer sits beside that data and may not claim nothing newer was published.
    root, _ = run_notify({'REFRESH_RESULT': 'success', 'PUBLISH_OUTCOME': 'success', 'DOCS_OUTCOME': 'failure',
                          'RUN_DATE': '2026-12-10'})
    data = record(root)
    assert data['outcome'] == 'success', data
    out = subprocess.run([sys.executable, '-c',
                          'import last_attempt,sys;sys.stdout.write(last_attempt.sentence("2026-12-10"))'],
                         cwd=root / 'pipeline' / 'ops', capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.rstrip().endswith('succeeded.'), out.stdout
    assert 'nothing newer' not in out.stdout, out.stdout


def failed_after_the_commit_still_published():
    # the refresh job can go red after the data commit (the site commit, the sheet, the raw backup). The data is on
    # disk and deployed, so the record must not call that run a failure: the footer would then sit beside the run's own
    # data and say nothing newer was published.
    root, _ = run_notify({'REFRESH_RESULT': 'failure', 'PUBLISH_OUTCOME': 'success', 'RUN_DATE': '2026-12-10'})
    data = record(root)
    assert data['outcome'] == 'success', data
    # and the same run before its data reached the history is a failure
    root, _ = run_notify({'REFRESH_RESULT': 'failure', 'PUBLISH_OUTCOME': 'skipped', 'RUN_DATE': '2026-12-11'})
    assert record(root)['outcome'] == 'failure', record(root)


def nothing_to_do_is_recorded_as_skipped():
    # the refresh job reports 'skipped' when the same-day guard sends it home; a success that found nothing new stays a
    # success, which is why the two inputs are separate
    root, _ = run_notify({'REFRESH_RESULT': 'skipped', 'SKIPPED': 'true',
                          'PREFLIGHT_WHY': '2026-12-11 is already loaded and deployed'})
    data = record(root)
    # a green run that correctly did nothing is not an attempt that was skipped: what was skipped is the refresh, and
    # the reason is the preflight's. The file said "skipped" with nothing to say what or why.
    assert data['outcome'] == 'no refresh needed', data
    assert data['refresh'] == 'skipped', data
    assert data['skipped_why'] == '2026-12-11 is already loaded and deployed', data
    root, _ = run_notify({'REFRESH_RESULT': 'success', 'SKIPPED': 'false'})
    assert record(root)['refresh'] == 'ran', record(root)
    assert record(root)['skipped_why'] == '', record(root)


def the_raw_backup_field_comes_from_the_refresh_outcome():
    # the notify job does not receive JOB_RAW_KEY, so reading it there said "not running" on every page while the
    # encrypted day was being written and uploaded every run
    root, _ = run_notify({'REFRESH_RESULT': 'success', 'RAW_READY': 'true'})
    assert record(root)['raw_backup'] == 'kept', record(root)
    root, _ = run_notify({'REFRESH_RESULT': 'success'})
    assert record(root)['raw_backup'] == 'not running', record(root)


def the_record_produces_the_sentence_every_page_carries():
    root, _ = run_notify({'REFRESH_RESULT': 'failure'})
    out = subprocess.run([sys.executable, '-c',
                          'import last_attempt,sys;sys.stdout.write(last_attempt.sentence("2026-12-10"))'],
                         cwd=root / 'pipeline' / 'ops', capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith('Last refresh attempt: '), out.stdout
    # the sentence states the attempt and stops there: a record cannot say what a later run published, and on
    # 11 December 2026 a page carrying run 122's data printed "so nothing newer is published" beside it
    assert out.stdout.rstrip().endswith('failed.'), out.stdout
    assert 'published' not in out.stdout, out.stdout


def failed_documents_only_still_alerts_and_names_the_job():
    """A day that publishes with a failed documents job is still a day that needs a person.

    It used to stop before sending: the data landed, so the run counted as green and the alert was suppressed. On 16
    December 2026 that meant run 49709566989 published, its documents job failed, the page kept crediting that run with
    the documents, and nobody was told. With no topic the send path now fails loudly instead of exiting quietly."""
    base = {'REFRESH_RESULT': 'success', 'DOCUMENTS_RESULT': 'failure', 'PUBLISH_OUTCOME': 'success',
            'SHEET_OUTCOME': 'success', 'RAW_READY': 'true'}
    root, proc = run_notify(base)
    assert 'no phone notification sent' not in proc.stdout, proc.stdout + proc.stderr
    assert proc.returncode == 3 and 'NTFY_TOPIC is empty' in proc.stdout, proc.stdout + proc.stderr
    assert record(root)['outcome'] == 'success', 'the record still describes the successful data refresh'
    # and the message says which job failed, so "run green" cannot stand in for it
    out = subprocess.run([sys.executable, '-c',
                          'import json,notify;'
                          'print(json.dumps(notify.build({"status": "success", "skipped": False, "run_id": "1",'
                          ' "documents": "failure", "docs": "success", "publish": "success", "sheet": "success",'
                          ' "raw_ready": "true"})))'],
                         cwd=root / 'pipeline' / 'ops', capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    message = json.loads(out.stdout)
    assert 'DOCUMENTS JOB' in message['title'], message
    assert 'DOCUMENTS JOB FAILED' in message['message'], message
    assert message['priority'] == 4, message
    _, other = run_notify({**base, 'REFRESH_RESULT': 'failure'})
    assert other.returncode == 3 and 'NTFY_TOPIC is empty' in other.stdout, other.stdout


def a_skip_records_who_published_the_day():
    """A skip is the same green tick whoever published the day, so the record has to say which it was."""
    root, _ = run_notify({'REFRESH_RESULT': 'skipped', 'SKIPPED': 'true'})
    data = record(root)
    assert data['outcome'] == 'no refresh needed', data
    # no token in this tree, so the run cannot be asked how it started; the field is there and says it does not know,
    # which is the difference between a record that answers and one that is silent
    assert data['published_by'] == {'run': '', 'event': 'unknown'}, data


def a_hand_published_day_is_not_reported_as_the_automation_carrying_it():
    """16 December 2026: the scheduled slot failed, two dispatches were needed, the 05:47 slot skipped over that day and
    went green. Green said the automatic path had carried the day when a hand had."""
    for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
        _p = str(ROOT / 'pipeline' / _d)
        if _p not in sys.path:
            sys.path.insert(0, _p)
    import notify
    assert notify.carried_by_hand({'published_by': {'run': '49709566989', 'event': 'workflow_dispatch'}})
    for event in ('schedule', 'repository_dispatch', 'unknown', None):
        assert not notify.carried_by_hand({'published_by': {'run': '1', 'event': event}}), event
    assert not notify.carried_by_hand({}), 'an empty record was read as a hand-published day'
    out = notify.build({'status': 'success', 'skipped': True, 'run_id': '49735334800', 'published_by': 'workflow_dispatch',
                        'published_run': '49709566989', 'why': 'NO REFRESH: 2026-12-16; already published.',
                        'run_url': 'https://github.com/x/actions/runs/49735334800'})
    assert 'manual dispatch' in out['title'], out
    assert '49709566989' in out['message'], out
    assert 'nothing was published by this run' in out['message'], out
    assert out['priority'] == 4 and out['tags'] == ['warning'], out
    # and a skip over a day the schedule or the watchdog published stays what it always was
    ok = notify.build({'status': 'success', 'skipped': True, 'run_id': '2', 'published_by': 'schedule',
                       'why': 'NO REFRESH: 2026-12-16; already published.'})
    assert 'manual' not in ok['title'], ok


def the_page_says_when_a_hand_published_the_day():
    """A skip reads the same whoever published the day; the page now says which it was, as the alert does."""
    for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
        _p = str(ROOT / 'pipeline' / _d)
        if _p not in sys.path:
            sys.path.insert(0, _p)
    import json as _json
    import last_attempt as L
    import tempfile
    from pathlib import Path as _P
    path = _P(tempfile.mkdtemp()) / 'r.json'
    base = {'outcome': 'no refresh needed', 'attempted_at_display': '16 December 2026, 12:27 UTC', 'run': '49796394041'}
    path.write_text(_json.dumps({**base, 'published_by': {'event': 'workflow_dispatch', 'run': '49709566989'}}))
    said = L.sentence('2026-12-16', path)
    assert 'manual dispatch (run 49709566989)' in said, said
    path.write_text(_json.dumps({**base, 'published_by': {'event': 'schedule', 'run': '2'}}))
    assert 'manual dispatch' not in L.sentence('2026-12-16', path), 'a scheduled publication was called a manual one'
    path.write_text(_json.dumps(base))
    assert 'manual dispatch' not in L.sentence('2026-12-16', path), 'a record with no publisher claimed one'
    print('ok the page says when a hand published the day, and stays quiet when the schedule did')


def nothing_to_do_preserves_publication_and_repair():
    root, _ = run_notify({'REFRESH_RESULT': 'success', 'DEPLOY_RESULT': 'success',
                          'RUN_DATE': '2026-12-10', 'GITHUB_RUN_ID': '131', 'RAW_READY': 'true'})
    path = root / 'site' / 'last_attempt.json'
    published = record(root)
    assert published['last_publication']['run'] == '131', published
    published['documents_repair'] = {'run': '152', 'data_run': '131'}
    path.write_text(json.dumps(published))
    p = subprocess.run([sys.executable, 'pipeline/ops/notify.py'], cwd=root, capture_output=True,
                       env=dict(os.environ, PREFLIGHT_SKIPPED='true', REFRESH_RESULT='skipped',
                                GITHUB_RUN_ID='132', NTFY_TOPIC=''))
    after = record(root)
    assert p.returncode == 3, p.stdout
    assert after['run'] == '132' and after['raw_backup'] == 'not attempted', after
    assert after['last_publication'] == published['last_publication'], after
    assert after['documents_repair'] == published['documents_repair'], after


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith(('failed_', 'nothing_', 'the_record_', 'the_raw_', 'a_skip_', 'a_hand_',
                            'the_page_')) and callable(fn):
            fn()
            print('ok', name)
    print('ok: a failed run and a skipped run both leave a record, and the record yields the sentence on every page')


if __name__ == '__main__':
    main()
