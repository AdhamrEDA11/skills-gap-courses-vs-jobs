"""The manifest that lands must describe the day the run shipped, not the day before it.

data/history/run_manifest.json is written twice in a run. The data commit writes it before the documents step, and the
documents step writes it again. Only the first version was committed, so the repository held a manifest carrying the
previous day's page-1 figures beside documents carrying this run's, every day. On 22 and 23 December 2026 that was
reconciled by hand twice, which is not a pipeline: it is a person noticing.

Two things stop it coming back. The site commit stages the manifest the documents step wrote, on the same gate as
docs/, so the two are one run's numbers. And in a committed tree the manifest never describes an older day than the data
beside it, which this reads directly.

The page-one half of the second check follows the page-one document. docs/Page1-Numbers.md was retired on 24 December
2026 (6058b86..14ac09f) and run_manifest stopped reading it, and stopped carrying page1_* at all when it is not there
(f6bd6fc). While the document is in the tree the manifest's page-1 block is compared with it row by row; with no
document there is no table to compare, and the day check below is what still holds the manifest to the run it describes.
"""
import csv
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

# The day the manifest describes is not older than the data beside it. This is the committed form of the bug this test
# was written for: a manifest that landed before the day it describes, next to documents from the run that moved on.
# Only files that carry a run_date column answer; the per-day course folders are filed by date, not stamped with one.
newest = None
for path in sorted((ROOT / 'data' / 'history').rglob('*.csv')):
    with path.open(newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        if 'run_date' not in (reader.fieldnames or []):
            continue
        for row in reader:
            day = (row.get('run_date') or '').strip()
            if day and (newest is None or day > newest):
                newest = day
assert newest, 'no committed history file carries a run_date, so the manifest cannot be compared with the data'
assert str(manifest['run_date']) >= newest, (
    f"the manifest describes {manifest['run_date']} while data/history carries a file for {newest}: the manifest landed "
    'before the day it describes, so it and the documents beside it are different runs')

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
      f'manifest describes {manifest["run_date"]}, the newest day data/history carries ({newest})'
      + (f', with all {compared} page-1 figures matching docs/Page1-Numbers.md' if compared else
         '; the page-one document is retired, so there is no page-1 table to compare with it'))
