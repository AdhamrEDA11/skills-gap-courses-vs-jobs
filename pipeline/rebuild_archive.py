#!/usr/bin/env python3
"""Rebuild every archived day's course tables, oldest first, from the raw snapshots kept on the repository.

The archive is one release per run, tagged raw-<run_date>-<run_id>, holding that run's data/raw.db gzipped and encrypted
with JOB_RAW_KEY. Days are rebuilt in date order because a day's figures are decided against the days before it, and a
later run of the same date supersedes an earlier one: the archive keeps every run, and the day is the newest run's.

Only the marts and the publish switch's per-course rows are kept (pipeline/rebuild_course_day.py decides what is written);
the full stg_course stays in the workspace that built them.

  python pipeline/rebuild_archive.py --out data/history/course            # every archived day, in order
  python pipeline/rebuild_archive.py --days 2026-12-10 2026-12-11 --out /tmp/x
  python pipeline/rebuild_archive.py --list                               # what the archive holds, no download

Needs GH_TOKEN (to read the releases) and JOB_RAW_KEY (to decrypt them). Exit 1 when a day the archive lists cannot be
rebuilt: a gap would read as a day with no catalogue.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'data' / 'history' / 'course'))
    ap.add_argument('--days', nargs='*', default=None)
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args(argv)
    listed = releases()
    if a.list:
        for day, tag in listed:
            print(day, tag)
        return 0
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
    return 0


if __name__ == '__main__':
    sys.exit(main())
