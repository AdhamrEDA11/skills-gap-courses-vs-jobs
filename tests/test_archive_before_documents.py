"""Everything the model loads must be final before the documents describe it.

The load guide prints one row count per table, and every one of those numbers comes from run_manifest.table_rows, which
counts the file the model loads. For course_day that file is data/history/course_day.csv, written by the archive rebuild.
The rebuild ran as its own workflow, fired by the daily refresh's completion, so it landed minutes after the documents
had been built and committed: on 20 December 2026 run 50590816996 built the guide counting 10 course days at 06:58Z and
the rebuild added the eleventh at 07:02Z. The guide was one behind the repository before anyone read the PDF, and
doc_numbers then failed on a tree where nothing was wrong except the order.

The property, not the step that happens to implement it: some step in the run rebuilds the day's own course tables before
the publish that generates the manifest, before the artifact copy, before the data commit, and before the documents are
built - and nothing rebuilds them after the documents are built.

On 3e41574 this fails: the run has no rebuild step at all, so the tables land after the documents.

Run: python tests/test_archive_before_documents.py
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_manifest as RM  # noqa: E402

TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
BEFORE = 'Keep a second copy of the day\'s data (workflow artifact, 90 days), only after the gate has passed'
COMMIT = "Commit the day's history first, with retries"
DOCS = 'Documents and the model diagram (one build, after the data commit, and it is what ships)'
PUBLISH = 'Publish the aggregate and catalogue exports the public model reads'


def at(name):
    """Where a step starts in the workflow text."""
    i = TEXT.find(f'      - name: {name}')
    assert i >= 0, f'no step named {name!r} in daily.yml'
    return i


def steps():
    return [(m.start(), m.group(1)) for m in re.finditer(r'^      - name: (.+)$', TEXT, re.M)]


# ---- a step in the run rebuilds the day's course tables, from a store it already has ---------------------------------
rebuilds = []
for start, name in steps():
    body = TEXT[start:TEXT.find('\n      - name:', start + 10)]
    if 'rebuild_archive.py' not in body:
        continue
    rebuilds.append((start, name, body))

assert rebuilds, (
    'daily.yml never rebuilds the day\'s course tables inside the run, so the archive rebuild lands after the documents '
    'are built and every document that counts the archive is one behind the repository - the 20 December 2026 guide said '
    '10 course days while the repository held 11')
start, name, body = rebuilds[0]
assert '--from-db' in body or '--missing' in body, f'the rebuild step {name!r} names no day source'

# ---- and it sits where the tree is final and the documents have not been written yet --------------------------------
assert start < at(PUBLISH), (
    'the manifest is generated at the publish step, and it counts every history file it ships, so the rebuild must come '
    'before it: otherwise the manifest counts a course_day row the rebuild has not written yet')
assert start < at(BEFORE), (
    'the rebuild must run before the daily-data artifact is uploaded, so the copy kept for the poster and for a local '
    'rebuild carries the same tables the documents counted')
assert start < at(COMMIT), 'the rebuilt tables must be in the tree the data commit stages (git add data/history)'
assert start < at(DOCS), (
    'this is the whole point: the documents are built after the rebuild, so the counts they print are the counts the '
    'repository holds when they are committed')

after = TEXT[at(DOCS):]
assert 'rebuild_archive' not in after, 'a later step rebuilds the course tables, so the documents can be stale again'

# ---- the number the guide prints is the file the model loads --------------------------------------------------------
LOAD = (ROOT / 'pipeline' / 'docs' / 'build_load_docs.py').read_text(encoding='utf-8')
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

# ---- and the job that pulls a tree carrying them clears its own untracked copies first ------------------------------
POSTER = 'Commit the poster'
start_p = at(POSTER)
end_p = TEXT.find('\n      - name:', start_p + 10)
poster = TEXT[start_p:end_p if end_p > 0 else len(TEXT)]
assert 'git clean -fdq data/history/course' in poster, (
    "the poster job pulls main with the artifact's untracked data/history/course/<day>/ files in its tree, and the run's "
    'data commit now carries them: on 21 December 2026 that refused the checkout five times and the run went red on the '
    'poster after the day had already published')
assert poster.index('git clean -fdq data/history/course') < poster.index('git pull --rebase'), (
    'the clean has to come before the pull it protects')

# the clean must not reach the ignored files: the exports are the day's build output and data/history/course/.work holds
# the rebuild's inputs. A clean without -x skips ignored paths, and data/exports/ is ignored, so both survive it.
clean = [l for l in poster.splitlines() if 'git clean' in l][0]
flags = [t for t in clean.split() if t.startswith('-')][0]
assert 'x' not in flags.lstrip('-'), (
    f'git clean {flags} would delete the ignored files in the tree, data/exports/ among them: the poster needs them')
ignore = Path('.gitignore').read_text()
assert 'data/exports/' in ignore and 'data/history/course/.work/' in ignore, (
    'the exports and the rebuild scratch are only safe from that clean while .gitignore keeps them ignored')
assert poster.index('exports_before=$(find data/exports') < poster.index('git clean -fdq data/history/course') < poster.index('exports_after=$(find data/exports'), (
    'the poster counts the exports on both sides of the clean, so the run log shows whether it reached them instead of '
    'leaving that to the argument that it cannot')

# ---- the poster's clean is exercised, not inferred from its flags --------------------------------------------------
# Main read "33 files before, 33 after" on the exports as "the clean did nothing". It is the guard, not the target: the
# clean is pointed at data/history/course. Both counts are printed now, so the log distinguishes a clean with nothing to
# do from a clean that does nothing, and the command itself is exercised here on a real repository.
assert 'data/history/course: $course_before files before the clean, $course_after after' in poster, (
    'the poster step does not print what its own clean target held, so a no-op and a no-target read the same in the log')


def test_the_clean_removes_untracked_course_files_and_leaves_the_exports_alone():
    import subprocess, tempfile
    d = Path(tempfile.mkdtemp())

    def run(*a):
        return subprocess.run(['git', *a], cwd=d, capture_output=True, text=True)

    run('init', '-q'); run('config', 'user.email', 't@t'); run('config', 'user.name', 't')
    (d / '.gitignore').write_text('data/exports/\n')
    (d / 'data/history/course/2026-12-23').mkdir(parents=True)
    (d / 'data/exports').mkdir(parents=True)
    (d / 'data/history/course/2026-12-23/kept.csv').write_text('a\n1\n')
    run('add', '-A'); run('commit', '-qm', 'base')
    (d / 'data/history/course/2026-12-23/untracked.csv').write_text('a\n2\n')
    (d / 'data/exports/x.csv').write_text('a\n3\n')
    r = run('clean', '-fdq', 'data/history/course')
    assert r.returncode == 0, r.stderr
    assert not (d / 'data/history/course/2026-12-23/untracked.csv').exists(), 'the clean left the untracked file'
    assert (d / 'data/history/course/2026-12-23/kept.csv').exists(), 'the clean removed a committed file'
    assert (d / 'data/exports/x.csv').exists(), 'the clean reached the ignored exports'


test_the_clean_removes_untracked_course_files_and_leaves_the_exports_alone()

print(f'ok archive before documents: {name!r} rebuilds the day before the publish, the artifact, the commit and the '
      f'documents ({course_day} course days, matching the day index and the rebuilt directories), and the guide\'s counts '
      'come from run_manifest.table_rows over the files the model loads')
