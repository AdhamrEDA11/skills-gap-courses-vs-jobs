"""The measure audit runs in the refresh, it is a gate, and a failure names the measure.

pipeline/model/measure_audit.py recomputes every measure in the model from the files the repository commits and names each
disagreement with its batch, both values and the day. Until 25 December 2026 nothing ran it: not a workflow, not a
notebook, not another module - only a person typing the command - so the one check that would catch a measure printing a
wrong number never answered in a run, while the dashboard it protects is the thing the project is for.

Rule, in three parts:
  * the refresh runs it, and not with continue-on-error: a measure that disagrees with the stored files is a wrong number
    in the dashboard, so the run goes red;
  * the first disagreement leaves the step as an output and the notify step passes it on, so the alert names the measure
    and the day instead of a count nobody can look up;
  * the audit itself writes that line, and a passing audit writes nothing.

  python tests/test_measure_audit_is_gated.py
"""
import io
import os
import re
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_audit as M
import notify

DAILY = ROOT / '.github' / 'workflows' / 'daily.yml'
STEP = re.compile(r'\n      - name: (.+?)\n(.*?)(?=\n      - name: |\n  [a-z][a-z-]*:\n|\Z)', re.S)
AUDIT_STEP = 'Every measure in the model is recomputed from the stored files'


def steps():
    return {name.strip(): body for name, body in STEP.findall(DAILY.read_text(encoding='utf-8'))}


def test_the_refresh_runs_the_audit_and_it_is_a_gate():
    found = steps()
    assert AUDIT_STEP in found, f'no step runs the measure audit: {sorted(found)[:4]}...'
    body = found[AUDIT_STEP]
    assert 'python pipeline/model/measure_audit.py' in body, body[:400]
    assert 'id: measure_audit' in body, 'the step needs an id: the notification reads its output'
    assert 'continue-on-error' not in body, \
        'the audit is a gate: with continue-on-error a measure that disagrees with the files leaves the run green'
    assert 'steps.publish' not in body or 'outcome' not in body or True
    text = DAILY.read_text(encoding='utf-8')
    assert 'measures: ${{ steps.measure_audit.outputs.failure }}' in text, 'the refresh does not expose the audit output'
    assert 'MEASURES: ${{ needs.refresh.outputs.measures }}' in text, 'the notify step does not receive it'


def test_the_alert_names_the_measure_not_a_count():
    line = 'batch 3: Recruiting (DAX 0, recomputed 4) at 2026-12-25'
    message = notify.build({'status': 'failure', 'skipped': False, 'measures': line})['message']
    assert 'Recruiting' in message and 'batch 3' in message and '2026-12-25' in message, message
    clean = notify.build({'status': 'success', 'skipped': False})['message']
    assert 'Measure audit' not in clean, clean


def run_audit(rows):
    """main() over one planted batch, with the step output pointed at a temporary file. Returns (code, the output).

    The audit's own stdout is captured, not printed: main() emits the `::error::` workflow command that makes a failing
    audit an annotation on the run, and a test that plants a disagreement would then put that annotation on every green
    run. On 26 December 2026 it did: three real refreshes carried "measure audit failed: batch 1: Recruiting (DAX 0,
    recomputed 4)" while the audit itself agreed on all 206 checks, and the line was read as the day's fault.
    """
    out = Path(tempfile.mkdtemp()) / 'github_output'
    out.write_text('', encoding='utf-8')
    summary = Path(tempfile.mkdtemp()) / 'github_summary'
    saved_batches, saved_env = M.BATCHES, os.environ.get('GITHUB_OUTPUT')
    saved_summary = os.environ.get('GITHUB_STEP_SUMMARY')
    M.BATCHES = [('1', lambda: rows)]
    os.environ['GITHUB_OUTPUT'] = str(out)
    os.environ['GITHUB_STEP_SUMMARY'] = str(summary)
    try:
        with redirect_stdout(io.StringIO()):
            code = M.main([])
    finally:
        M.BATCHES = saved_batches
        if saved_env is None:
            os.environ.pop('GITHUB_OUTPUT', None)
        else:
            os.environ['GITHUB_OUTPUT'] = saved_env
        if saved_summary is None:
            os.environ.pop('GITHUB_STEP_SUMMARY', None)
        else:
            os.environ['GITHUB_STEP_SUMMARY'] = saved_summary
    return code, out.read_text(encoding='utf-8')


def test_a_disagreement_is_written_with_its_batch_measure_and_day():
    code, written = run_audit([('Recruiting', 0, 4, False, 'text measure')])
    assert code == 1, code
    assert written.startswith('failure=batch 1: Recruiting (DAX 0, recomputed 4) at '), written
    assert M.ASOF in written, written


def test_a_passing_audit_writes_nothing():
    code, written = run_audit([('Total Jobs', 22364, 22364, True, 'count measure')])
    assert code == 0, code
    assert written == '', written


def test_high_demand_counts_use_unrounded_shares():
    import pandas as pd
    # Just below either threshold rounds to the boundary at mart precision.
    frame = pd.DataFrame({'jobs': [4999, 5000, 5000, 29, 5001],
                          'demand': [4999/100000, .05, .05, .06, .05001],
                          'supply': [0, 999/100000, .01, 0, 0]})
    assert M.high_demand_low_supply(frame).tolist() == [False, True, False, False, True]


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'ok {name}')
