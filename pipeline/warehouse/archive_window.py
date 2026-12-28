import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""The one line the pack needs about the archive, computed from the days the archive actually covers.

Pages 1 and 4 read the course tables, and those are rebuilt per day from the run's own raw.db. The raw snapshot started on
10 December 2026, so the days before it cannot be recomputed from source: they were published before data/raw.db was ever
kept. That limit belongs in the pack, and a typed date in a document goes stale the moment the archive grows, so the
sentence is computed from the days the rebuild actually covers.

The source is the committed rebuild itself, data/history/course/<day>/, not a list kept beside this file: a day is readable
exactly when its tables are in the repository, which is the same fact the pages read from. Add an earlier archived day and
the sentence moves on its own.

  python pipeline/warehouse/archive_window.py                 the sentence for the days this repository holds
  python pipeline/warehouse/archive_window.py --first-stored 2026-12-02
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def readable_days(root=ROOT):
    """The run dates whose course tables are in the repository, oldest first."""
    base = Path(root) / 'data' / 'history' / 'course'
    if not base.exists():
        return []
    return sorted(p.name for p in base.iterdir()
                  if p.is_dir() and (p / 'stg_course_published.csv').exists())


PARTITIONS = ('mart_course_level', 'mart_course_hours', 'mart_course_provider',
              'mart_course_provider_skill', 'stg_course_published')


def selectable_days(root=ROOT):
    """Only offer dates where all dated inputs and all course partitions can answer."""
    import csv
    import model_rels
    from history_tables import KEEP_DAYS_HEAVY
    hist = Path(root) / 'data' / 'history'
    groups = {}
    for _, _, table, key, _ in model_rels.CALC_RELS:
        with (hist / (table + '.csv')).open(newline='', encoding='utf-8-sig') as stream:
            rows = csv.reader(stream)
            pos = next(rows).index(key)
            groups[table] = {row[pos] for row in rows if row and row[pos]}
    days = set.intersection(*groups.values())
    # The course archive can run ahead of the job facts. Bound the window
    # before slicing so an unpublished day cannot displace a retained one.
    through = max(days, default='')
    window = sorted(d for d in groups['course_day'] if d <= through)[-KEEP_DAYS_HEAVY:]
    return [day for day in window if day in days and _complete(hist / 'course' / day)]


def _complete(folder):
    import csv
    for table in PARTITIONS:
        path = folder / (table + '.csv')
        if not path.is_file():
            return False
        with path.open(newline='', encoding='utf-8-sig') as stream:
            if next(csv.DictReader(stream), None) is None:
                return False
    return True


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
