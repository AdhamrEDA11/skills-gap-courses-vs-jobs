"""Tests for pipeline/notify.py: the message, the empty-source flag, and the two failure paths. No network.
Run: python tests/test_notify.py"""
import io, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import notify


def tmp_exports(files):
    d = Path(tempfile.mkdtemp())
    for name, text in files.items():
        (d / name).write_text(text, encoding='utf-8')
    notify.EX = d
    return d


BASE = {
    'mart_family_summary.csv': 'role_family,jobs_all_sources\ndata,10\n',
    'stg_course.csv': 'course_id,title\n1,a\n2,b\n',
    'model_verification.csv': 'check,result\na,pass\nb,pass\n',
    'pipeline_run.csv': 'run_date,source,requests,records_raw,records_clean,status\n2026-12-05,arbeitnow,29,6149,5870,ok\n',
}


def test_numbers_reads_the_exports():
    tmp_exports(BASE)
    n = notify.numbers()
    assert n['postings'] == 10, n
    assert n['courses'] == 2, n
    assert n['checks_passed'] == 2 and n['checks_total'] == 2, n
    assert n['sources_not_ok'] == 'none', n
    assert n['sources_empty'] == 'none', n


def test_partial_and_empty_sources_are_named():
    files = dict(BASE)
    files['pipeline_run.csv'] = ('run_date,source,requests,records_raw,records_clean,status\n'
                                 '2026-12-05,himalayas,226,4520,3269,"partial:429,ok"\n'
                                 '2026-12-05,remotive,1,0,0,ok\n')
    tmp_exports(files)
    n = notify.numbers()
    assert n['sources_not_ok'] == 'himalayas', n
    assert n['sources_empty'] == 'remotive', n


def test_green_message_names_empty_sources_only_when_there_are_some():
    clean = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2,
                          'checks_passed': 3, 'checks_total': 3, 'sources_not_ok': 'none',
                          'sources_empty': 'none'})
    assert 'Empty sources' not in clean['message'], clean
    dirty = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2,
                          'checks_passed': 3, 'checks_total': 3, 'sources_not_ok': 'himalayas',
                          'sources_empty': 'remotive'})
    assert 'Empty sources: remotive.' in dirty['message'], dirty
    assert 'sources not ok: himalayas' in dirty['message'], dirty


def test_missing_topic_is_an_error_not_a_silent_skip():
    for k in ('NTFY_TOPIC', 'REFRESH_RESULT', 'SKIPPED'):
        os.environ.pop(k, None)
    out = io.StringIO()
    old = sys.stdout
    sys.stdout = out
    try:
        rc = notify.main()
    finally:
        sys.stdout = old
    assert rc == 1, rc
    assert '::error::' in out.getvalue(), out.getvalue()


def test_a_dead_topic_does_not_fail_the_job():
    tmp_exports(BASE)
    os.environ['NTFY_TOPIC'] = 'test-topic'
    os.environ['REFRESH_RESULT'] = 'success'
    os.environ['SKIPPED'] = 'false'
    real = notify.urllib.request.urlopen
    notify.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError('offline'))
    out = io.StringIO()
    old = sys.stdout
    sys.stdout = out
    try:
        rc = notify.main()
    finally:
        sys.stdout = old
        notify.urllib.request.urlopen = real
    assert rc == 0, rc
    assert '::warning::' in out.getvalue(), out.getvalue()


def test_failure_message_has_no_numbers():
    m = notify.build({'status': 'failure', 'skipped': False, 'postings': 999, 'courses': 999})
    assert m['title'] == 'Skills gap: run FAILED', m
    assert '999' not in m['message'], m
    assert m['priority'] == 5, m


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
