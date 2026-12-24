import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Put the 12 December 2026 coverage record back together from what that run left, and mark it reconstructed.

The collector that writes data/history/source_coverage.csv landed at 14:15 that afternoon (commit eff8d5e), after the
run that published the day's data had finished. So the day the site serves has no coverage row of its own, and every
page that discloses the sampling limit has to choose between saying nothing and stating the depth from evidence. This
writes the rows from evidence and marks each one reconstructed, so nothing downstream can mistake them for a record a
run took: pipeline/collect/source_coverage.py's recorded() leaves them out, tests/test_source_coverage.py stays red until a run
records its own, and both the site and the documents label the section as reconstructed.

  records read          the run's own log, data/history/run_daily.csv (records_raw): what the collector pulled
  himalayas' total      what the board's own API answered on 12 December 2026, 122,682 postings, from the totalCount the
                        collector already parsed and dropped. The same API reported 123,057 at 14:36 that day, which is
                        the whole reason the record exists: the total is a moment, so only the run can hold it
  every other total     unknown. The run did not record it and no later read recovers that day's answer

Nothing else is filled in, and no other day is written: the first run after this one records its own rows, and append()
replaces a run's block rather than adding a second one.

  python pipeline/collect/coverage_reconstruct.py --write
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import source_coverage as SC

RUN = '2026-12-12'
BOARD_TOTAL = {RUN: {'himalayas': 122682}}      # what the board's own API reported that day, per source


def rows(run=RUN, root=ROOT):
    """This run's coverage rows, built from its run log and the totals the board itself reported that day."""
    log = Path(root) / 'data' / 'history' / 'run_daily.csv'
    with open(log, newline='', encoding='utf-8') as f:
        pulls = [r for r in csv.DictReader(f) if r.get('run_date') == run]
    out = []
    for pull in sorted(pulls, key=lambda r: r['source']):
        read = int(pull['records_raw'] or 0)
        total = BOARD_TOTAL.get(run, {}).get(pull['source'])
        coverage, share = SC.classify(read, total, reached_end=False)
        note = (f"{SC.RECONSTRUCTED} the {run} run wrote no coverage row: {read:,} records read from its own log "
                f"(data/history/run_daily.csv, {pull['requests']} "
                f"{'request' if str(pull['requests']) == '1' else 'requests'})")
        note += (f", and {total:,} from the board's own API answer on the day; the board reported a different total "
                 'hours later, which is why only a run can hold it' if total else
                 ', and no total for this board: the run did not record one and no later read recovers that day\'s answer')
        out.append({'run_date': run, 'source': pull['source'], 'reported_total': total or '',
                    'records_read': read, 'coverage': coverage,
                    'share': share if share != '' else '', 'note': note})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args(argv)
    new = rows()
    if not new:
        print(f'run_daily.csv holds no rows for {RUN}: nothing to reconstruct')
        return 1
    for r in new:
        print(f"{r['source']:16} {r['coverage']:8} read {r['records_read']:>6,}"
              + (f" of {int(r['reported_total']):,}" if r['reported_total'] else ''))
    if a.write:
        SC.append(new)
        print(f'wrote {len(new)} reconstructed row(s) for {RUN} to {SC.FILE.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
