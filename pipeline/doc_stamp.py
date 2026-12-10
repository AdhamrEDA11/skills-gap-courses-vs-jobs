"""Which run the documents in docs/ belong to, written beside them and checked against the run's own log.

On 10 December 2026 the documents step failed, the failure was tolerated by continue-on-error, the documents tests were
gated on that same step so they were skipped, and both commits stage docs/ only when it succeeded. The result was a site
built at 19:12 sitting beside documents built at 08:25, both headed "10 Dec", with nothing anywhere saying so. The run
stamp closes that: the documents step writes it as its last act, so a step that failed leaves the old stamp in place; the
check at the end of the run compares the stamp with the run log and fails the run; and the site prints the stamp, so a
reader sees which run the documents belong to.

  python pipeline/doc_stamp.py --write   write docs/run_stamp.json from data/history/pipeline_run.csv
  python pipeline/doc_stamp.py --check   exit 1 when the documents are not this run's
"""
import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAMP = Path('docs') / 'run_stamp.json'
SITE_SPAN = re.compile(r"<span id=[\"\']docstamp[\"\']>.*?</span>", re.S)


def current(root=ROOT):
    """The run the repository is at now, read from the run log the pipeline writes: its date and its start stamp."""
    path = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
    rows = list(csv.DictReader(open(path, newline='', encoding='utf-8')))
    if not rows:
        raise SystemExit(f'doc_stamp: {path} has no rows, so the run the documents belong to cannot be named')
    run = max(r['run_date'] for r in rows)
    stamp = max(r['run_ts'] for r in rows if r['run_date'] == run)
    return dict(run_date=run, run_ts=stamp, run_id=os.environ.get('GITHUB_RUN_ID', ''),
                sha=os.environ.get('GITHUB_SHA', ''))


def read(root=ROOT):
    path = Path(root) / STAMP
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def stamp_site(root, stamp):
    """Write the documents' run into every page's footer span, which the site builder leaves as the unbuilt wording.

    The site is drawn before the documents are built, so the page cannot know the stamp at draw time. This runs as the
    documents step's last act, before the commit: a step that failed leaves the page saying the documents were not
    rebuilt in this run, which is true, and a step that succeeded names the run they came from."""
    text = f'documents built from run {stamp["run_date"]} {stamp["run_ts"]}'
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


def write(root=ROOT):
    stamp = current(root)
    (Path(root) / STAMP).write_text(json.dumps(stamp, indent=2) + '\n', encoding='utf-8')
    pages = stamp_site(root, stamp)
    if pages:
        print(f'run stamp written into {len(pages)} page(s): {", ".join(pages)}')
    return stamp


def main(argv=None, root=ROOT):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--write' in argv:
        stamp = write(root)
        print(f'run stamp written: {STAMP} is run {stamp["run_date"]} {stamp["run_ts"]}')
        return 0
    have, now = read(root), current(root)
    if have is None:
        print(f'::error::the documents carry no run stamp ({STAMP} is missing), so they cannot be shown to be this '
              "run's; docs/ and the PDFs are from an earlier run")
        return 1
    if str(have.get('run_ts') or '') != str(now['run_ts']):
        behind = ('behind the site' if str(have.get('run_ts') or '') < str(now['run_ts'])
                  else 'stamped with a later run than the run log holds')
        print(f'::error::the documents are {behind}: {STAMP} says {have.get("run_date")} {have.get("run_ts")}, this '
              f'run is {now["run_date"]} {now["run_ts"]}. docs/ and the PDFs were not rebuilt by this run, so they '
              'are an earlier run\'s and must not be read as this one\'s')
        return 1
    print(f'ok documents: {STAMP} is this run, {have["run_date"]} {have["run_ts"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
