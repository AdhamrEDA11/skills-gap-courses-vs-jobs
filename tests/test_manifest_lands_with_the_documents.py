"""The manifest that lands must describe the day the run shipped, not the day before it.

data/history/run_manifest.json is written twice in a run. The data commit writes it before the documents step, and the
documents step writes it again. Only the first version was committed, so the repository held a manifest carrying the
previous day's page-1 figures beside documents carrying this run's, every day. On 22 and 23 December 2026 that was
reconciled by hand twice, which is not a pipeline: it is a person noticing.

Two things stop it coming back. The site commit stages the manifest the documents step wrote, on the same gate as
docs/. The published day must match the job run and the skill snapshot. A separate workflow can rebuild
a course archive even when that day's refresh fails. Check its day index against the source folders independently.

The page-one half of the second check follows the page-one document. docs/Page1-Numbers.md was retired on 24 December
2026 (6058b86..14ac09f) and run_manifest stopped reading it, and stopped carrying page1_* at all when it is not there
(f6bd6fc). While the document is in the tree the manifest's page-1 block is compared with it row by row; with no
document there is no table to compare, and the day check below is what still holds the manifest to the run it describes.
"""
import csv
from datetime import date
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_manifest as RM

TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')


def step_body(name):
    at = TEXT.find(name)
    assert at > 0, f'{name} is not in daily.yml'
    start = TEXT.rfind('\n      - name:', 0, at)
    nxt = TEXT.find('\n      - name:', at + 10)
    return TEXT[start:nxt if nxt > 0 else len(TEXT)]


site = step_body('Commit the site and notebooks every day')
gate = ('if [ "${{ steps.docs.outcome }}" = "success" ] && [ "${{ steps.docs_tests.outcome }}" = "success" ]; then')
assert gate in site, 'the site commit no longer has the branch that stages the documents'
start = site.index(gate)
branch = site[start:site.index('\n          else', start)]
assert 'git add data/history/run_manifest.json' in branch, (
    'the site commit does not stage the manifest the documents step wrote, so the committed manifest keeps the '
    "previous day's page-1 block beside this run's documents")
# and it must not be staged outside that gate: a manifest whose documents did not pass describes a set that did not land
outside = site[:start] + site[site.index('\n          else', start):]
assert 'git add data/history/run_manifest.json' not in outside, (
    'the manifest is staged whether or not the documents passed, so a failed documents step still moves it')

manifest = json.loads((ROOT / 'data' / 'history' / 'run_manifest.json').read_text(encoding='utf-8'))

history = ROOT / 'data' / 'history'
published = json.loads((ROOT / 'data/published/manifest.json').read_text(encoding='utf-8'))


def verify_dates(release, public_day, latest, index, archived):
    # The two manifests, the job log and the dated skill facts must name the same run.
    assert release == public_day == latest['pipeline_run.csv'] == latest['skill_daily.csv'], (
        release, public_day, latest['pipeline_run.csv'], latest['skill_daily.csv'])
    ahead = {name: day for name, day in latest.items() if day > release}
    assert not ahead, f'non-archive history beyond the published run: {ahead}'
    # Ordered pairs also reject duplicate rows, missing days and incorrect totals.
    assert index == sorted(archived.items()), 'course_day.csv disagrees with the rebuilt course folders'
    assert release in archived, f'no course archive for the published day {release}'


# Read every dated source. Only the independently rebuilt index has its own clock.
latest = {}
for path in sorted(history.rglob('*.csv')):
    if path == history / 'course_day.csv':
        continue
    with path.open(newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        if 'run_date' in (reader.fieldnames or ()):
            latest[path.relative_to(history).as_posix()] = max(
                (r['run_date'].strip() for r in reader if r['run_date'].strip()), default='')

with (history / 'course_day.csv').open(newline='', encoding='utf-8') as fh:
    index = [(r['run_date'], int(r['courses'])) for r in csv.DictReader(fh)]
archived = {}
for folder in sorted((history / 'course').iterdir()):
    if not folder.is_dir():
        continue
    if folder.name.startswith('.'):
        # data/history/course/.work/ is the rebuild's own scratch space: it holds the full stg_course that Microsoft
        # Learn's terms keep out of the repository, it is gitignored, and it is not a day. Reading it as one made this
        # guard raise "Invalid isoformat string: '.work'" inside the daily run on 26 and 27 December 2026, so the
        # documents step never landed and the run stayed red for four runs while every local run passed.
        continue
    assert date.fromisoformat(folder.name).isoformat() == folder.name, folder
    assert (folder / 'stg_course_published.csv').is_file(), folder
    with (folder / 'mart_course_provider.csv').open(newline='', encoding='utf-8') as fh:
        archived[folder.name] = sum(int(r['courses']) for r in csv.DictReader(fh))
    assert archived[folder.name] > 0, folder
verify_dates(manifest['run_date'], published['run_date'], latest, index, archived)


# A newer archive alone is valid. The same date in a job file, a stale manifest,
# a missing archive row or a wrong catalogue size must still fail the check.
def exercise_dates():
    day, tomorrow = '2026-01-01', '2026-01-02'
    runs = {'pipeline_run.csv': day, 'skill_daily.csv': day}
    counts = {day: 7, tomorrow: 8}
    rows = sorted(counts.items())
    verify_dates(day, day, runs, rows, counts)
    for release, facts, bad_index in (
        (tomorrow, runs, rows),
        (day, {**runs, 'mart_skill_gap.csv': tomorrow}, rows),
        (day, runs, rows[:-1]),
        (day, runs, [(day, 7), (tomorrow, 9)]),
        (day, runs, rows + rows[-1:]),
    ):
        try:
            verify_dates(release, day, facts, bad_index, counts)
        except AssertionError:
            continue
        raise AssertionError((release, facts, bad_index))


exercise_dates()

# The mapping is run_manifest's own: these keys are read out of that table.
KEYS = {
    'page1_ranked': ('Insight', 'ranked skills'),
    'page1_uncovered': ('Insight', 'ranked skills with no course'),
    'page1_over': ('Higher course representation', 'ranked skills with a bigger share of courses'),
    'page1_unassigned_pct': ('KPI 1.5', 'Unassigned postings'),
    'page1_several': ('Map strip', 'SEVERAL COUNTRIES'),
    'page1_not_placeable': ('Map strip', 'NOT PLACEABLE'),
    'page1_salary': ('Salary coverage', 'postings with annual USD pay'),
}

DOC = ROOT / 'docs' / 'Page1-Numbers.md'


def number(cell):
    return float(re.sub(r'[^0-9.]', '', cell))


compared = 0
if DOC.exists():
    rows = RM._page1(DOC)
    for key, where in KEYS.items():
        assert where in rows, f'docs/Page1-Numbers.md has no row {" | ".join(where)}, so {key} cannot be read'
        stated, recorded = number(rows[where]), float(manifest[key])
        assert abs(stated - recorded) < 0.051, (
            f'{key}: the manifest says {recorded:g} and docs/Page1-Numbers.md states {rows[where]!r} - the committed '
            'manifest and the documents beside it are different runs\' numbers')
        compared += 1

print(f'ok manifest lands with the documents: the site commit stages it under the documents gate, and the committed '
      f'manifest describes {manifest["run_date"]}, the latest full release, with course archives through {max(archived)}'
      + (f', with all {compared} page-1 figures matching docs/Page1-Numbers.md' if compared else
         '; the page-one document is retired, so there is no page-1 table to compare with it'))
