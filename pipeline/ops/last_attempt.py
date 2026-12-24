import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""The last refresh attempt, written on both outcomes so a page can say why its data stops where it does.

A failed run never commits its data, so the site kept publishing a date with nothing to show that the pipeline was
failing. The notify job runs on success and on failure, so it writes site/last_attempt.json and commits it; every page
then states two things, the day the data reaches and the last time a refresh was attempted and how it went.

A page must never claim an outcome it does not know. If the record is missing, unreadable, or does not give a known
outcome, the footer keeps the data date alone and says nothing about an attempt.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'site' / 'last_attempt.json'
OK, FAILED, SKIPPED = 'success', 'failure', 'no refresh needed'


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
    if not record or record.get('outcome') == SKIPPED:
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
    if outcome not in (OK, FAILED, SKIPPED) or not when:
        return ''
    run = (record.get('run') or '').strip()
    tail = f' (run {run})' if run else ''
    if outcome == SKIPPED:
        text = (f'Last refresh attempt: {when}, skipped because no refresh was needed{tail}; this run published no new '
                'data.')
        # Who published the day this run skipped over. A skip is the same sentence whoever did it, and on 16 December
        # 2026 the scheduled slot skipped over a day a hand had dispatched: the alert says so, and the page beside it
        # would otherwise leave a reader to assume the schedule carried the day.
        by = record.get('published_by') or {}
        if str(by.get('event') or '') == 'workflow_dispatch':
            named = str(by.get('run') or '').strip()
            why = str(by.get('reason') or '').strip()
            if why:
                text += (f' The day was published by the backstop'
                         + (f' (run {named})' if named else '') + f' because {why}, not by the schedule.')
            else:
                text += (f' The day was published by a manual dispatch'
                         + (f' (run {named})' if named else '') + ', not by the schedule or the watchdog.')
        return text
    if outcome == OK:
        if record.get('refresh_conclusion') == OK and record.get('documents_conclusion') == FAILED:
            text = f'Last refresh attempt: {when}, the refresh job succeeded but the documents job failed{tail}.'
            repair = str(record.get('documents_rebuild_run') or '')
            if repair.isdecimal():
                text += f' A later build rebuilt the PDFs (run {repair}).'
        elif record.get('workflow_conclusion') == OK:
            text = f'Last refresh attempt: {when}, succeeded{tail}.'
        else:
            text = f'Last refresh attempt: {when}, the refresh job succeeded{tail}.'
        # Who published the day. A successful run is the same sentence whoever started it, and on 17 December 2026 the
        # scheduler dropped every fire and a hand dispatch published the day: the page beside the data would otherwise
        # credit the automation with it.
        by = record.get('published_by') or {}
        if str(by.get('event') or '') == 'workflow_dispatch':
            named = str(by.get('run') or '').strip()
            why = str(by.get('reason') or '').strip()
            if why:
                text += (' The day was published by the backstop'
                         + (f' (run {named})' if named else '') + f' because {why}, not by the schedule.')
            else:
                text += (' The day was published by a manual dispatch'
                         + (f' (run {named})' if named else '') + ', not by the schedule or the watchdog.')
        return text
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


def footer(data_through=None, path=None):
    """The whole footer a page shows: the attempt sentence and, from the same record, the backup note.

    The two were written from two reads of the record. The builder put the sentence in the attempt span and the note
    after the documents span, so the restamp rewrote the sentence and left the note: on 15 December 2026 run 49483648208
    published "The encrypted raw-day backup was not kept for this run" beside a span naming its own success, while the
    encrypted day sat in release asset raw-2026-12-15-49483648208. One record, one read, one string: they cannot
    disagree."""
    text = sentence(data_through, path)
    if not text:
        return ''
    note = backup_note(path)
    return f'{text} {note}' if note else text


DATA = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
SPAN = re.compile(r"<span id=['\"]attempt['\"]>.*?</span>", re.S)
# The documents line is written by the documents step, before the run knows how its own documents job ended, so it is
# restamped here from the record like the attempt sentence beside it. It is a separate span because the sentence it
# qualifies belongs to docs/run_stamp.json: this one only says what became of the build that line names.
DOCSTAMP = re.compile(r"<span id=['\"]docstamp['\"]>.*?</span>", re.S)
DOCNOTE = re.compile(r"\s*<span id=['\"]docstamp_note['\"]>.*?</span>", re.S)
# The note a builder wrote outside the span from its own read of the record. The restamp removes it, so a page built by
# the old builder converges on one read instead of keeping the note that read produced.
LEGACY_NOTE = re.compile(r"\s*The encrypted raw-day backup was not kept for this run, so the day['\u2019]s replay "
                         r"input is on the runner only\.")
# The builder wraps the sentence in `<span id='attempt'>`, and this file had no entry point, so every
# `python pipeline/ops/last_attempt.py --stamp-site` in the workflow defined a function and exited 0 without touching a page:
# on 11 December 2026 run 122 committed a record naming its own attempt beside a footer still carrying run 121's. The
# entry point below is the fix; matching the plain sentence as well is a fallback for a builder that stops writing the
# span, so the restamp cannot go quiet again if the markup changes.
PLAIN = re.compile(r'Last refresh attempt: [^<]*?\.(?: A later build rebuilt the PDFs \(run \d+\)\.)?\s*')     # with the space after it, so a restamp is idempotent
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
        text = footer(found.group(1), path) if (record and found) else ''
        # the note a builder wrote from its own read is dropped before the comparison, so a page whose only difference is
        # that note is still written: stripping it into `body` and then comparing against `body` changed nothing and
        # left ten pages carrying the note on 15 December 2026
        stripped = LEGACY_NOTE.sub('', body)
        if SPAN.search(stripped):
            span = f'<span id="attempt">{text + " " if text else ""}</span>'
            new = SPAN.sub(span, stripped, count=1)
        elif PLAIN.search(stripped):
            new = PLAIN.sub(text + (' ' if text else ''), stripped, count=1)
        elif text:
            # a page built before any record existed carries the data date alone; the sentence goes after it, once
            new = DATA_DOT.sub(lambda m: m.group(0) + ' ' + text, stripped, count=1)
        else:
            new = stripped
        if new != body:
            page.write_text(new, encoding='utf-8')
            changed.append(page.name)
    return changed


def documents_note(record=None, path=None, root=ROOT):
    """What the documents line must add once the run's own documents job has ended, from the record alone.

    The line "Documents built from the 2026-12-16 data (run 49709566989)" was true about the bytes and false about the
    run: that run's documents job failed its own check, and the PDFs a reader downloads were rebuilt afterwards by
    docs-pdf run 49734365067 at 06:23 UTC. A line that names a run has to survive that run's own conclusion, so this
    speaks only when the record's documents answer is about the run the line names, and says which build replaced it."""
    record = read(path) if record is None else record
    if not record:
        return ''
    conclusion = (record.get('documents_conclusion') or '').strip()
    if conclusion != FAILED:
        return ''
    about = str(record.get('documents_conclusion_run') or record.get('run') or '').strip()
    import doc_stamp
    stamp = doc_stamp.read(root) or {}
    built = str(stamp.get('run_id') or '').strip()
    if not built or built == 'local' or built != about:
        # the line names another build (or none): a note here would attach this run's outcome to a set it never touched
        return ''
    repair = record.get('documents_repair') or {}
    run, when = str(repair.get('run') or '').strip(), (repair.get('at_display') or '').strip()
    if run and when:
        return f"That run's documents job failed its own check; the PDFs were rebuilt at {when} by run {run}."
    # nothing is claimed about what came after: a note that says no later build replaced it would be a claim about
    # builds this record does not list, and the reader can see the PDFs' own build date on the release
    return "That run's documents job failed its own check."


def stamp_documents(root=ROOT, path=None):
    """Write that note after the documents span on every page, or take it away when the record no longer supports one."""
    record = read(path)
    note = documents_note(record, path, root)
    changed = []
    for page in sorted((Path(root) / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        if not DOCSTAMP.search(body):
            continue
        stripped = DOCNOTE.sub('', body)
        if note:
            span = f' <span id="docstamp_note">{note}</span>'
            new = DOCSTAMP.sub(lambda m: m.group(0) + span, stripped, count=1)
        else:
            new = stripped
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
        want = footer(found.group(1), path)
        hit = SPAN.search(body) or PLAIN.search(body)
        got = re.sub(r'<[^>]+>', '', hit.group(0)).strip() if hit else ''
        if got != want.strip():
            bad.append((page.name, got, want))
        # the documents note is a second read of the same record, so it is checked the same way: a page that names a run
        # whose documents job failed may not sit beside a record that says so with nothing on the page saying it
        want_note = documents_note(record, path, root)
        hit_note = DOCNOTE.search(body)
        got_note = re.sub(r'<[^>]+>', '', hit_note.group(0)).strip() if hit_note else ''
        if got_note != want_note.strip():
            bad.append((page.name, got_note or 'no documents note', want_note))
        elif LEGACY_NOTE.search(SPAN.sub('', body, count=1)):
            # the note is a second read of the record, and a second read is how the two came to disagree
            bad.append((page.name, 'a raw-day backup note outside the attempt span', want))
    return bad


def main(argv=None, root=ROOT):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--stamp-site' in argv:
        # A stale record is something to overwrite, never a reason to stop: the commit step writes this run's record
        # immediately before it calls this, so refusing to touch a page because the record on disk names an older or
        # cancelled run would block the day for a record that is about to be replaced. This used to refuse, and that
        # refusal stopped run 119's commit on a record written by the cancelled run before it.
        record = read()
        named = ((record or {}).get('run') or '').strip()
        changed = stamp_site(root)
        print(f'attempt sentence written into {len(changed)} page(s) from {RECORD}'
              + (f', which names run {named}' if named else ''))
        docs_changed = stamp_documents(root)
        print(f'documents note written into {len(docs_changed)} page(s)'
              + (f': {documents_note()}' if documents_note() else ' (the record supports none)'))
        if '--check' in argv:
            expect = (os.environ.get('GITHUB_RUN_ID') or '').strip()
            problems = []
            if expect and named and named != expect:
                # not a stale record any more: the step wrote one for this run just before, so a record naming another
                # run means the write did not happen, and a page would carry another run's outcome beside this run's data
                problems.append(f'the record this commit would publish names run {named}, and this run is {expect}: '
                                'the record was not written for this run')
            for page, got, want in check_site(root):
                problems.append(f'{page} says {got!r} and the record says {want!r}')
            for problem in problems:
                print(f'::error::{problem}')
            if problems:
                return 1
            print(f'every page carries the sentence in {RECORD}')
        return 0
    print(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
