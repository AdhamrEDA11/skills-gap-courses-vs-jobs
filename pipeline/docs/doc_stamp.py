"""Which run the documents in docs/ belong to, written beside them and checked against the run's own log.

On 10 December 2026 the documents step failed, the failure was tolerated by continue-on-error, the documents tests were
gated on that same step so they were skipped, and both commits stage docs/ only when it succeeded. The result was a site
built at 19:12 sitting beside documents built at 08:25, both headed "10 Dec", with nothing anywhere saying so. The run
stamp closes that: the documents step writes it as its last act, so a step that failed leaves the old stamp in place; the
check at the end of the run compares the stamp with the run log and fails the run; and the site prints the stamp, so a
reader sees which run the documents belong to.

On 10 December 2026 run 48661415847 showed why the write cannot be the step's last act alone. The stamp was
written only at the end, every documents step failed before reaching that line, so the stamp was always
missing: the documents job, which reads committed files and can only report what it finds, could only ever say
"missing" while the real fault was that the thing which creates the stamp ran after the thing which needs it.
The write therefore happens twice: once as soon as the documents and PDFs have been rebuilt from this run's
exports, marked incomplete, and once at the end, marked complete. A step that dies in between leaves a stamp
that names its run and says the rebuild stopped partway, which is the honest reading of that state.

  python pipeline/docs/doc_stamp.py --write --partial   write the stamp as soon as the documents are rebuilt, marked
                                                   incomplete, so a step that dies later still names its run
  python pipeline/docs/doc_stamp.py --write             write it again when the step has finished, marked complete
  python pipeline/docs/doc_stamp.py --check             exit 1 when the documents are not this run's, or are a
                                                   partial rebuild of it
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAMP = Path('docs') / 'run_stamp.json'
DOC_SETS = ('docs', 'Analysis-and-Design')   # every folder the stamp's digest covers
SITE_SPAN = re.compile(r"<span id=[\"\']docstamp[\"\']>.*?</span>", re.S)


def head_commit(root=ROOT):
    """The commit this tree is at, which inside a run is the commit the day's data landed as.

    Not GITHUB_SHA: that is the commit the run was dispatched from, a different fact. The documents step runs after the
    data commit, so HEAD is that commit and the stamp is written with it; reading GITHUB_SHA here made the two disagree.
    On 19 December 2026 every released PDF's first page said "commit 8b82d4a" (run 50475507195's dispatch head) while
    docs/run_stamp.json named a04952d, the commit the day's data landed as: two records of one fact, written in two
    places, which is the fault this file exists to prevent.
    """
    try:
        return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def current(root=ROOT):
    """The run the repository is at now, read from the run log the pipeline writes: its date and its start stamp."""
    path = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
    rows = list(csv.DictReader(open(path, newline='', encoding='utf-8')))
    if not rows:
        raise SystemExit(f'doc_stamp: {path} has no rows, so the run the documents belong to cannot be named')
    run = max(r['run_date'] for r in rows)
    stamp = max(r['run_ts'] for r in rows if r['run_date'] == run)
    return dict(run_date=run, run_ts=stamp, run_id=os.environ.get('GITHUB_RUN_ID', ''),
                sha=head_commit(root) or os.environ.get('GITHUB_SHA', ''))


def provenance(root=ROOT):
    """Who built the documents and from what data, in the terms a reader can check.

    A date on its own is not a build. On 11 December 2026 `built_on` held "2026-12-11" for a document rebuilt from the
    previous day's data, so the record read as current when it was not. These four fields answer the question the date
    was standing in for: which run, which commit, which data, and when.
    """
    # A rebuild outside the daily run describes the run whose data it was handed, not itself: fetch_run_exports.py
    # records that run beside the exports it fetched, and its first page must name it. Inside the daily run the record
    # does not exist (the exports are that run's own), so the run's own id is used.
    record = Path(root) / 'data' / 'exports' / 'published_run.json'
    if record.exists():
        held = json.loads(record.read_text(encoding='utf-8'))
        if held.get('run_id') and held.get('run_date'):
            return {'run_id': str(held['run_id']),
                    'commit': held.get('sha') or '',
                    'data_cutoff': held['run_date'],
                    'built_at': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}
    run = current(root)
    commit = run.get('sha') or head_commit(root)
    return {'run_id': run.get('run_id') or 'local',
            'commit': commit,
            'data_cutoff': run['run_date'],
            'built_at': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}


def read(root=ROOT):
    path = Path(root) / STAMP
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def _run_name(stamp):
    """A run as a reader can look it up: its day and its run id, never the timestamp twice.

    The footer used to print "{run_date} {run_ts}", which read "run 2026-12-11 2026-12-11T17:02:16Z" on the live site.
    """
    date, rid = stamp.get('run_date'), stamp.get('run_id')
    if rid and rid != 'local':
        return f'{date} (run {rid})'
    return str(date)


def stamp_site(root, stamp):
    """Write the documents' run into every page's footer span, which the site builder leaves as the unbuilt wording.

    The site is drawn before the documents are built, so the page cannot know the stamp at draw time. This runs as the
    documents step's last act, before the commit: a step that failed leaves the page saying the documents were not
    rebuilt in this run, which is true, and a step that succeeded names the day whose data they were built from and the
    run that published it."""
    # "built from the <day> data (run <id>)", not "rebuilt from run <day>": the second reads as "that run rebuilt the
    # documents", which is false whenever a later build did it. Run 49070325832 published 13 December and its documents
    # job failed; the rebuild was docs-pdf 49075970590, and the footer named the failed run as the rebuilder. The new
    # sentence is true whether the same run built them or a later one did, and it does not contradict the attempt line
    # beside it, which names the run that ran.
    date, rid = stamp.get('run_date'), stamp.get('run_id')
    built_from = f'{date} data' + (f' (run {rid})' if rid and rid != 'local' else '')
    text = f'Documents built from the {built_from}.'
    # a document the run could not draw says so beside the ones it did: the dashboard snapshot needs a browser, and a
    # reader must not read a stale snapshot as this run's
    status = Path(root) / 'data' / 'exports' / 'snapshot_status.json'
    if status.exists():
        try:
            record = json.loads(status.read_text(encoding='utf-8'))
        except ValueError:
            record = {}
        if record.get('rebuilt') is False:
            text += (' The dashboard snapshot was not rebuilt in this run: '
                     + (record.get('reason') or 'the run recorded it as not rebuilt') + '.')
    if not stamp.get('complete', True):
        text += ' The documents step did not complete, so the rebuilt set may be partial.'
    span = f'<span id="docstamp">{text}</span>'
    changed = []
    for page in sorted((Path(root) / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        if not SITE_SPAN.search(body):
            continue
        new = SITE_SPAN.sub(span, body, count=1)
        if new != body:
            page.write_text(new, encoding='utf-8')
            changed.append(page.name)
    return changed


def digest(root=ROOT):
    """A fingerprint of the document set the stamp is written beside: every file under docs/, path and bytes.

    The run stamp names a run, but a name is not evidence that the documents carrying it are the ones that run built.
    On 11 December 2026 the stamp was staged and committed while docs/ was left out of the commit (the documents tests
    gate the docs/ add and the stamp is added separately), so the documents job went green on a document set two runs
    old and the site's footer named a run the documents did not belong to. That is worse than a red run, because it is
    a lie that looks like a pass. The digest makes the two inseparable: written with the stamp, recomputed by --check
    from the committed tree, and a set that did not land fails by name."""
    h = hashlib.sha256()
    # docs/pdf is not committed: it is 11 MB rebuilt on every run and the repository's own commit rule excludes it. A
    # digest over it could never match the committed tree, so the check failed anywhere but inside the run's own working
    # tree, which is exactly where a check is least useful.
    # The design set lives in Analysis-and-Design/ at the root, beside the master PDF it produces, and it is part of the
    # same set: a stamp that described only docs/ would leave the documents a reader opens first outside its guarantee.
    files = []
    for name in DOC_SETS:
        base = Path(root) / name
        if not base.exists():
            continue
        files += [p for p in base.rglob('*')
                  if p.is_file() and p.name != STAMP.name and p.relative_to(base).parts[0] != 'pdf']
    files.sort()
    for p in files:
        h.update(p.relative_to(Path(root)).as_posix().encode('utf-8') + b'\0')
        h.update(p.read_bytes() + b'\0')
    return {'sha256': h.hexdigest(), 'files': len(files)}


def write(root=ROOT, complete=True, commit=None):
    run = current(root)
    prov = provenance(root)
    stamp = {'run_id': prov['run_id'], 'commit': commit or prov['commit'], 'data_cutoff': prov['data_cutoff'],
             'built_at': prov['built_at'], 'run_date': run['run_date'], 'run_ts': run['run_ts'],
             'complete': bool(complete), 'documents': digest(root)}
    (Path(root) / STAMP).write_text(json.dumps(stamp, indent=2) + '\n', encoding='utf-8')
    pages = stamp_site(root, stamp)
    if pages:
        print(f'run stamp written into {len(pages)} page(s): {", ".join(pages)}')
    return stamp



def stamp_site_from_committed(root=ROOT):
    """Write the footer span from the stamp the repository actually holds, not the one this run failed to commit.

    Run 119 rebuilt the documents, their tests failed, docs/ was not committed - and the pages still said "Documents
    rebuilt from run <this run>", because the span was written before the commit decision. A reader comparing the page
    with docs/run_stamp.json at that commit got two different runs. So when the documents are not staged, the site commit
    puts back the committed stamp and the pages are restamped from it: the page names the run the repository holds."""
    stamp = read(root)
    if stamp is None:
        text = 'The documents carry no run stamp in this commit, so the run they came from cannot be named.'
    else:
        # Three states, from what actually happened rather than from what this commit knows. Until 12 December 2026 the
        # sentence said "this run rebuilt them and did not commit them" whatever the documents step had done, so on run
        # 48960305171 - which failed at "Are the documents this run's?" and rebuilt nothing - half the sentence claimed a
        # rebuild that never happened. DOCS_OUTCOME and DOCS_TESTS_OUTCOME are the step outcomes the commit gate reads.
        outcome = (os.environ.get('DOCS_OUTCOME') or '').strip()
        tests = (os.environ.get('DOCS_TESTS_OUTCOME') or '').strip()
        held = _run_name(stamp)
        if outcome == 'success' and tests == 'success':
            text = f'The documents in docs/ were rebuilt and committed by run {held}.'
        elif outcome == 'success':
            text = (f'The documents in docs/ are from run {held}, an earlier run\'s: this run rebuilt them, but they '
                    'were not committed (its documents tests did not pass), so the repository keeps that run\'s.')
        else:
            why = 'was skipped' if outcome in ('skipped', '') else 'failed'
            text = (f'The documents in docs/ are from run {held}, an earlier run\'s: this run\'s documents step {why}, '
                    'so it rebuilt nothing and the repository keeps that run\'s.')
        # True of the bytes a reader gets, which are not one set: the documents in docs/ are the repository's, while the
        # dashboard snapshot in dashboard/ is committed every run and so is this run's.
        text += ' The dashboard snapshot in dashboard/ is this run\'s.' 
    span = f'<span id="docstamp">{text}</span>'
    changed = []
    for page in sorted((Path(root) / 'site').glob('*.html')):
        body = page.read_text(encoding='utf-8')
        if not SITE_SPAN.search(body):
            continue
        new = SITE_SPAN.sub(span, body, count=1)
        if new != body:
            page.write_text(new, encoding='utf-8')
            changed.append(page.name)
    print(f'restamped {len(changed)} page(s) from the committed run stamp: {text}')
    return 0



def refresh_digest(root=ROOT):
    """Rewrite the stamp's document digest from the tree as it now stands, leaving the run it names untouched.

    The site commit writes the stamp, then rebuilds the documents so the PDFs print the data commit, and that rebuild can
    change tracked files: on 16 December 2026 it changed three dashboard SVGs, because the published set had been written
    between the two builds. The stamp's digest then described the set from before the rebuild, the documents job failed
    with "the stamp names this run but the documents committed beside it are not the set it was written with", and the
    day shipped with its documents job red while every byte in docs/ was that run's.

    So the digest is refreshed after the last build, and only the digest: run_id, commit, built_at and complete stay
    exactly as the PDFs printed them. The stamp still says which run the documents belong to; it stops disagreeing with
    the bytes beside it.
    """
    have = read(root)
    if have is None:
        print(f'::error::{STAMP} is missing, so there is no stamp to refresh')
        return 1
    before = (have.get('documents') or {}).get('sha256', '')
    have['documents'] = digest(root)
    (Path(root) / STAMP).write_text(json.dumps(have, indent=2) + '\n', encoding='utf-8')
    print(f'stamp digest refreshed: {before[:12] or "none"} -> {have["documents"]["sha256"][:12]} over '
          f'{have["documents"]["files"]} file(s); the run it names is unchanged ({have.get("run_id") or "no run id"})')
    return 0


def main(argv=None, root=ROOT):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--stamp-site-committed' in argv:
        return stamp_site_from_committed(root)
    if '--digest-only' in argv:
        return refresh_digest(root)
    if '--write' in argv:
        complete = '--partial' not in argv
        # --commit names the commit the day's data landed as, for the run to use after its data commit exists. Without it
        # the stamp takes provenance's commit, which inside a run is the head the run was dispatched from: on 15 December
        # 2026 the stamp said aefcef5 while every released PDF said b5fa189, the data commit.
        named = ''
        if '--commit' in argv:
            named = argv[argv.index('--commit') + 1] if argv.index('--commit') + 1 < len(argv) else ''
            if not named:
                print('::error::--commit needs a sha')
                return 1
        stamp = write(root, complete=complete, commit=named or None)
        print(f'run stamp written: {STAMP} is run {stamp["run_date"]} {stamp["run_ts"]}'
              + ('' if complete else ', marked incomplete until the step finishes'))
        return 0
    have, now = read(root), current(root)
    if have is None:
        print(f'::error::the documents carry no run stamp ({STAMP} is missing), so they cannot be shown to be this '
              "run's; docs/ and the PDFs are from an earlier run")
        return 1
    if have.get('complete') is False:
        print(f'::error::the documents step did not complete: {STAMP} names run {have.get("run_date")} '
              f'{have.get("run_ts")} but records that the rebuild stopped partway, so docs/ and the PDFs are a '
              'partial rebuild of this run and must not be read as a finished one')
        return 1
    # In a run, the question is whether these documents were built by THIS run, and the stamp's run_id answers it
    # directly: the documents step writes it from the running run. run_ts cannot answer it - it belongs to whichever
    # collect last wrote data/history/pipeline_run.csv, and a run that republishes a day already collected does not
    # rewrite that row. On 18 December 2026 run 50267604714 built its documents, passed their tests, and then failed
    # this check because the row still carried the morning collect's timestamp: a red that no honest republish could
    # clear, which is worse than no check at all.
    running = str(now.get('run_id') or '')
    stamped = str(have.get('run_id') or '')
    if running and stamped != running:
        print(f'::error::the documents are not this run\'s: {STAMP} names run {stamped}, this run is {running}. '
              'docs/ and the PDFs were built by another run and must not be read as this one\'s')
        return 1
    # Outside a run there is no id to compare, so the run log is the only tie there is, and it is compared as before.
    if not running and str(have.get('run_ts') or '') != str(now['run_ts']):
        behind = ('behind the site' if str(have.get('run_ts') or '') < str(now['run_ts'])
                  else 'stamped with a later run than the run log holds')
        print(f'::error::the documents are {behind}: {STAMP} says {have.get("run_date")} {have.get("run_ts")}, this '
              f'run is {now["run_date"]} {now["run_ts"]}. docs/ and the PDFs were not rebuilt by this run, so they '
              'are an earlier run\'s and must not be read as this one\'s')
        return 1
    recorded = have.get('documents') or {}
    if recorded.get('sha256'):
        now_docs = digest(root)
        if now_docs['sha256'] != recorded['sha256']:
            print('::error::the stamp names this run but the documents committed beside it are not the set it was '
                  f'written with: {STAMP} records {recorded.get("files")} file(s) hashing {recorded["sha256"][:12]}, '
                  f'the committed docs/ holds {now_docs["files"]} file(s) hashing {now_docs["sha256"][:12]}. The '
                  'documents step built a set that did not land in the commit, so the documents are an earlier '
                  "run's whatever the stamp says")
            return 1
    print(f'ok documents: {STAMP} is this run, {have["run_date"]} {have["run_ts"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
