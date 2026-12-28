"""A run must finalise its own day before it counts the tree, or the manifest describes a tree still being written.

On 20 December 2026 the manifest generated at 06:56:28Z recorded history/course_day at 10 rows. The archive rebuild that
fires when the run completes added the day's own row at 07:02:37Z, so the manifest's Published Rows read 366,921 against
366,922 in the files it describes. Nothing was wrong with the day; the count of the day was taken before the tree stopped
moving, and the same ordering is what left the documents describing a set that was not the one beside them.

Two things are checked, and both fail on the commit before this one:

  * daily.yml rebuilds the run's own course tables from the raw landing store it already collected, before the step that
    generates the manifest, so the day index is final when it is counted;
  * that path is usable inside the run: it reads a local store with no token and no key, and it refuses a store that
    cannot answer for the day instead of writing an empty day.

The manifest's counts against the files are checked separately, by tests/test_the_manifest_counts_the_tree_it_ships.py,
in a step after the publish: this file is about the order, that one is about the arithmetic.

Run: python tests/test_the_run_finalises_the_tree_before_it_counts_it.py
"""
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'daily.yml'

fails = []

# 1. The order in the workflow.
text = WORKFLOW.read_text(encoding='utf-8')
sys.path.insert(0, str(ROOT / 'pipeline' / 'ops'))
import workflow_steps as WF  # noqa: E402
STEPS = WF.load('daily.yml')
# Found by id: the rebuild step's sentence is prose a reader may rewrite, and this test only needs the step itself.
steps = [(s['start'], s['id']) for s in STEPS]
rebuild = [i for i, (_, sid) in enumerate(steps) if sid == 'course_day']
publish = [i for i, (_, sid) in enumerate(steps) if sid == 'publish']
if not publish:
    fails.append('daily.yml has no publish step, so this test is reading the wrong file')
elif not rebuild:
    fails.append('daily.yml never rebuilds the run\'s own course tables before it publishes, so the manifest can count '
                 'a course_day the archive rebuild has not written yet')
elif rebuild[0] > publish[0]:
    fails.append(f'the course rebuild is step {rebuild[0] + 1} and the publish is step {publish[0] + 1}: the manifest is '
                 'generated before the tree stops moving')
else:
    end = steps[rebuild[0] + 1][0] if rebuild[0] + 1 < len(steps) else len(text)
    block = text[steps[rebuild[0]][0]:end]
    if 'rebuild_archive.py --from-db' not in block:
        fails.append('the rebuild step does not call rebuild_archive.py --from-db, so it is not the run\'s own store')
    if re.search(r'^\s+if: always\(\)', block, re.M):
        fails.append('the rebuild step runs even when the pipeline did not, so it would rebuild a day that does not exist')
    print(f'the run rebuilds its day at step {rebuild[0] + 1} and publishes at step {publish[0] + 1}')

# 2. That path works inside the run: a local store, no token, no key.
with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / 'raw.db'
    sqlite3.connect(db).close()
    env = {k: v for k, v in os.environ.items() if k not in ('GH_TOKEN', 'GITHUB_TOKEN', 'JOB_RAW_KEY')}
    out = subprocess.run([sys.executable, str(ROOT / 'pipeline' / 'warehouse/rebuild_archive.py'), '--from-db', str(db),
                          '--days', '2099-01-01', '--out', tmp], capture_output=True, text=True, env=env)
    said = (out.stdout + out.stderr).strip()
    if 'gh release' in said or 'JOB_RAW_KEY' in said:
        fails.append(f'--from-db went to the archive instead of the local store: {said[:200]}')
    elif out.returncode == 0:
        fails.append('--from-db accepted a store with no course page and wrote nothing, which would read as a day with '
                     'no catalogue')
    elif '2099-01-01' not in said:
        fails.append(f'--from-db failed without naming the day: {said[:200]}')
    else:
        print('--from-db reads the local store and refuses a day it cannot answer for, with no token and no key')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('the run finalises its own day before anything counts the tree')
