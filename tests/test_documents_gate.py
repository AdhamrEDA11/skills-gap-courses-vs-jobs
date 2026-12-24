"""The documents job must run only for a run that reached the documents step, and the skip must be said out loud.

On 19 December 2026 four runs died before their documents existed (step 9 twice, step 13 twice) and the documents job
started anyway, on always() alone, so it read the previous run's stamp and went red: "the documents are not this run's",
which was true and beside the point. The fault was the data, which the run already reported, and a red documents job
beside it says the documents are broken.

The gate is the refresh's own output, set by a step whose condition is the build step's condition, so it is true exactly
when the documents were going to be built. A build that fails still runs the job, because then the documents are the
fault. And a skipped job is named in the run's notification, so nothing here goes quiet: a check nobody ran must not read
as one that passed.

On the commit before this one, the first three assertions fail: the documents job's condition is always() with no
documents_reached, the refresh publishes no such output, and there is no step to set it.

Run: python tests/test_documents_gate.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import notify  # noqa: E402

TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
BUILD = 'Documents and the model diagram (one build, after the data commit, and it is what ships)'


def job(name):
    """One job of the workflow, from `  <name>:` to the next key at that indentation."""
    m = re.search(rf'^  {name}:\n(.*?)(?=^  [A-Za-z][A-Za-z0-9_-]*:\n)', TEXT, re.S | re.M)
    assert m, f'no job named {name} in daily.yml'
    return m.group(0)


def step(text, name):
    """One step, from its `- name:` to the next step at the same indentation."""
    start = text.index(f'      - name: {name}')
    nxt = re.search(r'\n      - (name|uses):', text[start + 10:])
    return text[start:start + 10 + (nxt.start() if nxt else len(text))]


def condition(block):
    m = re.search(r'^        if: (.+)$', block, re.M)
    assert m, f'no if: in this block:\n{block[:200]}'
    return ' '.join(m.group(1).split())


documents = job('documents')
refresh = job('refresh')
build = step(refresh, BUILD)

# ---- the gate itself ---------------------------------------------------------------------------------------------
assert "needs.refresh.outputs.documents_reached == 'true'" in documents, (
    'the documents job still runs on always() alone, so a run that died before its documents existed starts a job that '
    'can only read the previous run\'s stamp and go red for a fault that is the data\'s')
assert 'always()' in documents, 'the gate is an addition to always(), not a replacement: a failed refresh still decides'

# ---- and the output it reads is set by the step that decides the build -------------------------------------------
assert 'documents_reached: ${{ steps.docs_reached.outputs.reached }}' in refresh, (
    'the refresh job publishes no documents_reached output, so the gate above could never be true')
assert refresh.index('id: docs_reached') < refresh.index(BUILD), 'the mark must be set before the build it describes'
mark = step(refresh, 'Mark that this run reached the documents step')
assert condition(mark) == condition(build), (
    'the mark and the build must carry the same condition, or the output is true for a run that builds nothing (or '
    f'false for one that does): mark {condition(mark)!r} against build {condition(build)!r}')
assert 'reached=true' in mark, 'the mark does not write the output the gate reads'

# the build is still allowed to fail without costing the day: the gate is about whether it ran, not whether it passed
assert 'continue-on-error: true' in build, (
    'the documents build must stay continue-on-error: a documents fault must not stop the data commit, and the documents '
    'job is what reports it')

# ---- the skip is named in the run's notification ----------------------------------------------------------------
notify_job = job('notify')
assert 'DOCS_REACHED: ${{ needs.refresh.outputs.documents_reached }}' in notify_job, (
    'the notification is not given the refresh\'s documents_reached, so it cannot tell a documents failure from a run '
    'that never reached the documents')

base = {'status': 'failure', 'skipped': False, 'run_id': '1'}
never = notify.build(dict(base, documents='skipped', docs_reached=''))
assert 'DOCUMENTS NOT CHECKED' in never['message'], never['message']
assert 'DOCUMENTS JOB FAILED' not in never['message'], 'a job that never ran is not a job that failed'
assert 'DOCUMENTS NOT CHECKED' not in never['title'], 'the run already failed: the title stays the failure'

green = {'status': 'success', 'skipped': False, 'run_id': '1', 'postings': 1, 'courses': 2,
         'checks_passed': 1, 'checks_total': 1}
# a green day whose documents job ran and failed: the existing line, unchanged
failed = notify.build(dict(green, documents='failure', docs_reached='true'))
assert 'DOCUMENTS JOB FAILED' in failed['message'], failed['message']
# the same answer skipped by the gate is the other case, and must not borrow that line
skipped = notify.build(dict(green, documents='skipped', docs_reached=''))
assert 'DOCUMENTS NOT CHECKED' in skipped['message'], skipped['message']
assert 'DOCUMENTS JOB FAILED' not in skipped['message'], 'a gated skip must not read as a documents failure'
# and a day whose documents job passed says nothing about them
ok = notify.build(dict(green, documents='success', docs_reached='true'))
assert 'DOCUMENTS' not in ok['message'], ok['message']

print('ok documents gate: the job runs only for a run that reached the documents step, the mark carries the build\'s own '
      'condition, the build stays continue-on-error, and a skip is named in the notification instead of reading as a '
      'pass or a documents failure')
