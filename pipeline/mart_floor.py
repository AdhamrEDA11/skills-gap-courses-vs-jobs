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
import json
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



# --- the structural checks: not statistical, so a recorded coverage change does not suspend them -------------------
#
# The row floor compares a table with its own past, which is why a recorded denominator change restarts it. That restart
# left fact_family_path unjudged for three days after the 8 December course-pool change, and in those three days a
# builder that stopped early would have looked exactly like a healthy day. These checks look at the table itself and run
# every day, grace window or not.
FAMILY_PATH = 'fact_family_path'
MIN_JOBS = 30          # a family the path builder is asked to cover at all: mart_family_summary.jobs_all_sources >= 30
MIN_NEW_SKILLS = 1     # the builder adds a step only when it brings at least this many uncovered required skills (reference/path_rules.md, variant 1)


def _rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def structure(root=ROOT, run=None):
    """[(check, ok, detail)] for fact_family_path on one run. Cheap, structural, and independent of any median."""
    root = Path(root)
    hist = root / 'data' / 'history'
    pub = root / 'data' / 'published'
    out = []
    path = hist / f'{FAMILY_PATH}.csv'
    if not path.exists():
        return [('table exists', False, f'{path.name} is not in data/history')]
    rows = _rows(path)
    run = run or max((r['run_date'] for r in rows), default=None)
    if not rows or not run:
        return [('non-empty', False, f'{len(rows)} rows in {path.name}: a table with no rows has no path to check')]
    rows = [r for r in rows if r['run_date'] == run]

    out.append(('non-empty', bool(rows), f'{len(rows)} rows for {run}'))

    publishable = {r['course_key']: r for r in _rows(pub / 'stg_course.csv')} if (pub / 'stg_course.csv').exists() else {}
    known = {r['course_key'] for r in _rows(pub / 'dim_course.csv')} if (pub / 'dim_course.csv').exists() else set()
    unknown = sorted({r['course_key'] for r in rows} - known)
    unpublished = sorted({r['course_key'] for r in rows if publishable and r['course_key'] not in publishable})
    out.append(('every course reference resolves', not unknown and not unpublished,
                f'{len(unknown)} keys the published dim_course does not hold, {len(unpublished)} keys whose provider is '
                'off the publish switch' + (f': {unknown[:3] + unpublished[:3]}' if unknown or unpublished else '')))

    seen, dupes = set(), []
    for r in rows:
        key = (r['role_family'], r['step'])
        if key in seen:
            dupes.append(key)
        seen.add(key)
    out.append(('no duplicate family-step rows', not dupes, f'{len(dupes)} duplicate (role_family, step) pairs'))

    fams = set()
    summary = hist / 'mart_family_summary.csv'
    if summary.exists():
        srows = [r for r in _rows(summary) if r['run_date'] == run]
        fams = {r['role_family'] for r in srows
                if int(float(r.get('jobs_all_sources') or 0)) >= MIN_JOBS and r['role_family'] != 'Other / unclassified'}
    have = {r['role_family'] for r in rows}
    missing = sorted(fams - have)
    out.append(('expected family coverage present', not missing,
                f'{len(have)} of {len(fams)} families with {MIN_JOBS}+ postings have a path'
                + (f'; missing: {missing}' if missing else '')))

    # a step adds at least MIN_NEW_SKILLS uncovered required skills, so a path can never be longer than its target divided by that
    over, bad_steps = [], []
    for rf in sorted(have):
        steps = sorted(int(r['step']) for r in rows if r['role_family'] == rf)
        required = max(int(float(r['required'] or 0)) for r in rows if r['role_family'] == rf)
        if steps != list(range(1, len(steps) + 1)):
            bad_steps.append((rf, steps))
        if required and len(steps) > required // MIN_NEW_SKILLS:
            over.append((rf, len(steps), required))
    out.append(('no family exceeding the step limit', not over and not bad_steps,
                f'the builder has no fixed limit, so the limit is what its own rule allows: steps <= required / '
                f'{MIN_NEW_SKILLS} and step numbers contiguous from 1; {len(over)} over, {len(bad_steps)} misnumbered'
                + (f' {over + bad_steps}' if over or bad_steps else '')))

    # path totals against the rules, from the run's own committed inputs (not a hardcoded figure). The grace window of the
    # row floor cannot hide a coverage drop or a shrinking table, because this does not read any history median.
    try:
        import path_replay as PR
        pr_run = run
        PR.HIST, PR.PUB = hist, pub          # the rules read the tree under check, not whichever one the module sits in
        fam_list, want, skills, hours, provider = PR.snapshot(pr_run)
        pool = {k for k in skills if PR.PUBLISH.PROVIDER_PUBLISH.get(provider.get(k, ''), False)}
        exp_cov = exp_steps = exp_req = 0
        for fam in fam_list:
            r = PR.build(fam, want[fam], skills, hours, pool, 1, 'greedy+prune')
            exp_cov, exp_steps, exp_req = exp_cov + r['covered'], exp_steps + r['steps'], exp_req + r['required']
        got_cov = sum(max(int(float(r['covered_after'] or 0)) for r in rows if r['role_family'] == f) for f in have)
        got_req = sum(max(int(float(r['required'] or 0)) for r in rows if r['role_family'] == f) for f in have)
        ok = got_cov == exp_cov and got_req == exp_req and len(rows) >= exp_steps
        detail = (f'run: covered {got_cov} of {got_req} required in {len(rows)} steps; the rules on the committed inputs '
                  f'give {exp_cov} of {exp_req} in {exp_steps}; covered must equal and steps must not fall below')
        out.append(('path totals equal what the rules produce', ok, detail))
    except (OSError, KeyError, ValueError) as e:
        out.append(('path totals equal what the rules produce', False, f'could not replay the rules from the committed inputs: {e!r}'))
    return out

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    run = max(d for p in Path(HISTORY).glob('*.csv') for d in series(p))     # the newest day any history file carries
    rows = judge(run)
    if '--show' in argv:
        for table, n, med, share, verdict in rows:
            print(f'{table:28s} {n:>8,} rows  median {med:>10,.0f}  {share * 100:5.1f}%  {verdict}')
        return 0
    struct = structure()
    for check, ok, detail in struct:
        print(f'{"ok  " if ok else "FAIL"} structure: {check}: {detail}')
    bad = [r for r in rows if r[4] == 'blocking']
    if [c for c in struct if not c[1]]:
        print(f'{len([c for c in struct if not c[1]])} structural check(s) failed on {run}: the row-count floor may be '
              'in its grace window, these are not')
        return 1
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
