"""Record the job store's state for a run that could not check it.

The job store (Neon) is the change-history copy of the day's postings: job_change and job_current, the tables the churn
and as-of measures read. It is not what the site publishes from. The day's postings land in data/history and the marts in
the same run, and those are what the site and the model read.

So a store that cannot be reached is NOT CHECKED, not a failed day. Until 11 December 2026 the workflow exited 1 when
NEON_DATABASE_URL was empty, which killed the run before it published anything: the site kept serving an older day and
said nothing about the store at all. The honest record is a gate row that says it was not checked and why, which the site
prints as not checked and which no tally can count as a pass.

  python pipeline/collect/job_store_state.py --reason "NEON_DATABASE_URL is not set"
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import argparse
import csv
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATES = ROOT / 'data' / 'history' / 'gate_results.csv'
COLUMNS = ('run_date', 'gate', 'scope', 'passed', 'detail', 'source', 'severity')
GATE = "G20 the day's postings reach the job store"


def record(reason, run=None, path=GATES):
    run = run or os.environ.get('RUN_DATE', '').strip() or date.today().isoformat()
    detail = (f'NOT CHECKED: {reason}, so the change history this run is not in the store. The day\'s postings are in '
              'data/history and the marts, which is what the site and the model read')
    row = dict(run_date=run, gate=GATE, scope='all', passed=0, detail=detail, source='', severity='advisory')
    with open(path, newline='', encoding='utf-8') as fh:
        head = next(csv.reader(fh))
    if tuple(head) != COLUMNS:
        raise SystemExit(f'job_store_state: {path} has columns {head}, not {COLUMNS}')
    with open(path, 'a', newline='', encoding='utf-8') as fh:
        csv.DictWriter(fh, fieldnames=COLUMNS).writerow(row)
    print(f'{run}: {GATE} NOT CHECKED ({reason}); recorded as passed=0 so no tally can count it as a pass')
    return row


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--reason', required=True)
    a.add_argument('--run', default=None)
    o = a.parse_args(argv)
    record(o.reason, o.run)
    return 0


if __name__ == '__main__':
    sys.exit(main())
