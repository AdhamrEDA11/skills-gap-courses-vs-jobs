import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""A table that publishes a fraction of its usual rows must stop the run, not pass every check.

Why. On 10 December 2026 fact_family_path.csv held 19 rows for the day against 40, 41 and 42 on the three days before
it, and fact_family_path is what page 6 is drawn from. Every gate passed: nothing compared a table's size with its own
recent size, so a mart that quietly lost two thirds of its rows looked exactly like a good day. The same shape of fault
is what put 9 rows in the 9 December export while the collector's own log recorded the sources as clean.

The floor is the one the source collectors already use (`history.floor_flags`): a table is below its floor when today's
rows are under `ratio` of the median of its own last `days` days that had rows, judged only once `min_days` such days
exist. One definition of a floor, not two.

  python pipeline/warehouse/mart_floor.py            check; exit 1 when a table is under its blocking floor
  python pipeline/warehouse/mart_floor.py --show     print every table's rows, median and share

Tables are the committed history files that carry a run_date column. A table whose history is shorter than min_days is
not judged, which is how a new table starts.
"""
import argparse
import collections
import csv
import json
import os
import statistics
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import history as H     # FLOOR, FLOOR_DAYS, FLOOR_MIN_DAYS: the source floor's own thresholds
import publish as P     # PROVIDER_PUBLISH: the per-course switch, one home for it

HISTORY = ROOT / 'data' / 'history'

# Under the blocking ratio the run stops; between it and the advisory ratio the day is flagged and still publishes.
BLOCK = H.FLOOR                 # the same 0.5 the collectors use for a source
ADVISORY = 0.8


def series(path, drop=()):
    """{run_date: rows} for one history file, from its own run_date column.

    `drop` holds the sources that did not return a response in the run under test. They are left out of both today's
    count and the history it is compared against, so a table is judged only on the sources that actually delivered."""
    out = {}
    with open(path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        by_source = 'source' in (reader.fieldnames or [])
        for row in reader:
            day = row.get('run_date') or ''
            if not day:
                continue
            if by_source and drop and (row.get('source') or '') in drop:
                continue
            out[day] = out.get(day, 0) + 1
    return out


def failed_sources(run, path=None):
    """{source: status} for the sources that did not return a response in this run.

    A source whose recorded status is an error, a cap or a rate limit never delivered its rows, so a table that is short
    because of it is not evidence of data loss and must not stop the run. A source that returns an empty success page
    keeps status 'ok' and is deliberately absent from this set: that is still data loss and still trips the floor.
    A source whose fields changed ('schema drift: ...') did return rows, so it is absent too."""
    path = H.RUN_HISTORY if path is None else path
    out = {}
    if not Path(path).exists():
        return out
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row.get('run_date') != run:
                continue
            status = (row.get('status') or '').strip()
            # a source that collects several kinds writes one status per kind, joined: 'ok,ok' means it answered
            parts = [x.strip() for x in status.split(',') if x.strip()]
            bad = [x for x in parts if x != 'ok' and not x.startswith('schema drift')]
            if bad:
                out[row.get('source') or ''] = status
    return out


def pinned_history(commit, root=None):
    """`data/history` as it stood at `commit`, extracted to a temporary directory.

    The gate has to judge the same pull the page was rendered from, not whatever the working tree holds when it runs: a
    row that exists only in the working tree - a partial write, another run's leftover, a hand edit - must not move the
    median the day is judged against. The day under test still comes from the working tree, because the run writes it
    after the pinned commit was made; every earlier day comes from the commit."""
    root = Path(root or ROOT)
    tmp = Path(tempfile.mkdtemp(prefix='mart-floor-base-'))
    archive = tmp / 'history.tar'
    with open(archive, 'wb') as fh:
        subprocess.run(['git', '-C', str(root), 'archive', '--format=tar', commit, 'data/history'],
                       check=True, stdout=fh, stderr=subprocess.PIPE)
    with tarfile.open(archive) as tf:
        tf.extractall(tmp)
    return tmp / 'data' / 'history'


def judge(run, path=HISTORY, days=H.FLOOR_DAYS, min_days=H.FLOOR_MIN_DAYS, changes=None, failed=None, pinned=None):
    """[(table, rows, median, share, verdict)] for every history table that carries a run_date.

    A table whose coverage changed on a recorded date is compared only against days after that date, the way the source
    collectors restart their own series: on 8 December 2026 the per-course publish switch narrowed to the two MIT
    providers, fact_family_path fell from 42 rows to 10 because a path may only name a course it may publish, and
    without the restart the floor would have flagged a healthy mart for a week instead of naming the change."""
    changes = H.coverage_changes() if changes is None else changes
    failed = failed_sources(run, Path(path) / 'run_daily.csv') if failed is None else failed
    out = []
    for path in sorted(Path(path).glob('*.csv')):
        with open(path, newline='', encoding='utf-8') as f:
            by_source = 'source' in (csv.DictReader(f).fieldnames or [])
        by_day = series(path, drop=set(failed) if by_source else ())
        if pinned is not None:
            # The day under test is the run's own output and is read where the run wrote it; every earlier day is read
            # from the pinned commit, so the median cannot be moved by anything that exists only in the working tree.
            today = by_day.get(run)
            pinned_path = Path(pinned) / path.name
            by_day = series(pinned_path, drop=set(failed) if by_source else ()) if pinned_path.exists() else {}
            by_day.pop(run, None)
            if today is not None:
                by_day[run] = today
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
        # A table with no source column cannot be split by source, so on a run where a source did not answer a shortfall
        # cannot be attributed to data loss. It is named as unattributable instead of stopping the run; a run with no
        # failed source is judged exactly as before, which is what keeps an empty success page tripping the floor.
        if verdict == 'blocking' and failed and not by_source:
            verdict = 'unattributable'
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
    exp = root / 'data' / 'exports'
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

    # The catalogue a course reference has to resolve in is the one this run will publish, and at the moment the tests
    # run that catalogue is in data/exports: the publish step copies stg_course from there, and notebook 05 merges this
    # run's snapshot into data/exports/dim_course.csv. The files in data/published are the previous run's until that
    # step has run, so they cannot hold a course this run has just discovered. On 11 December 2026 run 48854749219
    # stopped on exactly that: the path named mitx_online:493, a course that run's snapshot held for the first time,
    # and the check called it a provider off the publish switch only because the pre-publish stg_course did not list it.
    # The run's own snapshot is read first; the published files answer for a checkout that has no exports.
    def catalogue(name):
        for d in (exp, pub):
            if (d / name).exists():
                return d / name
        return None
    stg_path, dim_path = catalogue('stg_course.csv'), catalogue('dim_course.csv')
    refs = sorted({r['course_key'] for r in rows})
    missing = [n for n, p in (('stg_course.csv', stg_path), ('dim_course.csv', dim_path)) if p is None]
    if missing:
        out.append(('every course reference resolves', False,
                    f'no catalogue to resolve {len(refs)} course references against: {", ".join(missing)} is in neither '
                    'data/exports nor data/published, so this check has not passed'))
    else:
        snapshot = {r['course_key']: (r.get('source') or r['course_key'].split(':')[0]) for r in _rows(stg_path)}
        stored = {r['course_key'] for r in _rows(dim_path)}
        # dim_course never drops a key and merges this run's snapshot into what it already held, so a key this run's
        # snapshot carries is in the dimension once this run publishes, whether or not the pre-publish file has it yet
        known = stored | set(snapshot)

        def _named(keys):
            shown = ', '.join(f'{k} ({snapshot.get(k) or k.split(":")[0]})' for k in keys[:5])
            return shown + (f' and {len(keys) - 5} more' if len(keys) > 5 else '')

        orphan = [k for k in refs if k not in known]
        dropped = [k for k in refs if k in stored and k not in snapshot]
        off = [k for k in refs if k in snapshot and not P.PROVIDER_PUBLISH.get(snapshot[k], False)]
        parts = []
        if orphan:
            parts.append(f"{len(orphan)} in neither dim_course nor this run's stg_course: {_named(orphan)}")
        if dropped:
            parts.append(f"{len(dropped)} dim_course holds but this run's stg_course does not: {_named(dropped)}")
        if off:
            parts.append(f'{len(off)} from a provider off the publish switch: {_named(off)}')
        out.append(('every course reference resolves', not parts,
                    '; '.join(parts) if parts else
                    f'all {len(refs)} course references resolve, each one in the catalogue this run publishes '
                    f'({stg_path.parent.name}/stg_course.csv) and in the dimension it merges into'))

    seen, dupes = set(), []
    for r in rows:
        key = (r['role_family'], r['step'])
        if key in seen:
            dupes.append(key)
        seen.add(key)
    out.append(('no duplicate family-step rows', not dupes, f'{len(dupes)} duplicate (role_family, step) pairs'))

    # What the rules produce for these inputs, per family (None when the inputs cannot be replayed).
    exp, why_not, ev_faults = _expected(root, run, hist, pub)

    fams = set()
    summary = hist / 'mart_family_summary.csv'
    if summary.exists():
        srows = [r for r in _rows(summary) if r['run_date'] == run]
        fams = {r['role_family'] for r in srows
                if int(float(r.get('jobs_all_sources') or 0)) >= MIN_JOBS and r['role_family'] != 'Other / unclassified'}
    have = {r['role_family'] for r in rows}
    # a family may legitimately have no path (no eligible course brings any required skill): only a family the rules give
    # a path to must have rows, and a family the rules do not know must not
    if exp is not None:
        owed = {f for f, e in exp.items() if e['steps'] > 0}
        missing, extra = sorted(owed - have), sorted(have - set(exp))
    else:
        missing, extra = sorted(fams - have), sorted(have - fams) if fams else []
    out.append(('expected family coverage present', not missing and not extra,
                f'{len(have)} families with rows; {len(missing)} the rules give a path to have none, {len(extra)} have rows '
                'without being a family the rules cover'
                + (f'; missing: {missing}' if missing else '') + (f'; extra: {extra}' if extra else '')))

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

    # every family's path against the rules, row by row, from the run's own committed inputs (no hardcoded figure, no
    # history median, so the row floor's grace window cannot hide a coverage drop). Per family: each row's course is an
    # eligible published course; each row adds at least one still-uncovered required skill, and exactly the skills it
    # lists; covered_after and required are what those rows add up to; and the covered set equals what the rules reach.
    name = "every family's path matches the rules, row by row"
    if not (root / 'data' / 'exports' / 'path_evidence.csv').exists():
        # The replay needs the course-to-skill map the builder used. It cannot re-derive it: stg_course's export drops
        # description (pipeline/warehouse/export_types.py drop_course_description), so re-deriving from what is left rejects pairs
        # the builder accepted and reports a correct table as 131 faults, which is what run 111 did. A check that cannot
        # see its inputs has not passed, and it must not accuse the table: it says so, once, and stops.
        out.append((name, False,
                    'this run wrote no evidence map (data/exports/path_evidence.csv), so the pairs the builder used cannot '
                    'be re-derived from the export, which carries no description. The table was not judged: a check '
                    'without its inputs has not passed'))
    elif exp is None:
        out.append((name, False, f'could not replay the rules from the committed inputs: {why_not}'))
    else:
        # faults in the exported evidence map come first: they say the inputs the table was built from do not survive
        # the title check, which no per-row comparison below can see
        bad = list(ev_faults)
        # the table carries skill NAMES (the page shows them) while the replay keys on skill_id: the two can only be
        # compared while a family's target names are unique, so that is checked here rather than assumed
        dupes = {fam: sorted(n for n, c in collections.Counter(e['names'].get(s, s) for s in e['want']).items() if c > 1)
                 for fam, e in exp.items()}
        dupes = {fam: names for fam, names in dupes.items() if names}
        if dupes:
            bad.append('target skill names are not unique within a family, so a name-keyed table cannot be compared to '
                       f'a skill_id replay: {dupes}')
        tot_cov = tot_req = tot_steps = 0
        for fam in sorted(have & set(exp)):
            e = exp[fam]
            frows = sorted((r for r in rows if r['role_family'] == fam), key=lambda r: int(r['step']))
            cov = set()
            for r in frows:
                k = r['course_key']
                if k not in e['pool']:
                    bad.append(f'{fam} step {r["step"]}: {k} is not an eligible published course')
                    continue
                gain = (e['skills'].get(k, set()) & e['want']) - cov
                listed = {x for x in (r['new_skills'] or '').split(', ') if x}
                if not gain:
                    bad.append(f'{fam} step {r["step"]}: {k} adds no uncovered required skill')
                if e['names'] and listed != {e['names'].get(x, x) for x in gain}:
                    bad.append(f'{fam} step {r["step"]}: new_skills {sorted(listed)!r} != {sorted(e["names"].get(x, x) for x in gain)!r} for {k}')
                cov |= gain
                if int(float(r['covered_after'] or -1)) != len(cov):
                    bad.append(f'{fam} step {r["step"]}: covered_after {r["covered_after"]} but the rows so far cover {len(cov)}')
                if int(float(r['required'] or -1)) != len(e['want']):
                    bad.append(f'{fam} step {r["step"]}: required {r["required"]} but the family has {len(e["want"])}')
            if cov != e['got']:
                bad.append(f'{fam}: covered skill IDs missing {sorted(e["got"]-cov)}, extra {sorted(cov-e["got"])}')
            if len(frows) < e['steps']:
                bad.append(f'{fam}: {len(frows)} steps, fewer than the {e["steps"]} the rules produce')
            tot_cov, tot_req, tot_steps = tot_cov + len(cov), tot_req + len(e['want']), tot_steps + len(frows)
        out.append((name, not bad,
                    f'{len(have)} families, {tot_steps} rows cover {tot_cov} of {tot_req} required skills; the rules give '
                    f'{sum(e["covered"] for e in exp.values())} covered in {sum(e["steps"] for e in exp.values())} steps'
                    + (f'; {len(bad)} faults:\n' + '\n'.join(f'  {fault}' for fault in bad) if bad else '')))
    return out

def _expected(root, run, hist, pub):
    """({family: {'covered', 'steps', 'want', 'skills', 'pool', 'names'}}, None) from the rules on the committed inputs,
    or (None, reason). The rules are the builder's own (pipeline/site/path_replay.py), pointed at the tree under check."""
    try:
        import path_replay as PR
        PR.HIST, PR.PUB, PR.EXP = hist, pub, root / 'data' / 'exports'
        faults = PR.evidence_faults(exp=PR.EXP, pub=pub, run=run)
        fam_list, want, skills, hours, provider = PR.snapshot(run)
        pool = {k for k in skills if PR.PUBLISH.PROVIDER_PUBLISH.get(provider.get(k, ''), False)}
        names = {r['skill_id']: r['skill'] for r in PR.rows(pub / 'dim_skill.csv') if r.get('skill')}
        out = {}
        for fam in fam_list:
            r = PR.build(fam, want[fam], skills, hours, pool, 1, 'greedy+prune')
            got=set().union(*(skills[k] & want[fam] for k in r['path']))
            out[fam] = dict(covered=r['covered'], got=got, steps=r['steps'], want=want[fam], skills=skills, pool=pool, names=names)
        return out, None, faults
    except (OSError, KeyError, ValueError) as e:
        return None, repr(e), []


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    base = os.environ.get('RUN_BASE') or ''
    if '--base' in argv:
        i = argv.index('--base')
        base = argv[i + 1] if i + 1 < len(argv) else ''
        argv = argv[:i] + argv[i + 2:]
    pinned = pinned_history(base) if base else None
    if base:
        print(f'the gate reads every earlier day from {base}, the commit this job pinned and rendered the page from')
    run = max(d for p in Path(HISTORY).glob('*.csv') for d in series(p))     # the newest day any history file carries
    rows = judge(run, pinned=pinned)
    if '--show' in argv:
        for table, n, med, share, verdict in rows:
            print(f'{table:28s} {n:>8,} rows  median {med:>10,.0f}  {share * 100:5.1f}%  {verdict}')
        return 0
    struct = structure()
    for check, ok, detail in struct:
        print(f'{"ok  " if ok else "FAIL"} structure: {check}: {detail}')
    failed = failed_sources(run, HISTORY / 'run_daily.csv')
    if failed:
        print('sources that did not return a response this run, so their rows are not counted as data loss: '
              + ', '.join(f'{s} ({st})' for s, st in sorted(failed.items())))
    for table, n, med, share, verdict in rows:
        if verdict == 'unattributable':
            print(f'not attributed: {table} has {n:,} rows for {run}, {share:.0%} of the median of its last '
                  f'{H.FLOOR_DAYS} days, but {len(failed)} source(s) did not answer and this table has no source column '
                  'to tell their rows apart: recorded, not blocking')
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
