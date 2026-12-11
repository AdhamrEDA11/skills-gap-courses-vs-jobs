#!/usr/bin/env python3
"""The last refresh attempt, written on both outcomes so a page can say why its data stops where it does.

A failed run never commits its data, so the site kept publishing a date with nothing to show that the pipeline was
failing. The notify job runs on success and on failure, so it writes site/last_attempt.json and commits it; every page
then states two things, the day the data reaches and the last time a refresh was attempted and how it went.

A page must never claim an outcome it does not know. If the record is missing, unreadable, or does not say success or
failure, the footer keeps the data date alone and says nothing about an attempt.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / 'site' / 'last_attempt.json'
OK, FAILED = 'success', 'failure'


def write(record, path=None):
    """Write the record the notify job commits. Kept tiny and stable: the site reads it on every build."""
    path = RECORD if path is None else Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return path


def read(path=None):
    path = RECORD if path is None else Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def backup_note(path=None):
    """What to say about the encrypted raw-day backup. Silence only when the record says it ran.

    JOB_RAW_KEY is a repository secret. While it is unset the raw job day stays on the runner and is lost, which is the
    replay input for a recompute; the run already says so in its own summary, and the pages have to say it too rather
    than leave it invisible."""
    record = read(path)
    if not record:
        return ''
    state = (record.get('raw_backup') or '').strip()
    if state == 'kept':
        return ''
    if state == 'not running':
        return ("The encrypted raw-day backup did not run: JOB_RAW_KEY is not set, so this day's replay input was not "
                'kept off the runner.')
    return ''


def sentence(data_through, path=None):
    """The sentence that follows 'Data collected <date>.' on every page. Empty when the outcome is not known."""
    record = read(path)
    if not record:
        return ''
    outcome = (record.get('outcome') or '').strip()
    when = (record.get('attempted_at_display') or '').strip()
    if outcome not in (OK, FAILED) or not when:
        return ''
    run = (record.get('run') or '').strip()
    tail = f' (run {run})' if run else ''
    if outcome == OK:
        return f'Last refresh attempt: {when}, succeeded{tail}.'
    # "nothing newer is published" is a claim about the date the sentence sits next to, so it is only made when the
    # record says what the failed attempt reached and the page is not past it. On 11 December 2026 a site carrying the
    # 11 December run's data printed the previous run's failure line beside it, which is a contradiction a reader cannot
    # resolve. A page whose data is newer than the failed attempt was published by a later run, and says so.
    reached = (record.get('data_through') or '').strip()
    page = str(data_through or '').strip()
    if reached and page:
        if page > reached:
            # the page carries data newer than the failed attempt reached, so something newer was published
            return f'Last refresh attempt: {when}, failed{tail}; the data on this page was published after that attempt.'
        if page == reached:
            # the page stops exactly where the failed attempt stopped, which is the case this sentence exists for
            return f'Last refresh attempt: {when}, failed{tail}, so nothing newer is published.'
        # the page is behind what the attempt reached: newer data exists, so it is not claimed that none does
        return f'Last refresh attempt: {when}, failed{tail}.'
    return f'Last refresh attempt: {when}, failed{tail}, so nothing newer is published.'


DATA = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
SPAN = re.compile(r"<span id=['\"]attempt['\"]>.*?</span>", re.S)
# The site builder writes the sentence as plain text in the footer, with no span around it, so a restamp that only
# rewrote a span changed nothing: the served footer kept the previous run's attempt ("18:19 UTC") beside a record that
# said the attempt had just happened. The sentence is matched by its own shape, which is the only anchor the page has.
PLAIN = re.compile(r'Last refresh attempt: [^<]*?\.\s*')     # with the space after it, so a restamp is idempotent
DATA_DOT = re.compile(r'Data collected \d{4}-\d{2}-\d{2}\.')


def stamp_site(root=ROOT, path=None):
    """Write the attempt sentence into every page from the record the repository holds.

    The page is built before the notify job writes the record, so a page built at 18:22 and a record written at 18:55
    disagreed about the same attempt - one event, two times, and no reader could tell which was right. The notify job
    commits the record and then calls this, so the sentence a reader sees is the one in the file beside it."""
    record = read(path)
    changed = []
    for page in sorted((Path(root) / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        if not DATA.search(body):
            continue          # a page with no data date has nothing to say about an attempt either
        # the sentence depends on the date the page carries, so it is computed per page rather than once
        found = DATA.search(body)
        text = sentence(found.group(1), path) if (record and found) else ''
        if SPAN.search(body):
            span = f'<span id="attempt">{text + " " if text else ""}</span>'
            new = SPAN.sub(span, body, count=1)
        elif PLAIN.search(body):
            new = PLAIN.sub(text + (' ' if text else ''), body, count=1)
        elif text:
            # a page built before any record existed carries the data date alone; the sentence goes after it, once
            new = DATA_DOT.sub(lambda m: m.group(0) + ' ' + text, body, count=1)
        else:
            new = body
        if new != body:
            page.write_text(new, encoding='utf-8')
            changed.append(page.name)
    return changed


def main(argv=None, root=ROOT):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--stamp-site' in argv:
        expect = (os.environ.get('GITHUB_RUN_ID') or '').strip()
        record = read()
        named = ((record or {}).get('run') or '').strip()
        if expect and named and named != expect:
            print(f'::error::the attempt record names run {named} but this run is {expect}, so a page rewritten from it '
                  'would print another run\'s outcome beside this run\'s data')
            return 1
        changed = stamp_site(root)
        print(f'attempt sentence written into {len(changed)} page(s) from {RECORD}')
        return 0
    print(__doc__)
    return 0
