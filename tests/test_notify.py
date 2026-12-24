"""Tests for pipeline/ops/notify.py: the message, the empty-source flag, and every way a send can fail. No network.
Run: python tests/test_notify.py"""
import io, json, os, sys, tempfile, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import notify
import last_attempt

# main() writes the last-attempt record, and these tests call main() in-process. Point it at a temp file: a test that
# wrote into the checkout would leave site/last_attempt.json behind for the commit step to publish as a run's own
# record, with no run id and an outcome taken from the test's environment. Run 110 was dispatched on the patch that did
# exactly this.
last_attempt.RECORD = Path(tempfile.mkdtemp()) / 'last_attempt.json'


def test_a_test_run_cannot_leave_a_record_in_the_checkout():
    assert not str(last_attempt.RECORD).startswith(str(ROOT)), (
        f'a test run writes its last-attempt record to {last_attempt.RECORD}, inside the checkout, where the commit '
        "step would publish it as a run's own record")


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


def test_the_message_carries_the_repository_size():
    b = notify.build({'status': 'success', 'skipped': False, 'postings': 10, 'courses': 2, 'checks_passed': 2,
                      'checks_total': 2, 'sources_not_ok': 'none', 'sources_empty': 'none', 'repo_mb': 107.8})
    assert 'Repository on GitHub: 107.8 MB' in b['message'], b['message']
    b = notify.build({'status': 'failure', 'skipped': False, 'repo_mb': 107.8})     # a failed run reports it too
    assert 'Repository on GitHub: 107.8 MB' in b['message'], b['message']
    assert 'Repository' not in notify.build({'status': 'success', 'skipped': False})['message']   # unknown: left out, not guessed


def test_repo_size_reads_github_and_survives_a_failure():
    class R:
        def __init__(self, p): self.p = p
        def read(self): return json.dumps(self.p).encode()
        def __enter__(self): return self
        def __exit__(self, *a): return False
    assert notify.repo_size_mb('t', 'o/r', opener=lambda req, timeout=None: R({'size': 110409})) == 107.8

    def boom(*a, **k):
        raise urllib.error.HTTPError('u', 403, 'no', {}, None)
    assert notify.repo_size_mb('t', 'o/r', opener=boom) is None      # the alert still goes out without it
    assert notify.repo_size_mb('', 'o/r') is None                    # no token, no size, no crash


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


def test_a_documents_failure_is_named_and_does_not_pass_as_a_clean_run():
    """The documents step no longer gates publication, so the message is the only place a stale docs folder shows."""
    ok = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1,
                       'checks_total': 1, 'sources_not_ok': 'none', 'sources_empty': 'none', 'docs': 'success'})
    assert 'DOCUMENTS STALE' not in ok['message'], ok['message']
    assert 'stale' not in ok['title'].lower(), ok['title']
    assert ok['tags'] == ['white_check_mark'] and ok['priority'] == 3, ok
    stale = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1,
                          'checks_total': 1, 'sources_not_ok': 'none', 'sources_empty': 'none', 'docs': 'failure'})
    assert 'DOCUMENTS STALE' in stale['message'], stale['message']
    assert 'DOCUMENTS STALE' in stale['title'], stale['title']
    assert stale['tags'] == ['warning'] and stale['priority'] == 4, stale
    # a day the pipeline skipped built no documents, and that is not a documents failure
    skipped = notify.build({'status': 'success', 'skipped': True, 'postings': 1, 'courses': 2, 'docs': ''})
    assert 'DOCUMENTS STALE' not in skipped['message'], skipped['message']


def test_documents_that_fail_their_own_tests_are_held_back_and_said_so():
    """The build succeeded and the checks then found the documents are not the run's: they stay out of both commits, so
    the day lands and the committed documents stay at the last good build. That state has to be named, or a green run
    reads as one whose documents are current."""
    b = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1,
                      'checks_total': 1, 'docs': 'success', 'docs_tests': 'failure', 'publish': 'success',
                      'sheet': 'success'})
    assert 'DOCUMENTS HELD BACK' in b['message'], b['message']
    assert 'DOCUMENTS STALE' not in b['message'], b['message']
    c = notify.build({'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2,
                      'docs': 'failure', 'docs_tests': 'skipped'})
    assert 'DOCUMENTS STALE' in c['message'] and 'HELD BACK' not in c['message'], c['message']


def test_a_run_with_nothing_to_do_says_so_and_is_not_a_failure():
    """The preflight found the day already refreshed, so the refresh job never started: run 48651351518 read as a
    failure for that on 10 December 2026. It is a green run that did nothing, and the message says why."""
    why = ('NO REFRESH: 2026-12-10; history has rows for 2026-12-10; published manifest date 2026-12-10; '
           'deployed Pages date 2026-12-10. No new data was published.')
    b = notify.build({'status': 'success', 'skipped': True, 'why': why, 'run_id': '48651351518'})
    assert b['title'] == 'Skills gap: already refreshed', b['title']
    assert b['tags'] == ['white_check_mark'] and b['priority'] == 3, b
    assert 'nothing to do today' in b['message'], b['message']
    assert 'deployed Pages date 2026-12-10' in b['message'], b['message']   # the reason it compared, not just the verdict
    assert '?' not in b['message'], b['message']    # no figures were collected, so it does not pretend to have any


def test_a_publish_failure_is_named_and_does_not_pass_as_a_clean_run():
    """data/published/ is what the public model reads, so a day that did not rebuild it is a day the model is behind."""
    base = {'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1, 'checks_total': 1,
            'sources_not_ok': 'none', 'sources_empty': 'none', 'docs': 'success'}
    assert 'PUBLISHED SET STALE' not in notify.build(dict(base, publish='success'))['message']
    pub = notify.build(dict(base, publish='failure'))
    assert 'PUBLISHED SET STALE' in pub['message'] and 'PUBLISHED SET STALE' in pub['title'], pub
    assert pub['tags'] == ['warning'] and pub['priority'] == 4, pub
    both = notify.build(dict(base, publish='failure', docs='failure'))
    assert both['title'] == 'Skills gap: run green, DOCUMENTS AND PUBLISHED SET STALE', both['title']
    # an outcome that was never reported, and a day the pipeline skipped, are not a publish failure
    assert 'PUBLISHED SET STALE' not in notify.build(dict(base, publish=''))['message']
    assert 'PUBLISHED SET STALE' not in notify.build({'status': 'success', 'skipped': True, 'publish': 'failure'})['message']


def test_a_sheet_mirror_failure_is_named_and_does_not_pass_as_a_clean_run():
    """The Sheet is the mirror now, not a source, so a failure there must not cost the day and must not read as clean."""
    base = {'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1, 'checks_total': 1,
            'sources_not_ok': 'none', 'sources_empty': 'none', 'docs': 'success', 'publish': 'success'}
    assert 'SHEET STALE' not in notify.build(dict(base, sheet='success'))['message']
    sheet = notify.build(dict(base, sheet='failure'))
    assert 'SHEET STALE' in sheet['message'], sheet['message']
    assert sheet['title'] == 'Skills gap: run green, SHEET STALE', sheet['title']
    assert sheet['tags'] == ['warning'] and sheet['priority'] == 4, sheet
    every = notify.build(dict(base, sheet='failure', docs='failure', publish='failure'))
    assert every['title'] == 'Skills gap: run green, DOCUMENTS AND PUBLISHED SET AND SHEET STALE', every['title']
    assert 'SHEET STALE' not in notify.build({'status': 'success', 'skipped': True, 'sheet': 'failure'})['message']


def test_a_raw_backup_that_is_off_is_named_in_the_message():
    """The raw job day only leaves the runner when JOB_RAW_KEY is set; a silent absence would look like a backup."""
    base = {'status': 'success', 'skipped': False, 'postings': 1, 'courses': 2, 'checks_passed': 1, 'checks_total': 1,
            'sources_not_ok': 'none', 'sources_empty': 'none', 'docs': 'success'}
    on = notify.build(dict(base, raw_ready='true'))
    assert 'Raw job day' not in on['message'], on['message']
    off = notify.build(dict(base, raw_ready=''))
    assert 'Raw job day NOT backed up' in off['message'], off['message']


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
    # 3, not 1: an unset topic is silence, and silence must not share a code with a delivered alert that ends red
    assert rc == 3, rc
    assert 'ALERT NOT DELIVERED' in out.getvalue(), out.getvalue()


class Resp:
    """What urlopen returns: a context manager with a status and a body."""
    def __init__(self, body, status=200):
        self._b = body.encode() if isinstance(body, str) else body
        self.status = status
    def read(self): return self._b
    def getcode(self): return self.status
    def __enter__(self): return self
    def __exit__(self, *a): return False


class Fake:
    """urlopen replacement: answers from a queue of responses, or raises the queued exception."""
    def __init__(self, *answers):
        self.answers = list(answers); self.calls = []
    def __call__(self, req, timeout=None):
        self.calls.append(getattr(req, 'full_url', req))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


ACK = '{"id":"abc123","time":1765000000,"event":"message","topic":"test-topic"}'
POLL = '{"id":"abc123","time":1765000000,"event":"message","message":"Postings 1"}\n'


def run_main(fake):
    """main() with a fake transport, the environment set, and stdout captured. Returns (rc, output, fake)."""
    tmp_exports(BASE)
    os.environ['NTFY_TOPIC'] = 'test-topic'
    os.environ['REFRESH_RESULT'] = 'success'
    os.environ['SKIPPED'] = 'false'
    real = notify.urllib.request.urlopen
    notify.urllib.request.urlopen = fake
    out = io.StringIO()
    old = sys.stdout
    sys.stdout = out
    try:
        rc = notify.main()
    finally:
        sys.stdout = old
        notify.urllib.request.urlopen = real
    return rc, out.getvalue(), fake


def test_a_message_that_lands_exits_zero():
    rc, text, fake = run_main(Fake(Resp(ACK), Resp(POLL)))
    assert rc == 0, (rc, text)
    assert 'verified on the topic: abc123' in text, text
    assert len(fake.calls) == 2 and 'poll=1' in fake.calls[1], fake.calls


def test_a_dead_network_fails_the_job():
    rc, text, _ = run_main(Fake(OSError('offline')))
    assert rc == 3, (rc, text)
    assert '::error::' in text and '::warning::' not in text, text


def test_a_non_2xx_answer_fails_the_job():
    rc, text, _ = run_main(Fake(Resp('slow down', 503)))
    assert rc == 3, (rc, text)
    assert 'HTTP 503' in text, text


def test_an_answer_without_a_message_id_fails_the_job():
    rc, text, _ = run_main(Fake(Resp('{"event":"open"}')))
    assert rc == 3, (rc, text)
    assert 'did not acknowledge' in text, text


def test_a_message_missing_from_the_topic_fails_the_job():
    rc, text, fake = run_main(Fake(Resp(ACK), Resp(''), Resp(''), Resp('')))
    assert rc == 3, (rc, text)
    assert 'is not on the topic' in text, text
    assert len(fake.calls) == 4, fake.calls


def test_failure_message_has_no_numbers():
    m = notify.build({'status': 'failure', 'skipped': False, 'postings': 999, 'courses': 999})
    assert m['title'] == 'Skills gap: run FAILED', m
    assert '999' not in m['message'], m
    assert m['priority'] == 5, m


def test_the_docs_stale_alert_names_the_command():
    b = notify.docs_stale('python pipeline/docs/build_powerbi.py')
    assert b['title'] == 'Skills gap: DOCUMENTS STALE', b['title']
    assert 'python pipeline/docs/build_powerbi.py' in b['message'], b['message']
    # sent the moment a builder fails, before the steps that commit the data or mirror the Sheet have run: it may say
    # the run carries on, it may not say what happened to them (run 48644809210 committed nothing and the message had
    # already called the data and the Sheet unaffected)
    assert 'unaffected' not in b['message'], b['message']
    assert 'the steps after it decide' in b['message'], b['message']
    assert b['tags'] == ['warning'] and b['priority'] == 4, b


def test_the_docs_stale_alert_is_sent_and_verified():
    fake = Fake(Resp(ACK), Resp(POLL))
    real = notify.urllib.request.urlopen
    notify.urllib.request.urlopen = fake
    os.environ['NTFY_TOPIC'] = 'test-topic'
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--docs-stale', 'python pipeline/docs/build_docs.py'])
    finally:
        sys.stdout = old
        notify.urllib.request.urlopen = real
    text = out.getvalue()
    assert rc == 0, (rc, text)
    assert 'verified on the topic: abc123' in text, text
    assert 'DOCUMENTS STALE' in text, text
    assert len(fake.calls) == 2, fake.calls


def test_the_docs_stale_alert_without_a_topic_says_so():
    os.environ['NTFY_TOPIC'] = ''
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--docs-stale', 'python pipeline/docs/build_docs.py'])
    finally:
        sys.stdout = old
    # 3, not 1: same for the stale-docs alert
    assert rc == 3, rc
    assert 'ALERT NOT DELIVERED' in out.getvalue(), out.getvalue()


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
