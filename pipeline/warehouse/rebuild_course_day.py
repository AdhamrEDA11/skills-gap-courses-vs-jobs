import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Rebuild one archived day's course tables from its raw landing store, without a warehouse.

stg_course is written once per run and never kept by day, so a stored day cannot answer [Free Share], [Catalogs
Collected], [Published Courses Teaching Nothing] or any of the four course marts. The run's raw.db is archived per run as
raw-<date>-<run_id>, so the day can be built again from the layer the run itself read:

  stg_course                    the course rows, through pipeline/warehouse/stg_course_build.py, the same function the notebook calls
  mart_course_provider          derived from that stg_course by pipeline/warehouse/publish.py's own course_aggregates, not a copy
  mart_course_level
  mart_course_hours
  mart_course_provider_skill

What it does not rebuild: the job side. No measure on any page reads stg_job (it is posting-level and not in the model), so
nothing here touches it, and posting rows stay out of anything this writes.

  python pipeline/warehouse/rebuild_course_day.py --raw /tmp/2026-12-10.db --run 2026-12-10 --out data/history/course
  python pipeline/warehouse/rebuild_course_day.py --raw /tmp/2026-12-10.db --run 2026-12-10 --out /tmp/rebuild --dry-run

Writes <out>/<run>/stg_course.csv and the four marts beside it, and prints the counts each one holds. Exit 1 when the
landing store has no course pages for the day: an empty rebuild would read as a day with no catalogue, which is a claim,
not a failure.
"""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import export_types  # noqa: E402
import normalise  # noqa: E402
import publish  # noqa: E402
import schema_contract as SC  # noqa: E402
import source_register  # noqa: E402
import stg_course_build  # noqa: E402

# The row the notebook inserts, in its own order: 22 values, which is the width of the warehouse's stg_course. The
# published export is wider (it adds level_raw, popularity_score and next_run_year further down the pipeline), and a
# rebuild that invented those columns would be writing a table the run never had.
COLUMNS = ('course_key', 'source', 'source_id', 'title', 'description', 'provider', 'level', 'duration_hours',
           'language', 'certificate', 'price_usd', 'is_free', 'rating', 'popularity', 'last_modified',
           'year_taught', 'instructors', 'has_prerequisites', 'topics', 'source_name', 'source_url', 'collected_at')
COURSE_SOURCES = [s[0] for s in source_register.SOURCES if s[1] == 'course']


def course_pages(raw, run):
    """How many course pages the day actually holds, per source: a rebuild with none of them is not a rebuild."""
    counts = {}
    for source in COURSE_SOURCES:
        (n,) = raw.execute('select count(*) from raw where source=? and run_date=?', (source, run)).fetchone()
        if n:
            counts[source] = n
    return counts


def rebuild(raw_path, run, out, history=None):
    """Write the day's stg_course and its four marts under out/run; return {table: rows written}."""
    raw = sqlite3.connect(f'file:{raw_path}?mode=ro', uri=True)
    # The archive workflow can run even after the daily quality gates refused a pull.
    # Check the exact attempt before opening any output, including an existing good day.
    if raw.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pull_log'").fetchone():
        attempt = raw.execute("SELECT status FROM pull_log WHERE source='freecodecamp' AND run_date=? "
                              "ORDER BY id DESC LIMIT 1", (run,)).fetchone()
        if attempt and attempt[0] != 'ok':
            raw.close()
            raise SystemExit(f'rebuild_course_day: freeCodeCamp collection failed on {run}. Keeping the archive intact.')
    pages = course_pages(raw, run)
    if not pages:
        raise SystemExit(f'rebuild_course_day: {raw_path} holds no course page for {run}, so there is nothing to '
                         f'rebuild and an empty set would read as a day with no catalogue')
    stats = SC.new_stats()
    rows = stg_course_build.build_courses(raw, run, SC.screen, normalise.text_of, source_register.BY_KEY, stats)
    # The run's export is typed before Power BI reads it: level is one scale (Beginner, Intermediate, Advanced, Not stated),
    # dates are calendar dates, and level_raw keeps the source label. A rebuild that skipped this wrote the raw labels and
    # dated nothing, and the diff against the published set caught it: 39 level rows against 22, and every
    # updated_recent_share at zero. The typing is export_types' own, not a copy of it.
    # 'popularity' is the raw column the export splits: the run's table carries one popularity value per source, and
    # export_types turns it into popularity_count and popularity_score, blanks a catalogue-update year and moves a
    # scheduled run's year into next_run_year. Handing it 'popularity_count' instead skipped that split silently, which is
    # how the diff found 70 rows still carrying a 2027 teaching year the run had moved to next_run_year.
    typed_cols, typed_rows = export_types.normalise('stg_course', COLUMNS, rows)
    rows = [tuple(r) for r in typed_rows]
    columns = tuple(typed_cols)
    if not rows:
        raise SystemExit(f'rebuild_course_day: {run} has {sum(pages.values())} course page(s) and built no row')
    day = Path(out) / run
    work = Path(out) / '.work' / run          # the inputs course_aggregates reads beside stg_course, never committed
    work.mkdir(parents=True, exist_ok=True)
    day.mkdir(parents=True, exist_ok=True)
    with open(work / 'stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)
    # the two tables course_aggregates reads beside stg_course: the day's own skill pairs, and the dimension the model
    # carries for every day. A day with no stored pairs builds provider-level marts and an empty skill bridge, which is
    # what that day's run published, and it says so rather than failing.
    history = Path(history) if history else ROOT / 'data' / 'history'
    pairs = history / 'fact_course_skill.csv'
    with open(work / 'fact_course_skill.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'skill_id', 'course_key'])
        if pairs.exists():
            for r in csv.DictReader(open(pairs, newline='', encoding='utf-8')):
                if (r.get('run_date') or '') == run:
                    w.writerow([r['run_date'], r['skill_id'], r['course_key']])
    published = ROOT / 'data' / 'published' / 'dim_course.csv'
    if published.exists():
        (work / 'dim_course.csv').write_bytes(published.read_bytes())
    # The per-course table a reader sees stays filtered to the providers on publish.py's switch, and its content columns
    # stay out: Microsoft Learn's terms allow aggregates only, so the full stg_course stays in the workspace that built
    # the marts and never in the repository. This is the same switch and the same excluded columns publish.py uses.
    keep = [c for c in columns if c not in publish.EXCLUDED_COLS.get('stg_course', {})]
    source_at = columns.index('source')
    published = [dict(zip(columns, r)) for r in rows if publish.PROVIDER_PUBLISH.get(r[source_at]) is True]
    with open(day / 'stg_course_published.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=keep)
        w.writeheader()
        for r in published:
            w.writerow({k: r.get(k, '') for k in keep})
    # course_aggregates reads the three inputs from one directory, so it is pointed at the work copy: the full stg_course
    # carries per-course rows Microsoft Learn's terms do not allow to be published and must never reach a directory the
    # repository commits. Only the marts and the publish switch's rows are written under the day.
    marts = publish.course_aggregates(work, run)
    written = {'stg_course_built': len(rows), 'stg_course_published': len(published)}
    for name, table_rows in marts.items():
        with open(day / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
            keys = sorted({k for r in table_rows for k in r})
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(table_rows)
        written[name] = len(table_rows)
    return written, stats, pages


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw', required=True, help='the decrypted data/raw.db for the day')
    ap.add_argument('--run', required=True, help='the run date the landing store was written for')
    ap.add_argument('--out', default=str(ROOT / 'data' / 'history' / 'course'))
    ap.add_argument('--dry-run', action='store_true', help='build and print the counts, write nothing')
    a = ap.parse_args(argv)
    if a.dry_run:
        raw = sqlite3.connect(f'file:{a.raw}?mode=ro', uri=True)
        pages = course_pages(raw, a.run)
        print(json.dumps({'run': a.run, 'course_pages': pages}, sort_keys=True))
        return 0
    written, stats, pages = rebuild(a.raw, a.run, a.out)
    print(json.dumps({'run': a.run, 'course_pages': pages, 'written': written,
                      'dropped_for_a_missing_field': {s: st['dropped'] for s, st in stats.items() if st.get('dropped')}},
                     sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
