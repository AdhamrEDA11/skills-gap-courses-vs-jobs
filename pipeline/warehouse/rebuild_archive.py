import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Rebuild every archived day's course tables, oldest first, from the raw snapshots kept on the repository.

The archive is one release per run, tagged raw-<run_date>-<run_id>, holding that run's data/raw.db gzipped and encrypted
with JOB_RAW_KEY. Days are rebuilt in date order because a day's figures are decided against the days before it, and a
later run of the same date supersedes an earlier one: the archive keeps every run, and the day is the newest run's.

Only the marts and the publish switch's per-course rows are kept (pipeline/warehouse/rebuild_course_day.py decides what is written);
the full stg_course stays in the workspace that built them.

  python pipeline/warehouse/rebuild_archive.py --out data/history/course            # every archived day, in order
  python pipeline/warehouse/rebuild_archive.py --missing                            # the days that need it: what the daily run calls
  python pipeline/warehouse/rebuild_archive.py --days 2026-12-10 2026-12-11 --out /tmp/x
  python pipeline/warehouse/rebuild_archive.py --from-db data/raw.db --days 2026-12-20  # the run's own day, before it publishes
  python pipeline/warehouse/rebuild_archive.py --list                               # what the archive holds, no download
  python pipeline/warehouse/rebuild_archive.py --compare-only                        # diff the published day, no download

--from-db is what the daily run calls before it publishes: the run still holds the raw landing store it collected, so
its own day is rebuilt here from that file, with no download and no key, and the manifest generated afterwards counts a
course_day the run has already written instead of one a later workflow is still going to add. The archive rebuild that
fires when the run completes then finds the day already rebuilt to the same numbers and commits nothing.

--missing is the automatic path: the days the archive holds that have no rebuilt directory yet, plus the newest archived
day, because a later run of a date supersedes the earlier one and that day's figures change with it. It is what
.github/workflows/rebuild-archive.yml runs when the daily refresh completes, so a day that publishes is rebuilt without
anyone dispatching this.

Needs GH_TOKEN (to read the releases) and JOB_RAW_KEY (to decrypt them). Exit 1 when a day the archive lists cannot be
rebuilt: a gap would read as a day with no catalogue.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import raw_snapshot  # noqa: E402
import rebuild_course_day  # noqa: E402

REPO = os.environ.get('GITHUB_REPOSITORY') or 'AdhamrEDA11/skills-gap-courses-vs-jobs'


def releases(limit=200):
    """The raw snapshot releases, newest run per date, as [(run_date, tag)], oldest date first."""
    out = subprocess.run(['gh', 'release', 'list', '--repo', REPO, '--limit', str(limit), '--json',
                          'tagName,createdAt'], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f'rebuild_archive: gh release list failed: {(out.stderr or out.stdout).strip()[:300]}')
    by_day = {}
    for rel in json.loads(out.stdout or '[]'):
        tag = rel.get('tagName') or ''
        if not tag.startswith('raw-'):
            continue
        parts = tag.split('-')
        if len(parts) < 4:
            continue
        day = '-'.join(parts[1:4])
        # the archive keeps every run of a date; the day is the newest one, and a later tag wins
        if day not in by_day or (rel.get('createdAt') or '') > by_day[day][1]:
            by_day[day] = (tag, rel.get('createdAt') or '')
    return [(day, by_day[day][0]) for day in sorted(by_day)]


def fetch(tag, dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = subprocess.run(['gh', 'release', 'download', tag, '--repo', REPO, '--dir', str(dest),
                          '--pattern', '*.enc', '--pattern', '*.json'], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f'rebuild_archive: {tag} could not be downloaded: {(out.stderr or out.stdout).strip()[:300]}')
    found = sorted(dest.glob('*.enc'))
    if not found:
        raise SystemExit(f'rebuild_archive: {tag} carries no encrypted snapshot')
    return found[0]


def days_to_rebuild(listed, out):
    """The days this should rebuild: no rebuilt directory yet, and always the newest archived day.

    listed is [(run_date, tag)] oldest first. The newest day is rebuilt even when its directory exists, because a later
    run of the same date supersedes the earlier one: the archive keeps every run and the day is the newest run's, so a
    second run on a day whose tables were already built leaves them saying the earlier run's numbers.
    """
    out = Path(out)
    newest = listed[-1][0] if listed else None
    return [day for day, _ in listed
            if day == newest or not (out / day / 'mart_course_provider.csv').exists()]


def compare_with_published(day, out, published=None):
    """What the rebuilt day says against the set the run published, table by table: the diff the auditor asked for.

    The rebuild starts from the day's own raw.db, so a day that reproduces its published numbers is the strongest check
    available that the archive, the cleaning and the derivation all still agree with what shipped. Only the four marts and
    the publish switch's row count can be compared: the full per-course table is never published, which is the point of
    the switch. Returns [(table, rebuilt, published, same)].
    """
    published = Path(published) if published else ROOT / 'data' / 'published'
    day_dir = Path(out) / str(day)
    rows = []
    for table in ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill'):
        mine = day_dir / f'{table}.csv'
        theirs = published / f'{table}.csv'
        if not (mine.exists() and theirs.exists()):
            rows.append((table, 'missing' if not mine.exists() else 'rebuilt', 'missing' if not theirs.exists() else 'published', False))
            continue
        # a row with a short or long field count reads back with a None key; it is sorted as text so the comparison
        # reports the difference instead of dying on it
        key = lambda r: sorted((str(k), '' if v is None else str(v)) for k, v in r.items())
        a = sorted(csv.DictReader(open(mine, newline='', encoding='utf-8')), key=key)
        b = sorted(csv.DictReader(open(theirs, newline='', encoding='utf-8')), key=key)
        rows.append((table, len(a), len(b), a == b))
    # The per-course table is compared on every column the two copies share, keyed by course_key, not on its row count: a
    # changed price, level or title inside 3,270 matching rows would pass a size check and say nothing.
    mine = day_dir / 'stg_course_published.csv'
    theirs = published / 'stg_course.csv'
    if mine.exists() and theirs.exists():
        a = list(csv.DictReader(open(mine, newline='', encoding='utf-8')))
        b = list(csv.DictReader(open(theirs, newline='', encoding='utf-8')))
        shared = [c for c in (a[0].keys() if a else []) if b and c in b[0]]
        same = len(a) == len(b) and bool(shared)
        if same:
            ka = {r['course_key']: {c: r.get(c) for c in shared} for r in a}
            kb = {r['course_key']: {c: r.get(c) for c in shared} for r in b}
            same = ka == kb
        rows.append((f'stg_course (publish switch rows, {len(shared)} shared column(s))', len(a), len(b), same))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'data' / 'history' / 'course'))
    ap.add_argument('--days', nargs='*', default=None)
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--from-db', default=None,
                    help='rebuild from a local raw landing store instead of downloading the archive: no token and no '
                         'key, one day, named by --days or RUN_DATE. The daily run calls this for its own day before it '
                         'publishes, so the manifest cannot count a course_day the rebuild has not written yet')
    ap.add_argument('--missing', action='store_true',
                    help='rebuild only the days with no rebuilt directory yet, plus the newest archived day')
    ap.add_argument('--compare-published', action='store_true',
                    help='after rebuilding, diff the newest day against data/published and fail on any difference')
    ap.add_argument('--compare-only', action='store_true',
                    help='no download and no rebuild: diff the published day against data/published and fail on a '
                         'difference')
    a = ap.parse_args(argv)
    if a.missing and a.days:
        raise SystemExit('rebuild_archive: --missing and --days answer the same question; give one')
    if a.from_db:
        # The run's own day, from the raw store it collected. Written before publish.py so the day index is final when
        # the manifest counts it: on 20 December 2026 the manifest recorded course_day at 10 rows and the rebuild that
        # ran afterwards took it to 11, so the published row total was one short of the files it described.
        days = a.days or ([os.environ['RUN_DATE']] if os.environ.get('RUN_DATE') else [])
        if len(days) != 1:
            raise SystemExit('rebuild_archive: --from-db rebuilds one day; name it with --days or set RUN_DATE')
        db = Path(a.from_db)
        if not db.exists():
            raise SystemExit(f'rebuild_archive: {db} is not there, so {days[0]} cannot be rebuilt from it')
        try:
            written, stats, pages = rebuild_course_day.rebuild(db, days[0], a.out)
        except SystemExit:
            raise
        except Exception as exc:  # a store with no course pages, a table missing, a column renamed
            raise SystemExit(f'rebuild_archive: {days[0]} could not be rebuilt from {db}: {exc}')
        print(json.dumps({days[0]: {'from_db': str(db), 'course_pages': pages, 'written': written}}, sort_keys=True))
        import archive_window as AW
        index = AW.write_index(course_dir=a.out)
        print(json.dumps({'course_day': len(index), 'first': index[0]['run_date'] if index else None}, sort_keys=True))
        return 0
    if a.compare_only:
        # no release list and no token: this reads the day the rebuild already wrote and the set that shipped
        return _compare(a.out)
    listed = releases()
    if a.list:
        for day, tag in listed:
            print(day, tag)
        return 0
    if a.missing:
        wanted = days_to_rebuild(listed, a.out)
        if not wanted:
            print('rebuild_archive: the archive lists no day, so there is nothing to rebuild')
    else:
        wanted = a.days or [day for day, _ in listed]
    key = os.environ.get('JOB_RAW_KEY') or ''
    if not key:
        raise SystemExit('rebuild_archive: JOB_RAW_KEY is not set, so no snapshot can be decrypted')
    tags = dict(listed)
    summary = {}
    for day in sorted(wanted):
        tag = tags.get(day)
        if not tag:
            raise SystemExit(f'rebuild_archive: the archive holds no snapshot for {day}, so the day cannot be rebuilt')
        work = Path(tempfile.mkdtemp())
        enc = fetch(tag, work)
        db = raw_snapshot.verify(enc, key, work)
        written, stats, pages = rebuild_course_day.rebuild(db, day, a.out)
        summary[day] = {'tag': tag, 'course_pages': pages, 'written': written}
        print(json.dumps({day: summary[day]}, sort_keys=True), flush=True)
    print(json.dumps({'days': len(summary), 'out': str(a.out)}, sort_keys=True))
    # the day index the Date table starts from, written from the days the rebuild has now produced: a new day appears in
    # it here, so the model's first day moves with the archive and never by a date typed into a file.
    import archive_window as AW
    index = AW.write_index(course_dir=a.out)
    print(json.dumps({'course_day': len(index), 'first': index[0]['run_date'] if index else None}, sort_keys=True))
    if a.compare_published:
        return _compare(a.out, rebuilt=summary)
    return 0


def _compare(out, rebuilt=None):
    """Diff the published day's rebuilt tables against the set that shipped, table by table."""
    import json as _json
    manifest = _json.loads((ROOT / 'data' / 'published' / 'manifest.json').read_text(encoding='utf-8'))
    day = str(manifest.get('run_date') or '')
    if rebuilt is not None and day not in rebuilt:
        print(f'the published set is {day} and this run rebuilt {sorted(rebuilt)}: nothing to compare')
        return 0
    if not (Path(out) / day).exists():
        raise SystemExit(f'rebuild_archive: the published set is {day} and there is no rebuilt {day} under {out}, so '
                         'there is nothing to compare it with')
    rows = compare_with_published(day, out)
    for table, mine, theirs, same in rows:
        print(json.dumps({'compare': table, 'rebuilt': mine, 'published': theirs, 'same': same}, sort_keys=True))
    bad = [r for r in rows if not r[3]]
    if bad:
        raise SystemExit(f'rebuild_archive: {day} rebuilt from its own raw snapshot does not match the published set '
                         f'in {len(bad)} table(s): {[r[0] for r in bad]}')
    print(f'{day} rebuilt from its own raw snapshot matches the published set in all {len(rows)} table(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
