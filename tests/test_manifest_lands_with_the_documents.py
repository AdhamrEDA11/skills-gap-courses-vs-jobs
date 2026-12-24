"""The manifest that lands must describe the day the run shipped, not the day before it.

data/history/run_manifest.json is written twice in a run. The data commit writes it before the documents step, and the
documents step writes it again - after build_page1_numbers has rewritten docs/Page1-Numbers.md, which is where
run_manifest reads its page-1 block from. Only the first version was committed, so the repository held a manifest
carrying the previous day's page-1 figures beside documents carrying this run's, every day. On 22 and 23 December 2026
that was reconciled by hand twice, which is not a pipeline: it is a person noticing.

Two things stop it coming back. The site commit stages the manifest the documents step wrote, on the same gate as
docs/, so the two are one run's numbers. And in a committed tree the manifest's page-1 block and the committed
Page1-Numbers.md never disagree, which is what this reads directly.
"""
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

# The two never disagree in a committed tree. The mapping is run_manifest's own: these keys are read out of that table.
KEYS = {
    'page1_ranked': ('Insight', 'ranked skills'),
    'page1_uncovered': ('Insight', 'ranked skills with no course'),
    'page1_over': ('Higher course representation', 'ranked skills with a bigger share of courses'),
    'page1_unassigned_pct': ('KPI 1.5', 'Unassigned postings'),
    'page1_several': ('Map strip', 'SEVERAL COUNTRIES'),
    'page1_not_placeable': ('Map strip', 'NOT PLACEABLE'),
    'page1_salary': ('Salary coverage', 'postings with annual USD pay'),
}

manifest = json.loads((ROOT / 'data' / 'history' / 'run_manifest.json').read_text(encoding='utf-8'))
rows = RM._page1(ROOT / 'docs' / 'Page1-Numbers.md')


def number(cell):
    return float(re.sub(r'[^0-9.]', '', cell))


for key, where in KEYS.items():
    assert where in rows, f'docs/Page1-Numbers.md has no row {" | ".join(where)}, so {key} cannot be read'
    stated, recorded = number(rows[where]), float(manifest[key])
    assert abs(stated - recorded) < 0.051, (
        f'{key}: the manifest says {recorded:g} and docs/Page1-Numbers.md states {rows[where]!r} - the committed '
        'manifest and the documents beside it are different runs\' numbers')

print(f'ok manifest lands with the documents: the site commit stages it under the documents gate, and the committed '
      f'manifest and Page1-Numbers.md agree on all {len(KEYS)} page-1 figures for {manifest["run_date"]}')
