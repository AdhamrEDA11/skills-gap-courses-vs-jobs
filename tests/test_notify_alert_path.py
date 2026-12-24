"""The run page has to tell a delivered alert that ends red apart from a silent run.

On 16 December 2026 the notify job of run 49796394041 went red at the step named "Send the run result to the ntfy topic"
while the message had in fact been delivered and read back (ntfy id x1wjjE6PGwH7). Read from the run page that is
indistinguishable from a run whose alert never left, which is the one failure this project treats as unacceptable: a
broken sender means every genuinely red day is silent. One step did both jobs, so it could not say which had happened.

Now the send answers only whether the message landed (0 landed, 3 did not) and a separate step answers only whether the
run counts: 0 when the day it skipped over is published, whoever published it, and 4 when it is not. A red over a day
that is published teaches nothing and hides the runs that are really broken - on 18 December 2026 the 18:04 slot failed
over 2026-12-18, which a scheduled run and a dispatch had both already published that morning. No network here: the
transport is faked.

Run: python tests/test_notify_alert_path.py"""
import io, json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import notify
import last_attempt

# main() writes the last-attempt record; keep it out of the checkout, as tests/test_notify.py does
last_attempt.RECORD = Path(tempfile.mkdtemp()) / 'last_attempt.json'

# The verdict reads the day's published state from the manifest in the tree as well as from the preflight's sentence, so
# the fixture plants a manifest that carries the day these tests skip over.
MANIFEST = Path(tempfile.mkdtemp()) / 'manifest.json'
MANIFEST.write_text(json.dumps({'run_date': '2026-12-16'}), encoding='utf-8')
notify.PUBLISHED_MANIFEST = MANIFEST

# The skip helpers below replace notify.publishing_event with a stub, which is the point of them; this keeps the real one
# reachable for the test that has to prove what it returns.
REAL_PUBLISHING_EVENT = notify.publishing_event

ACK = '{"id":"abc123","time":1765000000,"event":"message","topic":"test-topic"}'
POLL = '{"id":"abc123","time":1765000000,"event":"message","message":"Postings 1"}\n'
EXPORTS = {
    'mart_family_summary.csv': 'role_family,jobs_all_sources\ndata,10\n',
    'stg_course.csv': 'course_id,title\n1,a\n',
    'model_verification.csv': 'check,result\na,pass\n',
    'pipeline_run.csv': 'run_date,source,requests,records_raw,records_clean,status\n2026-12-05,a,29,6149,5870,ok\n',
}
CLEAN = ('NTFY_TOPIC', 'REFRESH_RESULT', 'SKIPPED', 'PREFLIGHT_SKIPPED', 'PREFLIGHT_WHY', 'GITHUB_RUN_ID',
         'GITHUB_OUTPUT', 'GH_TOKEN', 'DOCUMENTS_RESULT', 'DEPLOY_RESULT', 'RAW_READY')


WHY = ('NO REFRESH: 2026-12-16; history has rows for 2026-12-16; published manifest date 2026-12-16; '
       'deployed Pages date 2026-12-16. No new data was published.')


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


def prior_record(**fields):
    """A record left by an earlier run, which is where a skip reads the day's publication from."""
    record = {'last_publication': {'run': '49709566989', 'run_date': '2026-12-16'}, 'data_through': '2026-12-16'}
    record.update(fields)
    last_attempt.RECORD.parent.mkdir(parents=True, exist_ok=True)
    last_attempt.RECORD.write_text(json.dumps(record), encoding='utf-8')
    return record


def run(argv, fake, **env):
    """main() with a faked transport and the environment set. Returns (rc, output, fake)."""
    d = Path(tempfile.mkdtemp())
    for name, text in EXPORTS.items():
        (d / name).write_text(text, encoding='utf-8')
    notify.EX = d
    for k in CLEAN:
        os.environ.pop(k, None)
    os.environ['NTFY_TOPIC'] = 'test-topic'
    os.environ['REFRESH_RESULT'] = 'success'
    os.environ['SKIPPED'] = 'false'
    os.environ['GITHUB_RUN_ID'] = '49796394041'
    os.environ['PREFLIGHT_WHY'] = WHY      # the skip's own sentence, which the verdict reads the day's state from
    os.environ.update({k: v for k, v in env.items() if v is not None})
    real = notify.urllib.request.urlopen
    notify.urllib.request.urlopen = fake
    out = io.StringIO()
    old = sys.stdout
    sys.stdout = out
    try:
        rc = notify.main(argv)
    finally:
        sys.stdout = old
        notify.urllib.request.urlopen = real
    return rc, out.getvalue(), fake


def a_skip_over_a_hand_published_day():
    """The state the 13:07Z slot was in: nothing to refresh, and a manual dispatch published the day."""
    prior_record()
    notify.publishing_event = lambda run, opener=None: 'workflow_dispatch'


def a_skip_over_the_schedule():
    prior_record()
    notify.publishing_event = lambda run, opener=None: 'schedule'


def test_a_delivered_alert_over_a_published_day_ends_green():
    """The red this replaces failed a run over a day that was published: on 18 December 2026 the 18:04 slot went red at
    the verdict step over 2026-12-18, which a scheduled run and a dispatch had both already published. A skip over a
    published day is benign, and the note still says who published it."""
    a_skip_over_a_hand_published_day()
    rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true')
    assert rc == 0, (rc, text)
    assert 'ALERT DELIVERED (ntfy id abc123)' in text, text
    assert 'ALERT NOT DELIVERED' not in text, text
    assert 'manual dispatch' in text, text


def test_a_silent_run_says_the_alert_did_not_leave():
    a_skip_over_a_hand_published_day()
    rc, text, _ = run([], Fake(OSError('offline')), SKIPPED='true', PREFLIGHT_SKIPPED='true')
    assert rc == 3, (rc, text)
    assert 'ALERT NOT DELIVERED' in text, text
    assert 'ALERT DELIVERED' not in text, text


def test_an_unset_topic_is_silence_and_not_a_verdict():
    """The bug this guards: both used to return 1, so 'nowhere to send' and 'sent, but a hand carried the day' were the
    same red. The first means nobody is told; the second means somebody was."""
    a_skip_over_a_hand_published_day()
    rc, text, fake = run([], Fake(), NTFY_TOPIC='')
    assert rc == 3, (rc, text)
    assert 'ALERT NOT DELIVERED' in text, text
    assert fake.calls == [], fake.calls


def test_a_message_that_never_reaches_the_topic_is_not_delivered():
    a_skip_over_a_hand_published_day()
    rc, text, _ = run([], Fake(Resp(ACK), Resp(''), Resp(''), Resp('')), SKIPPED='true', PREFLIGHT_SKIPPED='true')
    assert rc == 3, (rc, text)
    assert 'ALERT NOT DELIVERED' in text and 'is not on the topic' in text, text


def test_the_send_step_passes_and_the_verdict_step_names_the_publisher():
    """What the workflow does: the send is green because the message landed, and the verdict step reads the day's state
    and says who published it."""
    a_skip_over_a_hand_published_day()
    out_file = Path(tempfile.mkdtemp()) / 'output'
    rc, text, _ = run(['--send-only'], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true',
                      GITHUB_OUTPUT=str(out_file))
    assert rc == 0, (rc, text)
    assert '::notice::ALERT DELIVERED (ntfy id abc123)' in text, text
    assert 'alert_id=abc123' in out_file.read_text(encoding='utf-8'), out_file.read_text(encoding='utf-8')
    # the verdict step reads the record the send step just wrote, and never sends
    fake = Fake()
    real = notify.urllib.request.urlopen
    notify.urllib.request.urlopen = fake
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--verdict', '--alert-id', 'abc123'])
    finally:
        sys.stdout = old
        notify.urllib.request.urlopen = real
    text = out.getvalue()
    assert rc == 0, (rc, text)
    assert '2026-12-16 is already published by workflow_dispatch (run 49709566989)' in text, text
    assert fake.calls == [], f'the verdict step sent a message: {fake.calls}'


def test_a_scheduled_publication_stays_green_end_to_end():
    a_skip_over_the_schedule()
    rc, text, _ = run(['--send-only'], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true')
    assert rc == 0, (rc, text)
    rc = notify.main(['--verdict', '--alert-id', 'abc123'])
    assert rc == 0, rc


def read_record():
    return json.loads(last_attempt.RECORD.read_text(encoding='utf-8'))


def test_the_same_hand_published_day_is_noted_once():
    """Every slot after a hand publication skips the same day. Three notes for one fact teach a reader to ignore the
    pager, so only the first one is sent; the later slots stay silent and green, because the day is published."""
    a_skip_over_a_hand_published_day()
    rc, text, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0 and len(fake.calls) == 2, (rc, fake.calls, text)
    assert read_record()['verdict_alert']['ntfy_id'] == 'abc123', read_record().get('verdict_alert')
    rc, text, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0, (rc, text)
    assert fake.calls == [], f'the same already-published day was noted again: {fake.calls}'
    assert 'no note is sent again' in text, text
    assert 'ALERT DELIVERED' in text, text
    # the note that did go out stays in the record, so the next slot knows this day was told
    assert read_record()['verdict_alert']['ntfy_id'] == 'abc123'


def test_a_changed_reason_brings_the_note_back():
    """Quieting is pinned to the same day and the same reason. A different preflight answer means it is not the same known
    condition any more, so the phone hears it."""
    a_skip_over_a_hand_published_day()
    run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    rc, text, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true',
                         PREFLIGHT_WHY='NO REFRESH: 2026-12-17; published manifest date 2026-12-17')
    assert rc == 0, (rc, text)
    assert len(fake.calls) == 2, f'a changed reason was silenced: {fake.calls}'


def test_a_new_hand_publication_brings_the_note_back():
    """A different publication is a different fact, even on the same day."""
    a_skip_over_a_hand_published_day()
    run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    record = read_record()
    record['last_publication'] = {'run': '49999999999', 'run_date': '2026-12-16'}
    last_attempt.RECORD.write_text(json.dumps(record), encoding='utf-8')
    rc, text, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0, (rc, text)
    assert len(fake.calls) == 2, f'a new publication was silenced: {fake.calls}'


def test_a_send_that_failed_does_not_count_as_told():
    """The record may only claim a note that actually landed, or a broken send would silence every later slot too."""
    a_skip_over_a_hand_published_day()
    rc, text, _ = run([], Fake(OSError('offline')), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 3, (rc, text)
    assert not read_record().get('verdict_alert'), read_record().get('verdict_alert')
    rc, text, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0 and len(fake.calls) == 2, (rc, fake.calls, text)


def test_a_scheduled_skip_is_never_quieted():
    """The quieting is only for a day a hand published. A scheduled skip that ends red for another reason must still be
    heard every time it happens."""
    a_skip_over_the_schedule()
    rc, _, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0 and len(fake.calls) == 2, (rc, fake.calls)
    rc, _, fake = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0 and len(fake.calls) == 2, (rc, fake.calls)


def test_the_verdict_step_says_why_no_note_was_sent():
    a_skip_over_a_hand_published_day()
    run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--verdict'])
    finally:
        sys.stdout = old
    text = out.getvalue()
    assert rc == 0, (rc, text)
    assert 'no note repeated' in text, text
    assert 'ALERT NOT DELIVERED' not in text, text


def test_a_watchdog_dispatch_is_not_a_hand():
    """The API endpoint the watchdog uses produces a workflow_dispatch event, not a repository_dispatch, so the event type
    alone recorded the automation's own dispatch as a manual one. The actor separates them: the workflow token arrives as
    github-actions[bot], a person as their login."""
    import record_documents_repair
    real = record_documents_repair.published_run
    try:
        record_documents_repair.published_run = lambda run, opener=None: {
            'event': 'workflow_dispatch', 'triggering_actor': {'login': 'github-actions[bot]'}}
        assert REAL_PUBLISHING_EVENT('49942949333') == 'watchdog', REAL_PUBLISHING_EVENT('49942949333')
        record_documents_repair.published_run = lambda run, opener=None: {
            'event': 'workflow_dispatch', 'triggering_actor': {'login': 'AdhamrEDA11'}}
        assert REAL_PUBLISHING_EVENT('49709566989') == 'workflow_dispatch'
        record_documents_repair.published_run = lambda run, opener=None: {
            'event': 'schedule', 'actor': {'login': 'AdhamrEDA11'}}
        assert REAL_PUBLISHING_EVENT('49844652310') == 'schedule'
    finally:
        record_documents_repair.published_run = real


def test_a_day_the_watchdog_published_ends_green():
    """The watchdog is the automation, so a skip over a day it dispatched is not a hand carrying the day: no red, and no
    page sentence claiming one."""
    a_skip_over_a_hand_published_day()
    notify.publishing_event = lambda run, opener=None: 'watchdog'
    rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 0, (rc, text)
    assert read_record()['published_by']['event'] == 'watchdog', read_record()['published_by']
    assert 'manual dispatch' not in text, text


def test_a_day_published_by_a_hand_is_named_on_the_page():
    """A successful run reads the same whoever started it. On 17 December 2026 the scheduler dropped every fire and a hand
    dispatch published the day, so the record and the page have to say so."""
    a_skip_over_the_schedule()
    notify.publishing_event = lambda run, opener=None: 'workflow_dispatch'
    rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), REFRESH_RESULT='success', DEPLOY_RESULT='success',
                      RUN_DATE='2026-12-17')
    assert rc == 0, (rc, text)
    assert read_record()['published_by'] == {'run': '49796394041', 'event': 'workflow_dispatch'}, read_record()['published_by']
    said = last_attempt.sentence('2026-12-17')
    assert 'published by a manual dispatch (run 49796394041)' in said, said


def test_a_day_published_by_the_schedule_is_not_called_a_hand():
    a_skip_over_the_schedule()
    notify.publishing_event = lambda run, opener=None: 'schedule'
    rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), REFRESH_RESULT='success', DEPLOY_RESULT='success',
                      RUN_DATE='2026-12-17')
    assert rc == 0, (rc, text)
    assert read_record()['published_by']['event'] == 'schedule', read_record()['published_by']
    assert 'manual dispatch' not in last_attempt.sentence('2026-12-17'), last_attempt.sentence('2026-12-17')


def test_a_half_landed_day_is_named_in_the_alert():
    """A run that commits the day's data and then dies leaves the repository ahead of what a reader sees. On 17 December
    2026 that state sat for four hours and the alert said only "the run failed"."""
    said = notify.build({'status': 'failure', 'skipped': False, 'pages_behind': '2026-12-17', 'page_day': '2026-12-16'})
    assert '2026-12-17 data is committed' in said['message'], said['message']
    assert 'pages still say 2026-12-16' in said['message'], said['message']
    assert 'half-landed' in said['message'], said['message']
    assert 'half-landed' not in notify.build({'status': 'failure', 'skipped': False})['message']


def test_a_quota_rejection_names_the_quota():
    """ntfy's free topic has a daily message quota. On 17 December 2026 it ran out, and the run that left the repository
    a day ahead of its pages could not tell anyone; the error said only that the send failed."""
    a_skip_over_a_hand_published_day()
    quota = notify.NotifyError('ntfy answered HTTP 429: {"code":42908,"error":"limit reached: daily message quota reached"}')
    rc, text, _ = run([], Fake(quota), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
    assert rc == 3, (rc, text)
    assert 'daily message quota is used up' in text, text
    assert 'ALERT NOT DELIVERED' in text, text


def test_a_dispatch_that_published_the_day_stands_for_itself():
    """A hand dispatch that publishes the day is not a run that skipped over one. Run 50019974303 published the 17th and
    ended red because its own dispatch was read as the hand that carried the day."""
    a_skip_over_the_schedule()
    notify.publishing_event = lambda run, opener=None: 'workflow_dispatch'
    rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), REFRESH_RESULT='success', DEPLOY_RESULT='success',
                      RUN_DATE='2026-12-17')
    assert rc == 0, (rc, text)
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--verdict', '--alert-id', 'abc123'])
    finally:
        sys.stdout = old
    assert rc == 0, (rc, out.getvalue())
    assert 'does not stand for the automation' not in out.getvalue(), out.getvalue()


def test_a_failed_send_never_reaches_the_verdict_step():
    """The workflow runs the verdict only when the send succeeded, so the job's red lands on the fault that came first."""
    a_skip_over_a_hand_published_day()
    workflow = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
    assert 'run: python pipeline/ops/notify.py --send-only' in workflow, 'the send step no longer sends only'
    assert "run: python pipeline/ops/notify.py --verdict --alert-id '${{ steps.send.outputs.alert_id }}'" in workflow, (
        'the verdict step is not the only place the run can go red for a hand-published day')
    assert 'run: python pipeline/ops/notify.py\n' not in workflow, (
        'a step still runs notify.py bare, so one step sends the alert and decides the run colour again')
    assert 'id: send' in workflow, 'the send step has no id, so the verdict cannot name the ntfy id it delivered'



def test_a_skip_over_a_day_the_tree_does_not_carry_still_ends_red():
    """The guard is not gone, it moved: a skip may only stand when the day is actually published. The manifest in the
    tree is the last word on that, and a manifest that does not carry the day is a real gap, not a benign skip."""
    a_skip_over_a_hand_published_day()
    real = notify.PUBLISHED_MANIFEST
    stale = Path(tempfile.mkdtemp()) / 'manifest.json'
    stale.write_text(json.dumps({'run_date': '2026-12-15'}), encoding='utf-8')
    notify.PUBLISHED_MANIFEST = stale
    try:
        rc, text, _ = run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true', PREFLIGHT_WHY=WHY)
        assert rc == 0, (rc, text)        # the send is green: the message landed
        out = io.StringIO(); old = sys.stdout; sys.stdout = out
        try:
            rc = notify.main(['--verdict', '--alert-id', 'abc123'])
        finally:
            sys.stdout = old
        text = out.getvalue()
        assert rc == 4, (rc, text)
        assert 'is not published' in text, text
    finally:
        notify.PUBLISHED_MANIFEST = real


def test_a_skip_whose_preflight_does_not_name_the_day_still_ends_red():
    """Unknown is not green: the verdict reads the preflight's own sentence, and a sentence that does not carry the day
    in all three places leaves the state unknown."""
    a_skip_over_a_hand_published_day()
    run([], Fake(Resp(ACK), Resp(POLL)), SKIPPED='true', PREFLIGHT_SKIPPED='true',
        PREFLIGHT_WHY='NO REFRESH: 2026-12-16; published manifest date 2026-12-16')
    out = io.StringIO(); old = sys.stdout; sys.stdout = out
    try:
        rc = notify.main(['--verdict', '--alert-id', 'abc123'])
    finally:
        sys.stdout = old
    assert rc == 4, (rc, out.getvalue())


def test_the_verdict_reads_the_sentence_the_preflight_actually_writes():
    """The verdict matches on the preflight's sentence, so that sentence is pinned to the code that writes it: a rewording
    there must not silently turn every benign skip red again."""
    import run as pipeline_run
    d = Path(tempfile.mkdtemp())
    history = d / 'skill_daily.csv'
    history.write_text('run_date,postings\n2026-12-16,1\n', encoding='utf-8')
    published = d / 'manifest.json'
    published.write_text(json.dumps({'run_date': '2026-12-16'}), encoding='utf-8')
    code, why = pipeline_run.ci_preflight(today='2026-12-16', history=history, published=published,
                                          live=lambda: '2026-12-16', forced=False)
    assert code == 3, why
    published_state, day, who = notify.skipped_day_state(
        {'last_publication': {'run': '49709566989', 'run_date': '2026-12-16'},
         'published_by': {'run': '49709566989', 'event': 'schedule'},
         'skipped_why': why}, manifest_path=published)
    assert published_state, why
    assert day == '2026-12-16' and '49709566989' in who, (day, who)


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
