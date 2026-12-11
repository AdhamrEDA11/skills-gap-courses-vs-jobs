"""A page must say when a refresh was last attempted, and must never claim an outcome it does not know.

A failed run commits no data, so the site kept publishing a date with no sign that the pipeline was failing: the served
pages read "Data collected 2026-12-10" while every refresh run after 10 December stopped before the commit. This proves
the footer sentence for a failed attempt, for a successful one, and the three cases where it must stay silent.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import last_attempt as LA


d = Path(tempfile.mkdtemp())


def rec(name, body):
    p = d / f'{name}.json'
    p.write_text(json.dumps(body), encoding='utf-8')
    return p


failed = rec('failed', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 09:11 UTC'})
assert LA.sentence('2026-12-10', failed) == \
    'Last refresh attempt: 11 December 2026, 09:11 UTC, failed, so nothing newer is published.', LA.sentence('2026-12-10', failed)

ok = rec('ok', {'outcome': 'success', 'attempted_at_display': '11 December 2026, 11:40 UTC'})
assert LA.sentence('2026-12-11', ok) == 'Last refresh attempt: 11 December 2026, 11:40 UTC, succeeded.', LA.sentence('2026-12-11', ok)

# a page whose data is newer than the failed attempt must not say nothing newer is published: on 11 December 2026 the
# served site carried the 11 December run's data and printed the previous run's failure line beside it, which a reader
# cannot resolve
older = rec('older', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 15:20 UTC',
                      'data_through': '2026-12-10'})
newer_page = LA.sentence('2026-12-11', older)
assert newer_page == ('Last refresh attempt: 11 December 2026, 15:20 UTC, failed; the data on this page was published '
                      'after that attempt.'), newer_page
assert 'nothing newer is published' not in newer_page, newer_page
# a page that stops exactly where the failed attempt stopped is the case the clause exists for
assert LA.sentence('2026-12-10', older) == \
    'Last refresh attempt: 11 December 2026, 15:20 UTC, failed, so nothing newer is published.', LA.sentence('2026-12-10', older)
# and a page that is behind what the attempt reached does not claim nothing newer either
ahead = rec('ahead', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 15:20 UTC',
                      'data_through': '2026-12-11'})
behind = LA.sentence('2026-12-10', ahead)
assert 'nothing newer' not in behind, behind
# a record that does not say what it reached keeps the original sentence, which is the only one it can support
assert LA.sentence('2026-12-10', rec('noreach', {'outcome': 'failure',
                                                 'attempted_at_display': '11 December 2026, 15:20 UTC'})) == \
    'Last refresh attempt: 11 December 2026, 15:20 UTC, failed, so nothing newer is published.'

# a run that correctly found nothing to do is not an attempt, and says nothing
skipped = rec('skipped', {'outcome': 'skipped', 'attempted_at_display': '11 December 2026, 11:40 UTC'})
assert LA.sentence('2026-12-10', skipped) == '', LA.sentence('2026-12-10', skipped)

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

# the shape the site builder actually writes: the sentence is plain text in the footer with no span, so a restamp that
# only knew about spans changed nothing and the served page kept the previous attempt (run 122 served "18:19 UTC" beside
# a record written minutes earlier). The sentence is found by its own shape.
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

# a record that names a different run than the one being restamped is a refusal, not a page: on 11 December 2026 a page
# printed "succeeded" while the committed record for the same attempt said failure
import os
cli = Path(tempfile.mkdtemp())
(cli / 'site').mkdir()
(cli / 'site' / 'p1.html').write_text("<div class='src'>Data collected 2026-12-10. <span id='attempt'>old</span></div>",
                                      encoding='utf-8')
(cli / 'site' / 'last_attempt.json').write_text(json.dumps({'outcome': 'failure', 'run': '48840856581',
                                                            'attempted_at_display': '11 December 2026, 18:55 UTC',
                                                            'data_through': '2026-12-10'}), encoding='utf-8')
keep = LA.RECORD
LA.RECORD = cli / 'site' / 'last_attempt.json'
try:
    os.environ['GITHUB_RUN_ID'] = '48846103429'
    assert LA.main(['--stamp-site'], root=cli) == 1, 'a record naming another run was accepted'
    os.environ['GITHUB_RUN_ID'] = '48840856581'
    assert LA.main(['--stamp-site'], root=cli) == 0
    assert 'failed' in (cli / 'site' / 'p1.html').read_text(encoding='utf-8')
    assert 'succeeded' not in (cli / 'site' / 'p1.html').read_text(encoding='utf-8')
finally:
    LA.RECORD = keep
    os.environ.pop('GITHUB_RUN_ID', None)

print('ok: the footer states a failed attempt and a successful one, and stays silent when the outcome is unknown')

# --- the raw-day backup, which is off while JOB_RAW_KEY is unset ------------------------------------------------
not_kept = rec('nokept', {'outcome': 'failure', 'attempted_at_display': '11 December 2026, 09:11 UTC',
                          'raw_backup': 'not running'})
note = LA.backup_note(not_kept)
assert note.startswith('The encrypted raw-day backup did not run'), note
assert 'JOB_RAW_KEY' in note

kept = rec('kept', {'outcome': 'success', 'attempted_at_display': '11 December 2026, 11:40 UTC', 'raw_backup': 'kept'})
assert LA.backup_note(kept) == '', 'a backup that ran must not be announced as missing'

assert LA.backup_note(d / 'missing.json') == '', 'no record is not evidence that the backup failed'
assert LA.backup_note(rec('unstated', {'outcome': 'failure'})) == '', 'an unstated backup state claims nothing'

print('ok: the raw-day backup is named on the page when it did not run, and stays quiet when it did')
