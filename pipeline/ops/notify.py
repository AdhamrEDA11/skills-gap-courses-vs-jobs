import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Send the result of a refresh run straight to the ntfy topic as one message.

Run as the last job of daily.yml, after the refresh job, whatever its result:
  REFRESH_RESULT=success|failure|skipped  (the refresh job's result)
  SKIPPED=true|false                      (the same-day guard's output)
  NTFY_TOPIC=...                          (repository secret; nothing is sent when it is unset)

The numbers come from the exports committed by the run itself. On a failure they are left out, because the checkout
may still hold the previous day's files. Nothing here can change the data: it reads three CSVs and posts one JSON body.

A documents-only failure - the day published, then its documents job failed its own check - is sent too, and
named in the message: it used to be suppressed as a green day, and three days of that pattern reached nobody.
A run that published nothing is not a failure when the day it skipped over is already published - by the schedule, the
watchdog or a manual dispatch - and the verdict reads that state rather than assuming a skip is one. Which run carried
the day for the automation is in the record's published_by, not in a red tick: on 18 December 2026 the 18:04 slot failed
over 2026-12-18, a day two legitimate publishers had already put there.

A run whose alert did not arrive is a run nobody hears about, so this step fails the job when the message does not land.
Landing means three things, all checked: ntfy answers 2xx, it acknowledges a message with an id and a time, and that id is
read back from the topic's own cache (GET /<topic>/json?poll=1&since=<time-2>). A missing or empty NTFY_TOPIC fails too,
because posting nowhere is the same silence. No account, no key: the publish acknowledgement and the public cache are what
ntfy gives an anonymous topic.

Exit 0 delivered and fine, 3 not delivered (no topic, the send failed, or the read-back did not find it), 4 the run
skipped over a day that is not actually published, which no skip may stand for. That last one is its own code and its own
step (--verdict): on 16 December 2026 the notify job went red at the step named "Send the run result to the ntfy topic"
while the alert had in fact been delivered and read back, so nothing on the run page told a delivered red apart from a
silent one.
"""
import csv, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'data' / 'exports'
PUBLISHED_MANIFEST = ROOT / 'data' / 'published' / 'manifest.json'
RUN_URL = (f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'AdhamrEDA11/skills-gap-courses-vs-jobs')}"
           f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")


def attempt_id():
    return os.environ.get('GITHUB_RUN_ID', '') + ':' + os.environ.get('GITHUB_RUN_ATTEMPT', '1')


def source_failures(prior, skipped):
    """Count independent attempts per collector, including those stopped by a later gate."""
    state = prior.get('source_failures') or {}
    raw = os.environ.get('PULL_OUTCOMES', '')
    if skipped or not raw or state.get('attempt') == attempt_id():
        return state
    import pull_status
    import source_register
    try:
        pulls = json.loads(raw)
    except ValueError:
        print('::warning::Invalid collector outcomes, retaining the previous failure record.')
        return state
    if not isinstance(pulls, dict) or not pulls:
        return state
    allowed = set(source_register.BY_KEY) | {'himalayas_feed', 'himalayas_queries'}
    employers = ROOT / 'reference' / 'employers.csv'
    if employers.is_file():
        with employers.open(encoding='utf-8', newline='') as handle:
            allowed.update(r['ats'] + '/' + r['board_token'] for r in csv.DictReader(handle))
    pending = set(state.get('pending', [])) & allowed
    repeated = []
    for key in sorted(allowed.intersection(pulls)):
        item = pulls[key]
        if not (isinstance(item, list) and len(item) == 2 and isinstance(item[0], str)
                and isinstance(item[1], int)):
            continue
        status, rows = item
        if pull_status.capped(status) and rows == 0:
            continue  # no evidence either way
        # An individual board can legitimately have no vacancies. A whole source must serve rows.
        if pull_status.statuses_ok(status) and (rows > 0 or '/' in key):
            pending.discard(key)
        else:
            if key in pending:
                repeated.append(key)
            pending.add(key)
    return {'attempt': attempt_id(), 'pending': sorted(pending), 'repeated': repeated}


def record_attempt(result, skipped):
    """Write site/last_attempt.json so every page can say when a refresh was last attempted and how it went.

    This runs on both outcomes, which is the point: a failed run commits no data, so without this the pages keep a date
    with nothing to show that anything was tried. The data date comes from the committed history, not from the working
    tree, because a failed run's tree is not the published one. A run that correctly found nothing to do records
    'no refresh needed', and the page says the refresh was skipped rather than calling it a publish."""
    import last_attempt
    day = ''
    for path in sorted((ROOT / 'data' / 'history').glob('*.csv')):
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if 'run_date' not in (reader.fieldnames or []):
                continue
            for row in reader:
                d = (row.get('run_date') or '').strip()
                if d > day:
                    day = d
    now = time.gmtime()
    # The outcome is about the data, not about the rest of the run: a run whose documents or poster job failed still
    # published its data, and the page must not tell a reader beside that data that nothing newer is published. So a
    # refresh that completed counts as a success, and a refresh that failed after its data commit does too - the data
    # on disk is the run's own day. Anything else is a failure.
    run_day = (os.environ.get('RUN_DATE') or '').strip()
    published = result == 'success' or (
        (os.environ.get('PUBLISH_OUTCOME') or '').strip() == 'success' and run_day and day >= run_day)
    outcome = 'success' if published else ('no refresh needed' if skipped else 'failure')
    prior = last_attempt.read() or {}
    publication = prior.get('last_publication')
    repair = prior.get('documents_repair')
    raw_backup = 'not attempted' if skipped else ('kept' if os.environ.get('RAW_READY') == 'true' else 'not running')
    new_publication = False
    if not skipped and result == 'success' and os.environ.get('DEPLOY_RESULT') == 'success' and run_day:
        publication = {'run': os.environ.get('GITHUB_RUN_ID', ''), 'run_date': run_day,
                       'run_url': RUN_URL, 'raw_backup': raw_backup}
        repair = None
        new_publication = True
    # Why this run exists, when it is not the schedule. The backstop dispatches with its reason, so a day it had to
    # publish says so in the record and on every page instead of reading as an ordinary hand dispatch.
    reason = (os.environ.get('RUN_REASON') or '').strip()
    documents = (os.environ.get('DOCUMENTS_RESULT') or '').strip()
    documents_run = os.environ.get('GITHUB_RUN_ID', '')
    if skipped:
        # Which run published the day, and how it started: a skip over a scheduled publish is the automation working, a
        # skip over a hand's dispatch is the automation having been carried, and the two must not read the same.
        publication = publication or {}
        record_published_by = {'run': str(publication.get('run') or ''),
                               'event': publishing_event(publication.get('run')) or 'unknown'}
        if reason:
            record_published_by['reason'] = reason
    elif new_publication:
        # The day this run published, and how it started. A successful run reads the same whoever started it, so without
        # this a hand dispatch that published a day the scheduler had dropped would look on the page exactly like the
        # automation carrying it. 17 December 2026 was published that way.
        record_published_by = {'run': os.environ.get('GITHUB_RUN_ID', ''),
                               'event': publishing_event(os.environ.get('GITHUB_RUN_ID', '')) or 'unknown'}
        if reason:
            record_published_by['reason'] = reason
    else:
        record_published_by = None
    if skipped:
        # A run that refreshed nothing has no documents job of its own, and writing its "skipped" over the day erased
        # the only answer anyone had: on 16 December 2026 the 05:47 slot's skip replaced "failure" for run 49709566989
        # with "skipped" for run 49735334800, which reads as an answer and is not one. The last publication's documents
        # answer stands until a new publication builds a new set.
        documents = (prior.get('documents_conclusion') or '').strip()
        documents_run = str(prior.get('documents_conclusion_run') or prior.get('run') or '').strip()
    written = {
        'last_publication': publication,
        'source_failures': source_failures(prior, skipped),
        'documents_repair': repair,
        'data_through': day,
        'attempted_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', now),
        'attempted_at_display': time.strftime('%d %B %Y, %H:%M UTC', now).lstrip('0'),
        'run': os.environ.get('GITHUB_RUN_ID', ''),
        'run_url': RUN_URL,
        'outcome': outcome,
        'refresh_conclusion': result,
        'documents_conclusion': documents,
        # which run's documents job that answer describes: the day's own, kept across the skips that follow it
        'documents_conclusion_run': documents_run,
        # A run whose preflight found the day already loaded concluded successfully; what was skipped is the refresh,
        # and the reason is the preflight's. Without this the file read "skipped" for a green run with nothing to say
        # what had been skipped or why.
        'refresh': 'skipped' if skipped else 'ran',
        'skipped_why': (os.environ.get('PREFLIGHT_WHY') or '').strip() if skipped else '',
        'published_by': record_published_by,
        # The pages carry this too, and it comes from the refresh's own outcome: the raw step sets ready=true only when
        # it wrote the encrypted file. Reading JOB_RAW_KEY here said the opposite of the truth on every page - the
        # secret has been set since 7 December 2026 and the backup has run every day, while the notify job's step does
        # not receive the key, so the footer announced that it did not run.
        'raw_backup': raw_backup,
        # The note already sent for this hand-published day, so the next slot that skips the same day does not repeat it.
        # Carried through this rewrite because the rewrite happens before the send; a new publication clears it.
        'verdict_alert': None if new_publication else prior.get('verdict_alert'),
    }
    # The documents answer is corrected from the published run itself, and a later docs-pdf build that replaced a failed
    # set is named, so the page can say what became of the build its line names. A record that disagrees with the run it
    # describes is worse than silence: on 16 December 2026 it said "skipped" for a run that never skipped anything.
    try:
        import record_documents_repair
        written = record_documents_repair.reconcile(written)
    except Exception as error:      # never fail a job whose alert has already gone out, and never guess in its place
        print(f'the published run could not be asked about its documents: {type(error).__name__}: {error}')
    return last_attempt.write(written)


def publishing_event(run, opener=None):
    """How the run that published the day started: 'schedule', 'workflow_dispatch', 'watchdog', or None.

    A skipped refresh is the same green tick whether a scheduled slot or a hand published the day, and on 16 December 2026
    that hid the whole story: the scheduled slot failed, two dispatches were needed, and the 05:47 slot then skipped over
    a day the schedule never carried, green. The run itself keeps the answer.

    A watchdog dispatch is not a hand's. The API endpoint the watchdog uses produces a workflow_dispatch event, not a
    repository_dispatch, so reading the event alone recorded the automation's own dispatch as a manual one: on 17 December
    2026 the 00:36Z watchdog fire dispatched run 49942949333 twenty-two seconds after it started, and nothing in the event
    type said so. The actor does: a dispatch by the workflow token arrives as github-actions[bot]."""
    run = str(run or '').strip()
    if not run:
        return None
    try:
        import record_documents_repair
        info = record_documents_repair.published_run(run, opener=opener)
    except Exception as error:      # a check that cannot reach GitHub must not turn a green run red on a guess
        print(f'how run {run} started could not be read: {type(error).__name__}: {error}')
        return None
    event = (info.get('event') or '').strip() or None
    if event == 'workflow_dispatch' and dispatched_by_a_bot(info):
        return 'watchdog'
    return event


def dispatched_by_a_bot(info):
    """True when the run was started by a token rather than a person, which is how the watchdog's dispatch looks."""
    for key in ('triggering_actor', 'actor'):
        login = str(((info or {}).get(key) or {}).get('login') or '').strip()
        if login:
            return login.endswith('[bot]')
    return False


def carried_by_hand(record):
    """True when the day this record describes was published by a hand, not by the schedule or the watchdog."""
    return ((record or {}).get('published_by') or {}).get('event') == 'workflow_dispatch'


def already_told(alert, record):
    """True when a note for this exact already-published day has already gone out.

    Every slot after a hand publication skips over the same day and every skip is red, so without this the same sentence
    reaches a phone three times for one fact, and a pager that repeats a known, benign, self-clearing condition teaches a
    reader to ignore it. The quieting is pinned to the publication, the day the data stops at and the reason the preflight
    gave. If any of them changes - a new hand publication, a new day, or a manifest that no longer carries this one, which
    changes the reason - the note comes back at once, because then it is no longer the same known condition."""
    alert = alert or {}
    record = record or {}
    publication = record.get('last_publication') or {}
    if not alert.get('publication_run'):
        return False
    return (str(alert.get('publication_run')) == str(publication.get('run') or '')
            and str(alert.get('publication_run_date') or '') == str(publication.get('run_date') or '')
            and str(alert.get('data_through') or '') == str(record.get('data_through') or '')
            and str(alert.get('skipped_why') or '') == str(record.get('skipped_why') or ''))


def record_alert(mid):
    """Remember that a note for this hand-published day went out, so the later skips over it stay quiet."""
    import last_attempt
    record = last_attempt.read() or {}
    publication = record.get('last_publication') or {}
    record['verdict_alert'] = {'publication_run': str(publication.get('run') or ''),
                               'publication_run_date': str(publication.get('run_date') or ''),
                               'data_through': str(record.get('data_through') or ''),
                               'skipped_why': str(record.get('skipped_why') or ''),
                               'run': os.environ.get('GITHUB_RUN_ID', ''),
                               'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                               'ntfy_id': mid}
    return last_attempt.write(record)


def page_day():
    """The day the committed pages say they carry, or None when they cannot be read.

    Read from the commit, not the working tree: this runs in the notify job, whose checkout is the published tree, and the
    comparison is between what the repository holds and what a reader sees."""
    import re
    try:
        text = (ROOT / 'site' / 'index.html').read_text(encoding='utf-8')
    except OSError:
        return None
    found = re.search(r'Data collected (\d{4}-\d{2}-\d{2})', text)
    return found.group(1) if found else None


def rows(name):
    p = EX / name
    if not p.exists():
        return []
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def numbers():
    if not all((EX / f'{name}.csv').is_file() for name in ('mart_family_summary','stg_course','model_verification','pipeline_run')):
        return {}  # an absent export is unknown, never a zero
    fam = rows('mart_family_summary.csv')
    jobs = sum(int(r['jobs_all_sources']) for r in fam) if fam else 0
    courses = len(rows('stg_course.csv'))
    checks = rows('model_verification.csv')
    passed = sum(1 for r in checks if (r.get('result') or '').strip().lower() in ('pass', 'ok', 'true', '1'))
    statuses = rows('pipeline_run.csv')
    bad = sorted({r['source'] for r in statuses if (r.get('status') or '').strip() not in ('ok', 'ok,ok')})
    empty = sorted({r['source'] for r in statuses if (r.get('records_clean') or '').strip() in ('', '0')})
    return {
        'postings': jobs,
        'courses': courses,
        'checks_passed': passed,
        'checks_total': len(checks),
        'sources_not_ok': ', '.join(bad) if bad else 'none',
        'sources_empty': ', '.join(empty) if empty else 'none',
    }


def build(body):
    """Title, text, tags, priority and link, the same wording the n8n workflow produced before it was removed."""
    ok = body['status'] == 'success'
    skipped = body['skipped']
    n = lambda v: '?' if v in (None, '') else v
    if ok and skipped and body.get('published_by') == 'workflow_dispatch':
        # A skip is the same green tick whoever published the day. On 16 December 2026 the schedule's own slot failed, two
        # dispatches were needed, and the 05:47 slot then skipped over that day and went green: the automation was
        # reported as having carried a day a hand had carried. This says which it was.
        msg = (f"Run {n(body.get('run_id'))}: nothing was published by this run. {body.get('why') or ''} "
               f"The day came from a manual dispatch (run {n(body.get('published_run'))}), not from the schedule or the "
               f"watchdog, so the automatic path did not carry it. This is the only note for this day: the later slots "
               f"that skip the same already-published day do not repeat this message, and they are not failures, because "
               f"the day is published.")
        title = 'Skills gap: nothing published, the day came from a manual dispatch'
        warn = True
        return {'title': title, 'message': ' '.join(msg.split()), 'tags': ['warning'], 'priority': 4,
                'click': body.get('run_url') or 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'}
    if ok and skipped and body.get('why'):
        # nothing to do, and the preflight's own reason, so the message does not leave the reader to guess which of the
        # three dates it compared decided it
        msg = f"Run {n(body.get('run_id'))}: nothing to do today. {body['why']}"
    elif ok and skipped:
        msg = (f"Run {n(body.get('run_id'))}: today is already refreshed, nothing was collected. The warehouse still holds "
               f"{n(body.get('postings'))} postings and {n(body.get('courses'))} courses.")
    elif ok:
        msg = (f"Postings {n(body.get('postings'))}, courses {n(body.get('courses'))}, model checks "
               f"{n(body.get('checks_passed'))}/{n(body.get('checks_total'))}, sources not ok: {body.get('sources_not_ok') or 'none'}.")
        if (body.get('sources_empty') or 'none') != 'none':
            msg += f" Empty sources: {body['sources_empty']}."
    else:
        msg = 'The run failed. Open the run for the log.'
        # A run that commits the day's data and then dies leaves the repository a day ahead of what a reader sees. That
        # state went unnoticed for four hours on 17 December 2026, so it is named here rather than left to whoever reads
        # the run.
        if body.get('pages_behind'):
            msg += (f" The {body['pages_behind']} data is committed in the repository, but the pages still say "
                    f"{body.get('page_day') or 'an older day'}, so the site and the Sheet are behind it: a half-landed "
                    f"day, with the data in and what a reader sees not.")
    if body.get('repeated_sources'):
        msg += " Consecutive pull failures: " + ', '.join(body['repeated_sources']) + "."
    if body.get('failed_sources'):
        msg += f" Sources with failed pulls: {body['failed_sources']}."
    # The measure audit's own line, which names the batch, the measure, both values and the day: a count of failures
    # tells the reader nothing they can look up, and this is the number that would be wrong in the dashboard.
    if (body.get('measures') or '').strip():
        msg += f" Measure audit: {body['measures'].strip()}."
    # The documents job itself did not pass, after the day published: the documents are then not the set the run
    # vouches for, which is not something a reader of "run green" would ever guess.
    # A documents job that never ran is not a documents failure. daily.yml gates it on the refresh having reached the
    # documents step, so a skipped job means the run died before there were any documents to read and docs/ is still the
    # last good set. It is named separately below, because a check nobody ran must not read as one that passed.
    documents_answer = (body.get('documents') or '').strip()
    documents_not_checked = documents_answer == 'skipped' and (body.get('docs_reached') or '').strip() != 'true'
    documents_job_failed = (ok and not skipped and not documents_not_checked
                            and documents_answer not in ('', 'success'))
    if documents_job_failed:
        msg += (' DOCUMENTS JOB FAILED: the data and the pages went out, but the job that builds and checks docs/ and '
                'the PDFs did not pass, so the documents are not the ones this run vouches for. Open the run for what '
                'failed.')
    if not skipped and documents_not_checked:
        # The other half of the gate: the job is skipped, and the message says so rather than leaving a reader to assume
        # the documents were checked. A skip is the honest answer only when the run names it.
        msg += (' DOCUMENTS NOT CHECKED: the refresh never reached the documents step, so nothing built or read docs/ '
                'this run; the documents and the PDFs stay at the last good build and the documents job did not run.')
    # A documents failure no longer stops the day, so the message has to say the documents are behind: otherwise a run
    # that published its data while every PDF stayed at yesterday's would read as a clean green run.
    stale = ok and not skipped and (body.get('docs') or '').strip().lower() not in ('', 'success')
    if stale:
        # No claim about the data commit or the Sheet mirror: this is one message, and each of those surfaces reports its
        # own outcome in the lines below (the Sheet line follows this one when the mirror failed). On 10 December run
        # 48644809210 said they went ahead while the run had committed nothing at all.
        msg += (' DOCUMENTS STALE: the builders did not finish this run, so docs/ and the PDFs are unchanged from the last '
                'good build.')
    # The documents built, then failed the checks that decide whether they are the run's. They are held out of both
    # commits, so the day lands and the committed documents stay at the last good build, which is the state to say out
    # loud: the documents job names what failed.
    elif ok and not skipped and (body.get('docs_tests') or '').strip().lower() not in ('', 'success', 'skipped'):
        msg += (' DOCUMENTS HELD BACK: the documents built but did not pass their own tests, so docs/ was not committed '
                'and the PDFs stay at the last good build. The documents job names what failed.')
    # A backup that is off is the kind of silence this project treats as a fault: say it in the message, every run.
    if ok and not skipped and (body.get('raw_ready') or '').strip().lower() != 'true':
        msg += (' Raw job day NOT backed up: JOB_RAW_KEY is unset, so the replay input stays on the runner and is lost '
                'with it.')
    # The same rule for the published set: Power BI reads data/published/, so a day that did not rebuild it is a day the
    # public model is a run behind, and the manifest still carries the older run_date.
    pub = ok and not skipped and (body.get('publish') or '').strip().lower() not in ('', 'success')
    if pub:
        msg += (' PUBLISHED SET STALE: data/published/ was not rebuilt this run, so the public exports and their manifest '
                'still carry the last complete day rather than today.')
    # The Sheet is the mirror, not a source: it can no longer cost the day, but a mirror that stopped updating must not
    # read as a clean run either.
    sheet_stale = ok and not skipped and (body.get('sheet') or '').strip().lower() not in ('', 'success')
    if sheet_stale:
        msg += (' SHEET STALE: the mirror did not finish this run, so the private spreadsheet is a run behind the '
                'repository. The data, the history commit and the published set went ahead.')
    if body.get('repo_mb') is not None:      # the cost of the history, so growth is visible every day instead of at the end
        msg += f" Repository on GitHub: {body['repo_mb']} MB."
    title = ('Skills gap: already refreshed' if skipped else 'Skills gap: run green') if ok else 'Skills gap: run FAILED'
    behind = [name for name, on in (('DOCUMENTS', stale), ('DOCUMENTS JOB', documents_job_failed),
                                    ('PUBLISHED SET', pub), ('SHEET', sheet_stale)) if on]
    if behind:
        title = 'Skills gap: run green, ' + ' AND '.join(behind) + ' STALE'
    warn = bool(behind or body.get('repeated_sources'))
    return {'title': title,
            'message': msg,
            'tags': (['warning'] if warn else ['white_check_mark']) if ok else ['rotating_light'],
            'priority': (4 if warn else 3) if ok else 5,
            'click': body.get('run_url') or 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'}


def docs_stale(command):
    """The message the documents step raises the moment a builder fails, naming the command.

    The step is continue-on-error, so a builder failure used to surface only through whatever the run's summary made of
    it: on 8 Dec 2026 a later step failed, the summary took REFRESH_RESULT, and the alert read "run FAILED" when the
    truth was "documents stale, data fine". The command is in the message because the next fix is then one line.
    """
    return {'title': 'Skills gap: DOCUMENTS STALE',
            # Sent the moment a builder fails, before the steps that commit the data, mirror the Sheet or deploy have
            # run: it may say the run carries on, it may not say what happened to them.
            'message': (f'The documents step stopped at {command}, so docs/ and the PDFs stay at the last good build. '
                        f'This step is not a gate: the run carries on, and the steps after it decide whether the data '
                        f'commit, the Sheet mirror and the deploy land. Open the run for the log.'),
            'tags': ['warning'],
            'priority': 4,
            'click': RUN_URL}


NTFY = 'https://ntfy.sh'
API = 'https://api.github.com'


def repo_size_mb(token=None, repo=None, opener=None):
    """The repository's size as GitHub reports it, in MB, or None when it cannot be read. This is the packed repository,
    so it is what a clone costs and it grows with every rewritten history file and every rebuilt PDF."""
    token = token if token is not None else (os.environ.get('GH_TOKEN') or '')
    repo = repo or os.environ.get('GITHUB_REPOSITORY') or 'AdhamrEDA11/skills-gap-courses-vs-jobs'
    opener = opener or urllib.request.urlopen
    if not token:
        print('no GH_TOKEN, so the repository size is left out of the message', flush=True)
        return None
    try:
        req = urllib.request.Request(f'{API}/repos/{repo}',
                                     headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                                              'User-Agent': 'skills-gap-notify/2.1'})
        with opener(req, timeout=20) as r:
            return round(json.loads(r.read().decode())['size'] / 1024, 1)
    except Exception as e:      # a size that could not be read must not cost us the alert
        print(f'repository size could not be read: {type(e).__name__}', flush=True)
        return None


class NotifyError(RuntimeError):
    """The message did not land: no 2xx, no acknowledgement, or not on the topic when read back."""


def post(out, opener=None):
    """Publish one message. Returns (id, time) exactly as ntfy acknowledged it, or raises NotifyError."""
    opener = opener or urllib.request.urlopen
    req = urllib.request.Request(NTFY, data=json.dumps(out).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': 'skills-gap-notify/2.1'})
    try:
        with opener(req, timeout=30) as r:
            status = int(getattr(r, 'status', None) or r.getcode() or 0)
            raw = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:      # a refusal carries ntfy's own explanation in the body
        raise NotifyError(f'ntfy answered HTTP {e.code}: {e.read().decode("utf-8", "replace")[:200]}')
    if not 200 <= status < 300:
        raise NotifyError(f'ntfy answered HTTP {status}: {raw[:200]}')
    try:
        ack = json.loads(raw)
    except ValueError:
        raise NotifyError(f'ntfy answered {raw[:120]!r}, which is not the JSON acknowledgement')
    if ack.get('event') != 'message' or not ack.get('id'):
        raise NotifyError(f'ntfy did not acknowledge a message: {raw[:200]}')
    return ack['id'], int(ack.get('time') or time.time())


def landed(topic, mid, when, opener=None, tries=3):
    """Read the topic's own cache back and require the message under the id ntfy gave it. Raises NotifyError otherwise."""
    opener = opener or urllib.request.urlopen
    url = f'{NTFY}/{topic}/json?poll=1&since={max(when - 2, 0)}'
    last = ''
    for attempt in range(tries):
        with opener(url, timeout=30) as r:
            body = r.read().decode('utf-8', 'replace')
        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get('id') == mid:
                return True
        last = body[:200]
        if attempt + 1 < tries:
            time.sleep(2)
    raise NotifyError(f'message {mid} is not on the topic after {tries} reads: {last!r}')


def send_docs_stale(command):
    """Send the stale-docs alert. Exit 0 sent and verified, 3 not delivered."""
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    if not topic:
        print('::error::ALERT NOT DELIVERED: NTFY_TOPIC is not set, so the stale-docs alert was not sent')
        return 3
    out = docs_stale(command)
    out['topic'] = topic
    try:
        mid, when = post(out)
        print(f'ntfy accepted the message (id {mid})', flush=True)
        landed(topic, mid, when)
        print(f'verified on the topic: {mid}')
        print('sent:', json.dumps({k: v for k, v in out.items() if k != 'topic'}))
    except Exception as e:
        print(f'notification failed: {type(e).__name__}: {e}', flush=True)
        print('::error::ALERT NOT DELIVERED: the stale-docs alert was not delivered to ntfy')
        return 3
    return 0


def skipped_day_state(record, manifest_path=None):
    """What the day this run skipped over actually is: read from the record and the tree, not assumed from the skip.

    A skip over a day a manual dispatch had published used to end red, on the reasoning that a green tick would credit the
    automation with a day a hand carried. What it did instead was fail a run over a day that was published, correct and
    live: on 18 December 2026 the 18:04 slot went red at the verdict step over 2026-12-18, which a scheduled run and a
    dispatch had both already published that morning. The tick is not where that distinction lives - published_by in the
    record is - so the verdict reads the day and a published day stands whoever published it.

    Published means all of: the preflight skipped this run only after the history, the published manifest and the live
    Pages all carried the day, which is its own sentence quoted back here, and the published manifest in this checkout
    carries the day too. Anything less is unknown, and unknown is not green.

    Returns (published, day, who)."""
    day = str(((record.get('last_publication') or {}).get('run_date') or record.get('data_through') or '')).strip()
    by = record.get('published_by') or {}
    who = f"{by.get('event') or 'an unknown publisher'} (run {by.get('run') or 'unknown'})"
    if not day:
        return False, '', who
    try:
        manifest = json.loads(Path(manifest_path or PUBLISHED_MANIFEST).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        manifest = None
    in_tree = isinstance(manifest, dict) and str(manifest.get('run_date') or '') == day
    why = ' '.join(str(record.get('skipped_why') or '').split())
    said = (f'history has rows for {day}' in why and f'published manifest date {day}' in why
            and f'deployed Pages date {day}' in why)
    return (in_tree and said), day, who


def verdict(argv):
    """Whether this run is a failure, decided from the state of the day rather than from the fact that it skipped.

    One step that both sent the alert and decided the run's colour made the run page say the wrong thing by omission: the
    job went red at the step called "Send the run result to the ntfy topic" and the message had been delivered and read
    back, which reads exactly like a run whose alert never left. So the send answers only whether the message landed, and
    this answers only whether the run counts. It never sends, so running it twice cannot page anyone twice."""
    alert_id = ''
    if '--alert-id' in argv:
        at = argv.index('--alert-id')
        alert_id = (argv[at + 1] if len(argv) > at + 1 else '').strip()
    import last_attempt
    record = last_attempt.read() or {}
    if (record.get('refresh') or '') == 'skipped':
        published, day, who = skipped_day_state(record)
        if published:
            told = record.get('verdict_alert') or {}
            quiet = ''
            if not alert_id and already_told(told, record):
                # Nothing was sent this run on purpose: this same already-published day was told once already. Saying
                # "not delivered" here would be false, and saying nothing would leave the green unexplained.
                quiet = (f', and no note repeated: run {told.get("run") or "an earlier slot"} already said who '
                         f'published this day')
            print(f'::notice::this run published nothing because {day} is already published by {who}{quiet}. The day '
                  f'stands, so the skip is not a failure; which run carries it for the automation is in the record, not '
                  f'in this colour.', flush=True)
            return 0
        print(f'::error::this run skipped the refresh, but {day or "the day it skipped over"} is not published as far as '
              f'the preflight and this tree can say: the history, the published manifest and the live Pages have to carry '
              f'it before a skip can stand as a good run', flush=True)
        return 4
    publisher = (record.get('published_by') or {}).get('event') or 'not a skip over a published day'
    print(f'the alert is delivered and this run stands: {publisher}', flush=True)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['--record-attempt']:
        # The refresh job calls this before it commits the site, so the deployed page carries its own run's attempt
        # instead of the previous run's: run 122 served a footer naming run 121's failure beside data run 122 published.
        # The notify job still writes the record on every outcome; this is the same function, earlier.
        path = record_attempt(argv[1] if len(argv) > 1 else 'success', False)
        print(f'wrote {path} for this run before the site commit')
        return 0
    if argv[:1] == ['--docs-stale']:
        return send_docs_stale(argv[1] if len(argv) > 1 else 'an unnamed command')
    if argv[:1] == ['--verdict']:
        return verdict(argv)
    send_only = '--send-only' in argv
    import last_attempt          # the record this job writes, and the only place the skip's facts are read back from
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    result = (os.environ.get('REFRESH_RESULT') or 'unknown').strip()
    skipped = (os.environ.get('SKIPPED') or 'false').strip().lower() == 'true'
    # The preflight can find nothing to do, in which case the refresh job never started and its own skipped output is
    # empty. A run that correctly did nothing is not a failure: on 10 December 2026 run 48651351518 was reported as one.
    preflight_skipped = (os.environ.get('PREFLIGHT_SKIPPED') or 'false').strip().lower() == 'true'
    skipped = skipped or preflight_skipped
    # Written here, in main(), after the outcome is known and before anything can fail. It used to sit in
    # send_docs_stale(), where result and skipped do not exist: the notify job never called it, so the step found no
    # record and warned, and the documents step raised NameError inside this guard. Run 48796310833 shows both halves in
    # one log, which is why tests/test_notify_records_attempt.py runs the real script instead of importing the function.
    prior_alert = (last_attempt.read() or {}).get('verdict_alert')    # read before this run rewrites the record
    try:
        print('last attempt recorded:', record_attempt(result, skipped), flush=True)
    except Exception as e:
        print(f'::warning::the last-attempt record could not be written ({type(e).__name__}: {e}); the pages will '
              'keep the data date alone')
    docs_failed = any(os.environ.get(k) == 'failure'
                      for k in ('DOCUMENTS_RESULT', 'DOCS_OUTCOME', 'DOCS_TESTS_OUTCOME'))
    if (result == 'success' and not skipped and docs_failed and os.environ.get('PUBLISH_OUTCOME') == 'success'
            and os.environ.get('SHEET_OUTCOME') == 'success' and os.environ.get('RAW_READY') == 'true'):
        # It used to stop here, quietly: the day published, so the run was green and the alert was suppressed. Three
        # days of documents failing after a publish left nobody told - 16 December 2026's documents job failed its own
        # check, the page went on crediting it, and the only record was this line in a log. A green day whose documents
        # are not the ones it vouches for is still a day that needs a person, so it is sent, named as what it is.
        print('Documents-only failure: the day published; sending the alert that names the documents job.', flush=True)
    failures = (last_attempt.read() or {}).get('source_failures') or {}
    repeated = failures.get('repeated', []) if not skipped and failures.get('attempt') == attempt_id() else []
    if repeated:
        print('::warning::Consecutive pull failures: ' + ', '.join(repeated), flush=True)
    if not topic:
        print('NTFY_TOPIC is empty, so there is nowhere to send the run result.', flush=True)
        print('::error::ALERT NOT DELIVERED: NTFY_TOPIC is not set, so the run result was not sent to ntfy and nobody '
              'was alerted', flush=True)
        return 3
    body = {'status': 'success' if (result == 'success' or preflight_skipped) else 'failure', 'skipped': skipped,
            'run_id': os.environ.get('GITHUB_RUN_ID', ''), 'run_url': RUN_URL, 'result': result,
            'why': ' '.join((os.environ.get('PREFLIGHT_WHY') or '').split()),
            'documents': os.environ.get('DOCUMENTS_RESULT', ''),
            'docs_reached': os.environ.get('DOCS_REACHED', ''),
            'docs': os.environ.get('DOCS_OUTCOME', ''), 'publish': os.environ.get('PUBLISH_OUTCOME', ''), 'sheet': os.environ.get('SHEET_OUTCOME', ''),
            'docs_tests': os.environ.get('DOCS_TESTS_OUTCOME', ''),
            'raw_ready': os.environ.get('RAW_READY', ''),
            'failed_sources': os.environ.get('FAILED_SOURCES', ''),
            'repeated_sources': repeated,
            'measures': os.environ.get('MEASURES', ''),
            'published_by': ((last_attempt.read() or {}).get('published_by') or {}).get('event', ''),
            'published_run': ((last_attempt.read() or {}).get('published_by') or {}).get('run', ''),
            'repo_mb': repo_size_mb()}
    # The half-landed state: the repository's data ahead of what the pages say. Named in the failure message, because a
    # run that dies after its data commit is otherwise indistinguishable from one that died before it.
    committed = str((last_attempt.read() or {}).get('data_through') or '')
    body['page_day'] = page_day() or ''
    body['pages_behind'] = committed if (committed and body['page_day'] and body['page_day'] < committed) else ''
    if result == 'success':
        try:
            body.update(numbers())
        except Exception as e:   # a malformed export must not cost us the alert: send it without the numbers
            print(f'::warning::the numbers could not be read ({type(e).__name__}), sending the alert without them')
    carried = skipped and carried_by_hand(last_attempt.read() or {})
    # The day was already published by a hand and this exact day has already been told: the phone does not hear the same
    # sentence again, and the run is not a failure (a published day is a benign skip: see skipped_day_state). Pinned to
    # the publication, the day and the reason, so any change brings the note back.
    quiet = carried and already_told(prior_alert, last_attempt.read() or {})
    out = build(body)
    out['topic'] = topic
    mid = ''
    if quiet:
        publication = (last_attempt.read() or {}).get('last_publication') or {}
        print(f'::notice::no note is sent again: run {prior_alert.get("run") or "an earlier slot"} already said the day '
              f'came from a manual dispatch (run {publication.get("run") or "unknown"}), and the published day and the '
              f'reason are unchanged. The day is published, so this run is not a failure.', flush=True)
    else:
        try:
            mid, when = post(out)
            print(f'ntfy accepted the message (id {mid})', flush=True)
            landed(topic, mid, when)
            print(f'verified on the topic: {mid}')
            print('sent:', json.dumps({k: v for k, v in out.items() if k != 'topic'}))
        except Exception as e:
            print(f'notification failed: {type(e).__name__}: {e}', flush=True)
            # ntfy's free topic has a daily message quota, and on 17 December 2026 a day of repeats and failures used it
            # up: the run that left the repository a day ahead of its pages could not tell anyone. The cause is named so
            # a reader does not go looking for a broken sender.
            if '429' in str(e) or 'quota' in str(e).lower():
                print('::error::ALERT NOT DELIVERED: ntfy answered 429, its daily message quota is used up, so no '
                      'message can land until the quota resets. Nobody was told about this run.', flush=True)
            else:
                print('::error::ALERT NOT DELIVERED: the run result was not delivered to ntfy, so nobody was alerted',
                      flush=True)
            return 3
        # The id goes to the verdict step, so the run page can say a delivered alert is why it is red rather than leaving
        # the reader to assume the alert never left.
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out_file:
                out_file.write(f'alert_id={mid}\n')
    if carried:
        # The data is fine and the page is fine. The tick used to be withheld here because a hand had published the day,
        # and what that produced was a red run over a day that was published, correct and live: 18 December 2026's 18:04
        # slot. Which run carries the day is the record's answer, so the note still says who published it and the colour
        # follows the day's state, which the verdict step reads.
        if mid:
            try:
                record_alert(mid)       # only after the note actually landed: a failed send must not look like one
            except Exception as e:
                print(f'::warning::the record could not say that the note for this day went out '
                      f'({type(e).__name__}: {e}), so the next slot over it may repeat it', flush=True)
        where = f' (ntfy id {mid})' if mid else ', no note sent again for this same already-published day'
        print(f'::notice::ALERT DELIVERED{where}. Nothing was published by this run: the day it skipped over came from a '
              'manual dispatch and is already published, so this is not a failure - the verdict step reads the day\'s '
              'state and decides the colour.', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
