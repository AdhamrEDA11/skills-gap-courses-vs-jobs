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


def intersect_days(sets):
    """Intersect actual dates. Endpoints alone cannot detect a missing middle run."""
    groups = [set(group) for group in sets]
    return sorted(set.intersection(*groups)) if groups else []


def selectable_days(root=ROOT):
    """Mirror Date[Is Available], including the bounded Power Query archive partitions."""
    import csv
    import model_rels
    from history_tables import KEEP_DAYS_HEAVY
    hist = Path(root) / 'data' / 'history'
    dates = {}
    for _, _, table, key, _ in model_rels.CALC_RELS:
        if table in model_rels.ARCHIVE_TABLES:
            continue
        with (hist / (table + '.csv')).open(encoding='utf-8', newline='') as fh:
            reader = csv.reader(fh)
            pos = next(reader).index(key)
            dates[table] = {r[pos] for r in reader if r and r[pos]}
    window = sorted(dates['course_day'])[-KEEP_DAYS_HEAVY:]
    for table in model_rels.ARCHIVE_TABLES:
        file = 'stg_course_published' if table == 'stg_course' else table
        dates[table] = set()
        for day in window:
            path = hist / 'course' / day / (file + '.csv')
            with path.open(encoding='utf-8', newline='') as fh:
                if next(csv.DictReader(fh), None) is None:
                    raise ValueError(f'Empty snapshot: {path}')
            dates[table].add(day)
    return intersect_days(dates.values())


def stored_days(root=ROOT):
    """The run dates the warehouse holds, from the run log, oldest first."""
    log = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
    try:
        import csv
        with open(log, newline='', encoding='utf-8') as f:
            return sorted({r['run_date'] for r in csv.DictReader(f) if r.get('run_date')})
    except (OSError, KeyError):
        return []


INDEX = 'course_day.csv'


def write_index(root=ROOT, readable=None, course_dir=None, index_path=None):
    """Write data/history/course_day.csv: one row per day whose course tables the repository holds.

    This is the model's own statement of which days it can serve, and it is why the Date table starts where it does: the
    Date table starts on the newest first day among the tables it relates, so a day index that begins on the first rebuilt
    day moves the slicer's start to that day by the model's own rule instead of by a date typed into a file. Written from
    the committed rebuild directories, so it cannot disagree with what the pages read.

    Columns: run_date, and courses - the market catalogue size that day's rebuilt mart_course_provider sums to - so the
    row is not an empty marker.
    """
    import csv
    base = Path(course_dir) if course_dir is not None else Path(root) / 'data' / 'history' / 'course'
    if readable is None:
        readable = sorted(p.name for p in base.iterdir()
                          if p.is_dir() and (p / 'stg_course_published.csv').exists()) if base.exists() else []
    readable = sorted(readable)
    rows = []
    for day in readable:
        path = base / day / 'mart_course_provider.csv'
        courses = ''
        try:
            with open(path, newline='', encoding='utf-8') as f:
                courses = str(sum(int(r['courses']) for r in csv.DictReader(f)))
        except (OSError, KeyError, ValueError):
            pass
        rows.append({'run_date': day, 'courses': courses})
    out = Path(index_path) if index_path is not None else base.parent / INDEX
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['run_date', 'courses'])
        w.writeheader()
        w.writerows(rows)
    return rows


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
