#!/usr/bin/env python3
"""The one line the pack needs about the archive, computed from the days the archive actually covers.

Pages 1 and 4 read the course tables, and those are rebuilt per day from the run's own raw.db. The raw snapshot started on
10 December 2026, so the days before it cannot be recomputed from source: they were published before data/raw.db was ever
kept. That limit belongs in the pack, and a typed date in a document goes stale the moment the archive grows, so the
sentence is computed from the days the rebuild actually covers.

The source is the committed rebuild itself, data/history/course/<day>/, not a list kept beside this file: a day is readable
exactly when its tables are in the repository, which is the same fact the pages read from. Add an earlier archived day and
the sentence moves on its own.

  python pipeline/archive_window.py                 the sentence for the days this repository holds
  python pipeline/archive_window.py --first-stored 2026-12-02
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def readable_days(root=ROOT):
    """The run dates whose course tables are in the repository, oldest first."""
    base = Path(root) / 'data' / 'history' / 'course'
    if not base.exists():
        return []
    return sorted(p.name for p in base.iterdir()
                  if p.is_dir() and (p / 'stg_course_published.csv').exists())


def stored_days(root=ROOT):
    """The run dates the warehouse holds, from the run log, oldest first."""
    log = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
    try:
        import csv
        with open(log, newline='', encoding='utf-8') as f:
            return sorted({r['run_date'] for r in csv.DictReader(f) if r.get('run_date')})
    except (OSError, KeyError):
        return []


def _day_after(day):
    """The day before `first`, as a date, for the sentence: the last day the archive cannot cover."""
    from datetime import date, timedelta
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def sentence(first_stored=None, root=ROOT, readable=None):
    """The line, or '' when there is nothing to disclose because every stored day is readable."""
    readable = readable_days(root) if readable is None else sorted(readable)
    stored = stored_days(root)
    if not readable:
        return ''
    first_readable = readable[0]
    first_stored = str(first_stored or (stored[0] if stored else ''))
    if not first_stored or first_stored >= first_readable:
        return ''
    last_gap = _day_after(first_readable)
    return (f'Course figures are shown from {first_readable}: {first_stored} to {last_gap} were published before the '
            f'raw snapshot existed and cannot be recomputed from source.')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--first-stored', default=None)
    a = ap.parse_args(argv)
    line = sentence(a.first_stored)
    if not line:
        print('every stored day is covered by the archive, so there is no limit to state')
        return 0
    print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
