"""Tests for pipeline/notify.py: the message, the empty-source flag, and every way a send can fail. No network.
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


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
