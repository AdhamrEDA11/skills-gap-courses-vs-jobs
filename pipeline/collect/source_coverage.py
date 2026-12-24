import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""What each board says it has, and how much of it this run read: data/history/source_coverage.csv.

On 12 December 2026 the headline fell 992 postings and the Muse desk put two thirds of the fall on himalayas. That board
is read at a fixed depth: 60 pages of its unfiltered feed and 55 role-family queries at 6 pages each, 390 requests and
7,800 records, the same numbers on 10, 11 and 12 December, while the board's own API reported totalCount 122,682 in the
same response the collector already parses. The run recorded the source as ok, the site counted it into "postings the
employer still lists", and nothing anywhere said that 6.4% of a board had been read.

This file is that record, one row per source per run:

  coverage = 'full'     the collector read the board to its end: every page it asked for came back, and the last one
                        was empty, so what we hold is what the board lists
             'sampled'  the collector read a fixed depth of a larger board, and the board states a bigger total: what we
                        hold is a window, and reported_total says how much bigger the board is
             'partial'  the board or a rate limit stopped the pull before its end: the rows are real and the sample is
                        short through no fault of the depth we chose
             'unknown'  the board states no total and the pull did not page to an end: nobody can say what share this is

`share` is records_read / reported_total where a total is stated. A source with no total and a completed pull is 'full'
with an empty share, not 'unknown': the end of the board is itself the evidence.

  python pipeline/collect/source_coverage.py                 print the coverage of the latest run
  python pipeline/collect/source_coverage.py --check         exit 1 when a run since 2026-12-12 has no coverage row
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'data' / 'history' / 'source_coverage.csv'
COLS = ['run_date', 'source', 'reported_total', 'records_read', 'coverage', 'share', 'note']
FIRST = '2026-12-12'
# A row written after the run, from what can still be sourced, carries this prefix in its note. It is visible to the
# documents and the site, which say they are reconstructed, and invisible to the check that guards the fault: a
# reconstruction must never satisfy a test whose job is to catch a run that recorded no coverage at all.
RECONSTRUCTED = 'reconstructed:'      # the first run that records coverage: earlier runs were not asked for it and are not backfilled


def classify(records_read, reported_total=None, reached_end=False):
    """(coverage, share) for one source in one run, from what we read and what the board says it has."""
    if reached_end:
        return 'full', ''
    if reported_total and reported_total > records_read:
        return 'sampled', round(records_read / reported_total, 4)
    if reported_total:
        return 'full', 1.0
    return 'unknown', ''


def combine_himalayas(coverage_rows):
    """Match the daily log's Himalayas source while retaining the two collector logs separately.

    Search totals describe individual queries. Only the unfiltered feed gives the board-wide total.
    Records read are raw responses, including overlap between searches and the feed, as in run_daily.csv.
    """
    out = []
    parts = {}
    for row in coverage_rows:
        if row['source'] in ('himalayas_feed', 'himalayas_queries'):
            parts.setdefault(row['run_date'], {})[row['source']] = row
        else:
            out.append(row)
    for day, pulls in parts.items():
        feed = pulls.get('himalayas_feed', {})
        total = feed.get('reported_total') or None
        read = sum(r['records_read'] for r in pulls.values())
        coverage, share = classify(read, total) if total and read < total else ('unknown', '')
        # Search and feed can overlap, so reaching the reported total by addition cannot prove a full pull.
        note = '; '.join(f"{key}: {row['note']}" for key, row in pulls.items())
        out.append(dict(run_date=day, source='himalayas', reported_total=total, records_read=read,
                        coverage=coverage, share=share, note=note))
    return out


def recorded(path=FILE):
    """The rows the runs themselves wrote, with any reconstructed afterwards left out."""
    return [r for r in rows(path) if not (r.get('note') or '').startswith(RECONSTRUCTED)]


def reconstructed(path=FILE):
    """The rows written after the run, which the documents must label as such."""
    return [r for r in rows(path) if (r.get('note') or '').startswith(RECONSTRUCTED)]


def rows(path=FILE):
    path = Path(path)
    if not path.exists():
        return []
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def append(new_rows, path=FILE):
    """Add this run's rows, replacing any block already written for the same run date, the way every history file does."""
    path = Path(path)
    keep = [r for r in rows(path) if r['run_date'] not in {n['run_date'] for n in new_rows}]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in keep + sorted(new_rows, key=lambda x: (x['run_date'], x['source'])):
            w.writerow({c: r.get(c, '') for c in COLS})


def problems(run_rows, coverage_rows, since=FIRST):
    """What is wrong with a run's coverage record, from run_daily rows and coverage rows. Pure, so it can be tested."""
    out = []
    have = {(r['run_date'], r['source']): r for r in coverage_rows}
    for r in run_rows:
        if r['run_date'] < since:
            continue
        c = have.get((r['run_date'], r['source']))
        if c is None:
            out.append(f"{r['source']} on {r['run_date']} has no coverage row, so nobody can say whether that pull was "
                       'the whole board or a window on it')
        elif c['coverage'] not in ('full', 'sampled', 'partial', 'unknown'):
            out.append(f"{r['source']} on {r['run_date']} has coverage {c['coverage']!r}, which is not one of the four")
    # the invariant: a pull that makes the same number of requests and reads the same number of records on two days
    # running is bounded by its own page limits, not by the board, and a bounded pull may not be recorded as full
    by_source = {}
    for r in run_rows:               # every day, not just the recorded ones: a streak has to be seen from its first day
        by_source.setdefault(r['source'], []).append(r)
    for source, rs in by_source.items():
        rs.sort(key=lambda x: x['run_date'])
        for a, b in zip(rs, rs[1:]):
            if a['requests'] == b['requests'] and a['records_raw'] == b['records_raw'] and int(a['requests'] or 0) > 0:
                for day in (a['run_date'], b['run_date']):
                    c = have.get((day, source))
                    if c is not None and c['coverage'] == 'full':
                        out.append(f'{source} made {a["requests"]} requests and read {a["records_raw"]} records on both '
                                   f'{a["run_date"]} and {b["run_date"]}, which is a page limit, not a board that held '
                                   'still, and it is recorded as full')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    cov = rows()
    if not cov:
        print(f'{FILE.name} does not exist yet: no run has recorded what its sources report')
        return 1 if a.check else 0
    last = max(r['run_date'] for r in cov)
    for r in cov:
        if r['run_date'] == last:
            share = f" ({float(r['share']):.1%} of it)" if r['share'] else ''
            print(f"{r['run_date']} {r['source']:22} {r['coverage']:8} read {int(r['records_read']):,} of "
                  f"{int(r['reported_total']):,}{share}" if r['reported_total']
                  else f"{r['run_date']} {r['source']:22} {r['coverage']:8} read {int(r['records_read']):,}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
