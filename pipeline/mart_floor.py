#!/usr/bin/env python3
"""A table that publishes a fraction of its usual rows must stop the run, not pass every check.

Why. On 10 December 2026 fact_family_path.csv held 19 rows for the day against 40, 41 and 42 on the three days before
it, and fact_family_path is what page 6 is drawn from. Every gate passed: nothing compared a table's size with its own
recent size, so a mart that quietly lost two thirds of its rows looked exactly like a good day. The same shape of fault
is what put 9 rows in the 9 December export while the collector's own log recorded the sources as clean.

The floor is the one the source collectors already use (`history.floor_flags`): a table is below its floor when today's
rows are under `ratio` of the median of its own last `days` days that had rows, judged only once `min_days` such days
exist. One definition of a floor, not two.

  python pipeline/mart_floor.py            check; exit 1 when a table is under its blocking floor
  python pipeline/mart_floor.py --show     print every table's rows, median and share

Tables are the committed history files that carry a run_date column. A table whose history is shorter than min_days is
not judged, which is how a new table starts.
"""
import argparse
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import history as H     # FLOOR, FLOOR_DAYS, FLOOR_MIN_DAYS: the source floor's own thresholds

HISTORY = ROOT / 'data' / 'history'

# Under the blocking ratio the run stops; between it and the advisory ratio the day is flagged and still publishes.
BLOCK = H.FLOOR                 # the same 0.5 the collectors use for a source
ADVISORY = 0.8


def series(path):
    """{run_date: rows} for one history file, from its own run_date column."""
    out = {}
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            day = row.get('run_date') or ''
            if day:
                out[day] = out.get(day, 0) + 1
    return out


def judge(run, path=HISTORY, days=H.FLOOR_DAYS, min_days=H.FLOOR_MIN_DAYS, changes=None):
    """[(table, rows, median, share, verdict)] for every history table that carries a run_date.

    A table whose coverage changed on a recorded date is compared only against days after that date, the way the source
    collectors restart their own series: on 8 December 2026 the per-course publish switch narrowed to the two MIT
    providers, fact_family_path fell from 42 rows to 10 because a path may only name a course it may publish, and
    without the restart the floor would have flagged a healthy mart for a week instead of naming the change."""
    changes = H.coverage_changes() if changes is None else changes
    out = []
    for path in sorted(Path(path).glob('*.csv')):
        by_day = series(path)
        if run not in by_day:
            continue
        since = changes.get(path.stem, '')
        earlier = [n for d, n in sorted(by_day.items()) if since < d < run and n > 0]
        if len(earlier) < min_days:
            continue
        rows = by_day[run]
        med = statistics.median(earlier[-days:])
        share = rows / med if med else 1.0
        verdict = 'blocking' if share < BLOCK else 'advisory' if share < ADVISORY else 'ok'
        out.append((path.stem, rows, med, share, verdict))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    run = max(d for p in Path(HISTORY).glob('*.csv') for d in series(p))     # the newest day any history file carries
    rows = judge(run)
    if '--show' in argv:
        for table, n, med, share, verdict in rows:
            print(f'{table:28s} {n:>8,} rows  median {med:>10,.0f}  {share * 100:5.1f}%  {verdict}')
        return 0
    bad = [r for r in rows if r[4] == 'blocking']
    for table, n, med, share, verdict in rows:
        if verdict == 'blocking':
            print(f'BELOW FLOOR: {table} has {n:,} rows for {run}, under {BLOCK:.0%} of the median of its last '
                  f'{H.FLOOR_DAYS} days with rows ({med:,.0f}): a table that loses rows must not publish as a good day')
        elif verdict == 'advisory':
            print(f'below its usual size: {table} has {n:,} rows for {run} against a median of {med:,.0f} '
                  f'({share:.0%}); recorded, not blocking')
    if bad:
        print(f'{len(bad)} table(s) below their blocking floor on {run}: the run stops here rather than publishing a '
              'day that lost most of a table')
        return 1
    print(f'{len(rows)} history tables are at or above {ADVISORY:.0%} of their own recent median on {run}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
