"""A page must say when a refresh was last attempted, and must never claim an outcome it does not know.

A failed run commits no data, so the site kept publishing a date with no sign that the pipeline was failing: the served
pages read "Data collected 2026-12-10" while every refresh run after 10 December stopped before the commit. This proves
the footer sentence for a failed attempt, for a successful one, and the three cases where it must stay silent.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import last_attempt as LA


d = Path(tempfile.mkdtemp())


def rec(name, body):
    p = d / f'{name}.json'
    p.write_text(json.dumps(body), encoding='utf-8')
    return p


failed = rec('failed', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 09:11 UTC'})
assert LA.sentence('2026-12-10', failed) == \
    'Last refresh attempt: 11 December 2026, 09:11 UTC, failed.', LA.sentence('2026-12-10', failed)
# no sentence claims what is or is not published: a record that names an attempt cannot say what a later run published,
# and on 11 December 2026 a page carrying run 122's data printed "so nothing newer is published" beside it
assert 'published' not in LA.sentence('2026-12-10', failed), LA.sentence('2026-12-10', failed)

ok = rec('ok', {'outcome': 'success', 'workflow_conclusion': 'success', 'attempted_at_display': '11 December 2026, 11:40 UTC'})
assert LA.sentence('2026-12-11', ok) == 'Last refresh attempt: 11 December 2026, 11:40 UTC, succeeded.', LA.sentence('2026-12-11', ok)

split = rec('split', {'outcome': 'success', 'workflow_conclusion': 'failure', 'refresh_conclusion': 'success',
                      'documents_conclusion': 'failure', 'run': '131', 'documents_rebuild_run': '151',
                      'attempted_at_display': '13 December 2026, 05:49 UTC'})
assert LA.sentence('2026-12-13', split) == (
    'Last refresh attempt: 13 December 2026, 05:49 UTC, the refresh job succeeded but the documents job failed '
    '(run 131). A later build rebuilt the PDFs (run 151).')
assert 'the refresh job succeeded' in LA.sentence('2026-12-13', rec('unfinalized', {
    'outcome': 'success', 'attempted_at_display': '13 December 2026, 05:49 UTC'}))

# a page whose data is newer than the failed attempt must not say nothing newer is published: on 11 December 2026 the
# served site carried the 11 December run's data and printed the previous run's failure line beside it, which a reader
# cannot resolve
older = rec('older', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 15:20 UTC',
                      'data_through': '2026-12-10'})
newer_page = LA.sentence('2026-12-11', older)
assert newer_page == ('Last refresh attempt: 11 December 2026, 15:20 UTC, failed; the data on this page was published '
                      'after that attempt.'), newer_page
assert 'nothing newer is published' not in newer_page, newer_page
# a page that stops exactly where the failed attempt stopped says nothing about publishing either
assert LA.sentence('2026-12-10', older) == \
    'Last refresh attempt: 11 December 2026, 15:20 UTC, failed.', LA.sentence('2026-12-10', older)
# and a page that is behind what the attempt reached does not claim nothing newer either
ahead = rec('ahead', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 15:20 UTC',
                      'data_through': '2026-12-11'})
behind = LA.sentence('2026-12-10', ahead)
assert 'nothing newer' not in behind, behind
# a record that does not say what it reached keeps the original sentence, which is the only one it can support
assert LA.sentence('2026-12-10', rec('noreach', {'outcome': 'failure',
                                                 'attempted_at_display': '11 December 2026, 15:20 UTC'})) == \
    'Last refresh attempt: 11 December 2026, 15:20 UTC, failed.'

# a no-op preflight is visible, but is neither a failed attempt nor a new publication
skipped = rec('skipped', {'outcome': 'no refresh needed', 'refresh': 'skipped', 'run': '123',
                          'attempted_at_display': '11 December 2026, 11:40 UTC', 'raw_backup': 'not running'})
assert LA.sentence('2026-12-10', skipped) == (
    'Last refresh attempt: 11 December 2026, 11:40 UTC, skipped because no refresh was needed (run 123); '
    'this run published no new data.')
assert LA.backup_note(skipped) == '', 'a skipped refresh does not imply the published day lacks a backup'
assert LA.sentence('2026-12-10', rec('unknown', {'outcome': 'unknown',
                                                 'attempted_at_display': '11 December 2026, 11:40 UTC'})) == ''

# no time, no sentence: the page cannot say when it happened
assert LA.sentence('2026-12-10', rec('notime', {'outcome': 'failure'})) == ''

# no record at all, no sentence: the page keeps the data date alone
assert LA.sentence('2026-12-10', d / 'missing.json') == ''

# unreadable record, no sentence rather than a wrong one
broken = d / 'broken.json'
broken.write_text('{not json', encoding='utf-8')
assert LA.sentence('2026-12-10', broken) == ''

# what notify.py writes reads back as the same sentence
written = LA.write({'outcome': 'failure', 'attempted_at_display': '11 December 2026, 09:11 UTC',
                    'attempted_at': '2026-12-11T09:11:00Z', 'run': '48751731857', 'data_through': '2026-12-10'},
                   d / 'written.json')
assert LA.sentence('2026-12-10', written).startswith('Last refresh attempt: 11 December 2026, 09:11 UTC, failed')

# the page is restamped from the record being committed, so the sentence and the file cannot disagree: on 11 December
# 2026 the served footer said 18:19 while site/last_attempt.json at HEAD said 18:55 for the same attempt
site = Path(tempfile.mkdtemp())
(site / 'site').mkdir()
page = site / 'site' / 'p1.html'
page.write_text("<div class='src'>Data collected 2026-12-10. <span id='attempt'>Last refresh attempt: 11 December 2026, "
                "18:19 UTC, succeeded. </span> <span id='docstamp'>Documents.</span> Every row.</div>", encoding='utf-8')
fresh = site / 'last_attempt.json'
fresh.write_text(json.dumps({'outcome': 'failure', 'attempted_at_display': '11 December 2026, 18:55 UTC',
                             'data_through': '2026-12-10'}), encoding='utf-8')
assert LA.stamp_site(site, fresh) == ['p1.html']
stamped = page.read_text(encoding='utf-8')
assert '18:55 UTC' in stamped, stamped
assert '18:19 UTC' not in stamped, 'the page kept a sentence the record does not support'
assert stamped.count('<span id="attempt">') == 1, stamped

# a builder that stops writing the span must not make the restamp go quiet: the sentence is found by its own shape too
# (the footer's sentence was plain text in an earlier build, and a restamp that only knew spans would have changed nothing)
plain = Path(tempfile.mkdtemp())
(plain / 'site').mkdir()
plain_page = plain / 'site' / 'p1.html'
plain_page.write_text("<div class='src'>Data collected 2026-12-10. Last refresh attempt: 11 December 2026, 18:19 UTC, "
                      "succeeded.  <span id='docstamp'>Documents.</span> Every row.</div>", encoding='utf-8')
assert LA.stamp_site(plain, fresh) == ['p1.html']
stamped = plain_page.read_text(encoding='utf-8')
assert '18:55 UTC' in stamped, stamped
assert '18:19 UTC' not in stamped, 'the plain sentence the builder writes was left saying the previous attempt'
assert "<span id='docstamp'>Documents.</span>" in stamped, 'the restamp disturbed the documents span beside it'
assert LA.stamp_site(plain, fresh) == [], 'a second restamp changed a page that was already the record\'s'

# the script is run as a program by the workflow, so it must have an entry point: until 11 December 2026 it had none,
# and every `python pipeline/ops/last_attempt.py --stamp-site` defined a function and exited 0 without touching a page. Run
# 122 committed a record naming its own attempt beside a footer still carrying run 121's, and nothing failed. This runs
# it the way the workflow does, from a copy of the repository.
import os
import shutil
import subprocess
prog = Path(tempfile.mkdtemp())
(prog / 'site').mkdir()
(prog / 'pipeline').mkdir()
(prog / 'pipeline' / 'ops').mkdir()
shutil.copy(ROOT / 'pipeline' / 'ops/last_attempt.py', prog / 'pipeline' / 'ops' / 'last_attempt.py')
(prog / 'site' / 'p1.html').write_text('<div>Data collected 2026-12-10. <span id="attempt">Last refresh attempt: 1 '
                                       'January 2026, 00:00 UTC, failed.</span></div>', encoding='utf-8')
(prog / 'site' / 'last_attempt.json').write_text(json.dumps({'outcome': 'failure', 'run': '123',
                                                             'attempted_at_display': '11 December 2026, 18:55 UTC',
                                                             'data_through': '2026-12-10'}), encoding='utf-8')
ran = subprocess.run([sys.executable, 'pipeline/ops/last_attempt.py', '--stamp-site', '--check'], cwd=prog,
                     capture_output=True, text=True, env=dict(os.environ, GITHUB_RUN_ID='123'))
assert ran.returncode == 0, ran.stdout + ran.stderr
assert '18:55 UTC' in (prog / 'site' / 'p1.html').read_text(encoding='utf-8'), \
    'the script did not rewrite the page when run as a program, so the workflow restamps nothing: ' + ran.stdout

# a page built before any record existed says nothing about an attempt; once there is a record the sentence is added
# after the data date, and only once
none = Path(tempfile.mkdtemp())
(none / 'site').mkdir()
none_page = none / 'site' / 'p1.html'
none_page.write_text("<div class='src'>Data collected 2026-12-10. <span id='docstamp'>Documents.</span></div>",
                     encoding='utf-8')
assert LA.stamp_site(none, fresh) == ['p1.html']
text = none_page.read_text(encoding='utf-8')
assert 'Last refresh attempt: 11 December 2026, 18:55 UTC, failed' in text, text
assert text.count('Last refresh attempt') == 1, text
assert LA.stamp_site(none, fresh) == [], 'the sentence was added twice'

# A stale record is overwritten, never a reason to stop: the commit step writes this run's record and then restamps, so
# a record left by a cancelled run must not block the day. Run 119's commit was stopped by exactly that refusal. The
# refusal now lives in --check, where a record naming another run means the write did not happen.
import os
import shutil
import subprocess
cli = Path(tempfile.mkdtemp())
(cli / 'site').mkdir()
(cli / 'pipeline').mkdir()
(cli / 'data' / 'history').mkdir(parents=True)
for name in ('ops/last_attempt.py', 'ops/notify.py'):
    (cli / 'pipeline' / Path(name).parent).mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / 'pipeline' / name, cli / 'pipeline' / name)
(cli / 'data' / 'history' / 'run_daily.csv').write_text('run_date,rows\n2026-12-09,40\n2026-12-10,42\n',
                                                        encoding='utf-8')
page = cli / 'site' / 'p1.html'
page.write_text("<div class='src'>Data collected 2026-12-10. <span id='attempt'>Last refresh attempt: 1 January "
                "2026, 00:00 UTC, succeeded.</span></div>", encoding='utf-8')
cancelled = cli / 'site' / 'last_attempt.json'
cancelled.write_text(json.dumps({'outcome': 'failure', 'run': '48840856581',
                                 'attempted_at_display': '11 December 2026, 18:55 UTC',
                                 'data_through': '2026-12-10'}), encoding='utf-8')
env = dict(os.environ, GITHUB_RUN_ID='48946881419', RUN_DATE='2026-12-10')

# the step's two commands, in the order the workflow runs them, starting from a record a cancelled run left behind
wrote = subprocess.run([sys.executable, 'pipeline/ops/notify.py', '--record-attempt', 'success'], cwd=cli,
                       capture_output=True, text=True, env=env)
assert wrote.returncode == 0, wrote.stdout + wrote.stderr
assert json.loads(cancelled.read_text(encoding='utf-8'))['run'] == '48946881419', cancelled.read_text()
stamped = subprocess.run([sys.executable, 'pipeline/ops/last_attempt.py', '--stamp-site', '--check'], cwd=cli,
                         capture_output=True, text=True, env=env)
assert stamped.returncode == 0, stamped.stdout + stamped.stderr
assert 'succeeded' in page.read_text(encoding='utf-8'), page.read_text()

# and if the record was never written for this run, the read-back says so instead of publishing another run's outcome
cancelled.write_text(json.dumps({'outcome': 'failure', 'run': '48840856581',
                                 'attempted_at_display': '11 December 2026, 18:55 UTC',
                                 'data_through': '2026-12-10'}), encoding='utf-8')
stamped = subprocess.run([sys.executable, 'pipeline/ops/last_attempt.py', '--stamp-site', '--check'], cwd=cli,
                         capture_output=True, text=True, env=env)
assert stamped.returncode == 1, stamped.stdout + stamped.stderr
assert 'names run 48840856581' in (stamped.stdout + stamped.stderr), stamped.stdout + stamped.stderr

print('ok: the footer states a failed attempt and a successful one, and stays silent when the outcome is unknown')

# --- the raw-day backup, which is off while JOB_RAW_KEY is unset ------------------------------------------------
not_kept = rec('nokept', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 09:11 UTC',
                          'raw_backup': 'not running'})
note = LA.backup_note(not_kept)
assert note.startswith('The encrypted raw-day backup was not kept'), note
# the note says what happened, not why: it said "JOB_RAW_KEY is not set" for every day since 7 December 2026, when the
# key was set and the backup ran, because it read the notify step's environment instead of the refresh's outcome
assert 'JOB_RAW_KEY' not in note, note

kept = rec('kept', {'outcome': 'success', 'attempted_at_display': '11 December 2026, 11:40 UTC', 'raw_backup': 'kept'})
assert LA.backup_note(kept) == '', 'a backup that ran must not be announced as missing'

assert LA.backup_note(d / 'missing.json') == '', 'no record is not evidence that the backup failed'
assert LA.backup_note(rec('unstated', {'outcome': 'failure'})) == '', 'an unstated backup state claims nothing'

print('ok: the raw-day backup is named on the page when it did not run, and stays quiet when it did')

# --- the backup note is read once, from the record the attempt span is stamped from ---------------------------------
# The builder read the record twice: once for the sentence in the attempt span, once for the backup note it wrote after
# the documents span. The restamp rewrites the span only, so on 15 December 2026 run 49483648208 published "The encrypted
# raw-day backup was not kept for this run, so the day's replay input is on the runner only" beside a span naming its own
# success, while the encrypted day sat in release asset raw-2026-12-15-49483648208. The page said the opposite of what
# the run did. One record, one read: this stages exactly that pair, a failed attempt whose record says the backup did not
# run followed by a publishing run whose record says it was kept, and holds the footer to the record.
pairs = Path(tempfile.mkdtemp())
(pairs / 'site').mkdir()
failed_record = pairs / 'failed.json'
failed_record.write_text(json.dumps({'outcome': 'failure', 'attempted_at_display': '15 December 2026, 03:22 UTC',
                                     'data_through': '2026-12-14', 'raw_backup': 'not running'}), encoding='utf-8')
stale_note = LA.backup_note(failed_record)
assert stale_note.startswith('The encrypted raw-day backup was not kept'), stale_note
pair_page = pairs / 'site' / 'p1.html'
pair_page.write_text("<div class='src'>Data collected 2026-12-15. <span id='attempt'>"
                     + LA.sentence('2026-12-15', failed_record)
                     + " </span> <span id='docstamp'>Documents.</span> " + stale_note
                     + " Every row.</div>", encoding='utf-8')
# the run that followed succeeded and kept the day
kept_record = pairs / 'kept.json'
kept_record.write_text(json.dumps({'outcome': 'success', 'attempted_at_display': '15 December 2026, 07:39 UTC',
                                   'data_through': '2026-12-15', 'raw_backup': 'kept', 'run': '49483648208',
                                   'refresh_conclusion': 'success'}), encoding='utf-8')
assert LA.stamp_site(pairs, kept_record) == ['p1.html'], 'the restamp did not rewrite the page'
body = pair_page.read_text(encoding='utf-8')
assert 'not kept' not in body, \
    'the page still says the day was not kept while the record says it was, and the note is outside the restamped span: ' + body
span = re.sub(r'<[^>]+>', '', LA.SPAN.search(body).group(0)).strip()
assert span == LA.footer('2026-12-15', kept_record), (span, LA.footer('2026-12-15', kept_record))
assert LA.check_site(pairs, kept_record) == [], LA.check_site(pairs, kept_record)
# and when the record does say the day was not kept, the note is inside the span, from the same read, so a later
# restamp cannot leave it behind either
assert LA.stamp_site(pairs, failed_record) == ['p1.html']
body = pair_page.read_text(encoding='utf-8')
span = re.sub(r'<[^>]+>', '', LA.SPAN.search(body).group(0)).strip()
assert span == LA.footer('2026-12-15', failed_record) and 'not kept' in span, span
assert body.count('not kept') == 1, body
assert LA.check_site(pairs, failed_record) == [], LA.check_site(pairs, failed_record)

print('ok: the backup note is read once, from the record the attempt span is stamped from')

# ---- a day the backstop had to publish says so, and a hand dispatch still says what it is ------------------------------
# Main's condition on the 07:45Z guarantee: if the backstop ever has to fire, the record must show it was used. The
# sentence reads from the record's own published_by, so the workflow input and the record are checked here together.
backstop = rec('backstop', {'outcome': 'success', 'workflow_conclusion': 'success', 'run': '777',
                            'attempted_at_display': '23 December 2026, 07:58 UTC',
                            'published_by': {'run': '777', 'event': 'workflow_dispatch',
                                             'reason': 'the schedule had not fired by 07:45Z'}})
said = LA.sentence('2026-12-23', backstop)
assert said == ('Last refresh attempt: 23 December 2026, 07:58 UTC, succeeded (run 777). The day was published by the '
                'backstop (run 777) because the schedule had not fired by 07:45Z, not by the schedule.'), said

hand = rec('hand', {'outcome': 'success', 'workflow_conclusion': 'success', 'run': '778',
                    'attempted_at_display': '23 December 2026, 09:00 UTC',
                    'published_by': {'run': '778', 'event': 'workflow_dispatch', 'reason': ''}})
said = LA.sentence('2026-12-23', hand)
assert 'published by a manual dispatch (run 778), not by the schedule or the watchdog' in said, said
assert 'backstop' not in said, said

# and the two ends of that: the workflow declares the input and hands it to the job that writes the record
workflow = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
assert '      reason:' in workflow, 'daily.yml has no reason input for the backstop to fill'
assert 'RUN_REASON: ${{ inputs.reason }}' in workflow, 'daily.yml does not pass the reason to the job that writes it'

print('ok: the backstop reason reaches the record and the page, and a hand dispatch still reads as one')
