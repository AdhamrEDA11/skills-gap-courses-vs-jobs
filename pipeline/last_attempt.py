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

    JOB_RAW_KEY is a repository secret and it is set; the raw step writes the encrypted day whenever it runs, and the
    refresh job reports that as its raw output. This note speaks only when that output says the day was not kept."""
    record = read(path)
    if not record:
        return ''
    state = (record.get('raw_backup') or '').strip()
    if state == 'kept':
        return ''
    if state == 'not running':
        # No cause is named: the record says the backup was not kept, and the run's own log is where the reason lives.
        # It said "JOB_RAW_KEY is not set" for every day since 7 December 2026, when the key was set and the backup ran.
        return ("The encrypted raw-day backup was not kept for this run, so the day's replay input is on the runner "
                "only.")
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
    # No clause here about what is or is not published. On 11 December 2026 a page carrying run 122's data printed
    # "failed (run 48863552966), so nothing newer is published": the record's data date matched the page's, so the
    # sentence concluded nothing newer existed while the page beside it carried exactly that. A record that names an
    # attempt cannot say what a later run published, so the only thing said about publishing is the one two committed
    # facts support: the page's own data date being past the day the failed attempt reached.
    reached = (record.get('data_through') or '').strip()
    page = str(data_through or '').strip()
    if reached and page and page > reached:
        return f'Last refresh attempt: {when}, failed{tail}; the data on this page was published after that attempt.'
    return f'Last refresh attempt: {when}, failed{tail}.'


DATA = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
SPAN = re.compile(r"<span id=['\"]attempt['\"]>.*?</span>", re.S)
# The builder wraps the sentence in `<span id='attempt'>`, and this file had no entry point, so every
# `python pipeline/last_attempt.py --stamp-site` in the workflow defined a function and exited 0 without touching a page:
# on 11 December 2026 run 122 committed a record naming its own attempt beside a footer still carrying run 121's. The
# entry point below is the fix; matching the plain sentence as well is a fallback for a builder that stops writing the
# span, so the restamp cannot go quiet again if the markup changes.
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


def check_site(root=ROOT, path=None):
    """[(page, what it says, what the record says)] for every page whose sentence is not the record's.

    The restamp above is silent when it finds nothing to rewrite, and on 11 December 2026 that is exactly what happened:
    run 122 committed a record naming its own attempt beside a page still carrying run 121's, and nothing failed. A
    restamp that changes nothing must be told apart from one that had nothing to change, so this reads the pages back."""
    record = read(path)
    bad = []
    for page in sorted((Path(root) / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        found = DATA.search(body)
        if not found:
            continue
        want = sentence(found.group(1), path)
        hit = SPAN.search(body) or PLAIN.search(body)
        got = re.sub(r'<[^>]+>', '', hit.group(0)).strip() if hit else ''
        if got != want.strip():
            bad.append((page.name, got, want))
    return bad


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
        if '--check' in argv:
            bad = check_site(root)
            for page, got, want in bad:
                print(f'::error::{page} says {got!r} and the record says {want!r}')
            if bad:
                return 1
            print(f'every page carries the sentence in {RECORD}')
        return 0
    print(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
