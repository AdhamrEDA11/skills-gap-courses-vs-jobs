"""Everything the model loads must be final before the documents describe it.

The load guide prints one row count per table, and every one of those numbers comes from run_manifest.table_rows, which
counts the file the model loads. For course_day that file is data/history/course_day.csv, written by the archive rebuild.
The rebuild ran as its own workflow, fired by the daily refresh's completion, so it landed minutes after the documents
had been built and committed: on 20 December 2026 run 50590816996 built the guide counting 10 course days at 06:58Z and
the rebuild added the eleventh at 07:02Z. The guide was one behind the repository before anyone read the PDF, and
doc_numbers then failed on a tree where nothing was wrong except the order.

So the ordering is the property: the rebuild runs inside the daily run, after the raw snapshot it reads has been kept and
after the row-count gate, and before the day is committed, before the artifact copy, and before the documents are built.

On the commit before this one the ordering assertions fail: there is no such step, and the rebuild only ever ran after
the run finished.

Run: python tests/test_archive_before_documents.py
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import run_manifest as RM  # noqa: E402

TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
REBUILD = 'Rebuild the archived course tables before anything counts them'
BEFORE = 'Keep a second copy of the day\'s data (workflow artifact, 90 days), only after the gate has passed'
COMMIT = "Commit the day's history first, with retries"
DOCS = 'Documents and the model diagram (one build, after the data commit, and it is what ships)'
SNAPSHOT = 'Keep the raw snapshot past the artifact window (a release asset, not a repo file)'
GATE = 'A table that lost most of its rows stops the run here'


def at(name):
    """Where a step starts in the workflow text."""
    i = TEXT.find(f'      - name: {name}')
    assert i >= 0, f'no step named {name!r} in daily.yml'
    return i


# ---- the step exists and reads the archive the run itself just kept ------------------------------------------------
assert REBUILD in TEXT, (
    'daily.yml has no step that rebuilds the archived course tables inside the run, so the rebuild lands after the '
    'documents are built and every document that counts the archive is one behind the repository - the 20 December 2026 '
    'guide said 10 course days while the repository held 11')
start = at(REBUILD)
step = TEXT[start:TEXT.find('\n      - name:', start + 10)]
assert 'pipeline/rebuild_archive.py --missing' in step, (
    'the step does not run the rebuild the archive workflow runs: --missing rebuilds the days that need it and the '
    'newest archived day, which is the day this run just kept')
assert 'JOB_RAW_KEY' in step, 'the rebuild decrypts the archived snapshot with JOB_RAW_KEY, so the step must pass it'

# ---- and it sits where the files are final and the documents have not been written yet ------------------------------
assert at(SNAPSHOT) < start, 'the rebuild needs the raw snapshot this run keeps as a release asset, so it must come first'
assert at(GATE) < start, 'the row-count gate decides whether the day is valid at all, so the rebuild belongs after it'
assert start < at(BEFORE), (
    'the rebuild must run before the daily-data artifact is uploaded, so the copy kept for the poster and for a local '
    'rebuild carries the same tables the documents counted')
assert start < at(COMMIT), 'the rebuilt tables must be in the tree the data commit stages (git add data/history)'
assert start < at(DOCS), (
    'this is the whole point: the documents are built after the rebuild, so the counts they print are the counts the '
    'repository holds when they are committed')

# nothing may write data/history/course/ after the documents are built in the same run
after = TEXT[at(DOCS):]
assert 'rebuild_archive' not in after, 'a later step rebuilds the course tables, so the documents can be stale again'

# ---- the number the guide prints is the file the model loads --------------------------------------------------------
LOAD = (ROOT / 'pipeline' / 'build_load_docs.py').read_text(encoding='utf-8')
assert 'ROWS = RM.table_rows(ROOT)' in LOAD, (
    'the load guide no longer takes its row counts from run_manifest.table_rows, so the count it prints is a second '
    'count of something else and this ordering would not keep it true')

course_day = RM.table_rows(ROOT).get('course_day')
assert course_day is not None, 'run_manifest.table_rows has no count for course_day, so no guide can state one'
with open(ROOT / 'data' / 'history' / 'course_day.csv', newline='', encoding='utf-8') as fh:
    rows = sum(1 for _ in csv.DictReader(fh))
dirs = sum(1 for p in (ROOT / 'data' / 'history' / 'course').iterdir() if p.is_dir())
assert course_day == rows == dirs, (
    f'course_day is {course_day} in the manifest, {rows} rows in data/history/course_day.csv and {dirs} directories '
    'under data/history/course: the day index and the rebuilt days must be the same set, or the count the guide prints '
    'is not the archive a reader will load')

print(f'ok archive before documents: the rebuild runs inside the run before the commit, the artifact and the documents '
      f'({course_day} course days, matching the day index and the rebuilt directories), and the guide\'s counts come from '
      'run_manifest.table_rows over the files the model loads')
