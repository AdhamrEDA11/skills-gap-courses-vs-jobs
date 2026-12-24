"""Daily history files: data/history/skill_daily.csv (one row per skill per run) and data/history/run_daily.csv (one row per source per run).

Kept separate from the notebooks so the rules can be tested without a warehouse. Rules:
  * history is keyed by skill_id (permanent, from reference/skill_dictionary.csv) and also carries the skill name;
  * every day carries run_quality: 'full' when every job source pulled ok, 'degraded' when one did not, 'unknown' for days
    written before this column existed. A trend is only comparable between 'full' days (the denominators differ 2x otherwise);
  * a rerun on the same date replaces that date; every other date is kept untouched.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / 'data' / 'history' / 'skill_daily.csv'
RUN_HISTORY = ROOT / 'data' / 'history' / 'run_daily.csv'
DICTIONARY = ROOT / 'reference' / 'skill_dictionary.csv'
REASONS = ROOT / 'reference' / 'denominator_changes.csv'   # why the job denominator moved on a day, when a collector's coverage changed
SKILL_COLS = ['run_date', 'skill_id', 'skill', 'jobs', 'denominator_jobs', 'demand_share', 'courses', 'denominator_courses',
              'supply_share', 'run_quality', 'job_sources_ok', 'job_sources_total']
LEGACY_COLS = ['run_date', 'skill', 'jobs', 'denominator_jobs', 'demand_share', 'courses', 'denominator_courses', 'supply_share']
RUN_COLS = ['run_date', 'source', 'kind', 'status', 'requests', 'records_raw', 'records_clean', 'below_floor']
FLOOR = 0.60     # a source whose clean rows fall under 60% of its own recent median is degraded, even if its status says ok
FLOOR_DAYS = 7
FLOOR_MIN_DAYS = 3
JUMP = 0.30      # a day-over-day change of the job denominator above this is reported
CEILING = 2.0    # a source whose clean rows are more than twice its own recent median is flagged: an unfiltered feed, a
                 # page size that changed, or a collector that started returning the whole catalogue

HARD_CEILING = 10.0  # the volume that still blocks. Over the 33 day-over-median comparisons in data/history/run_daily.csv
                     # (2026-12-02 to 2026-12-07) the largest ratio is 3.38x and none has passed 5x, so ten times a
                     # source's own median is not more coverage: it is a feed that stopped filtering or a parser that
                     # started matching everything, and that must not publish.
FRESH_MAX_DAYS = 45   # the median age, in days, of a board's postings above which it is flagged (advisory)
LIVE_MAX_DAYS = 30    # a board with nothing newly published in this many days is left out of the run and named on the page
BOARD_VOLUME = ROOT / 'data' / 'history' / 'board_volume.csv'   # per-board rows, one block per run date
FRESH_MISSING = 0.20  # the share of a source's postings with no posted_at above which the date field itself is broken


def run_date(env=None):
    """The one run date of a run: RUN_DATE when run.py set it, else today in UTC (never the machine's local date)."""
    import os
    return (env if env is not None else os.environ).get('RUN_DATE') or datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def dictionary_ids(path=DICTIONARY):
    with open(path, newline='', encoding='utf-8') as f:
        return {r['skill']: int(r['skill_id']) for r in csv.DictReader(f)}


def reasons(path=REASONS):
    """{run_date: why the job denominator changed that day}. Written by hand when a collector starts or stops covering
    part of a board, so a jump in the denominator is read as the coverage change it is rather than hunted as a fault."""
    if not Path(path).exists():
        return {}
    with open(path, newline='', encoding='utf-8') as f:
        return {r['run_date'].strip(): r['reason'].strip() for r in csv.DictReader(f) if (r.get('run_date') or '').strip()}


def read_skill_history(path=HISTORY, ids=None):
    """Read the history in the current layout. Legacy 8-column rows get skill_id from the dictionary and run_quality 'unknown'."""
    ids = ids if ids is not None else dictionary_ids()
    out = []
    if not Path(path).exists():
        return out
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if not r.get('run_date'):
                continue
            if 'skill_id' not in r:
                r = dict(r, skill_id=str(ids.get(r['skill'], '')), run_quality='unknown', job_sources_ok='', job_sources_total='')
            out.append({c: r.get(c, '') or '' for c in SKILL_COLS})
    return out


def append_skill_day(run, new, quality, ok, total, path=HISTORY, ids=None):
    """new: iterable of (skill, jobs, denominator_jobs, demand_share, courses, denominator_courses, supply_share), skill_id order.
    Returns (days_kept, rows_written). Replaces rows of `run`, keeps every other date as it was."""
    ids = ids if ids is not None else dictionary_ids()
    old = [r for r in read_skill_history(path, ids) if r['run_date'] != run]
    add = [dict(zip(SKILL_COLS, [run, ids[s[0]], *s, quality, ok, total])) for s in new]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + '.tmp')
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, SKILL_COLS, lineterminator='\n'); w.writeheader(); w.writerows(old + add)
    tmp.replace(path)
    return len({r['run_date'] for r in old}), len(add)


def coverage_changes(path=REASONS):
    """{source: the run_date on which its coverage last changed}, from the same hand-written file that explains the job
    denominator. A row with no `source` is a whole-run change and restarts nobody's series."""
    out = {}
    if not Path(path).exists():
        return out
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            src, day = (r.get('source') or '').strip(), (r.get('run_date') or '').strip()
            if src and day:
                out[src] = max(out.get(src, ''), day)
    return out


def previous_clean(run, path=RUN_HISTORY, days=FLOOR_DAYS, changes=None):
    """{source: [records_clean of its last `days` runs before `run` that returned rows]} - the series the floor compares against.
    Runs that returned nothing are left out so one bad day cannot drag the median down with it. A source whose coverage
    changed on a recorded date is compared only against runs after that date: its volume moved because what it covers
    moved, and the old median would either flag a healthy source or hide a real break. With fewer than FLOOR_MIN_DAYS
    runs since the change the floor judges nothing, which is what it already does for a new source."""
    changes = coverage_changes() if changes is None else changes
    prev = {}
    if Path(path).exists():
        with open(path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                src = r['source']
                if src in changes and r['run_date'] <= changes[src]:
                    continue
                if r['run_date'] < run and int(r['records_clean'] or 0) > 0:
                    prev.setdefault(src, {})[r['run_date']] = int(r['records_clean'])
    return {s: [v[d] for d in sorted(v)[-days:]] for s, v in prev.items()}


def floor_flags(rows, run, path=RUN_HISTORY, ratio=FLOOR, days=FLOOR_DAYS, min_days=FLOOR_MIN_DAYS, changes=None):
    """Sources whose records_clean today is under `ratio` of the median of their last `days` earlier runs that had rows.
    rows: (source, kind, status, requests, records_raw, records_clean). Needs `min_days` earlier days, else nothing is flagged."""
    import statistics
    prev = previous_clean(run, path, days, changes)
    out = []
    for r in rows:
        hist = prev.get(r[0], [])
        if len(hist) >= min_days and (r[5] or 0) < ratio * statistics.median(hist):
            out.append(r[0])
    return out


def band_flags(rows, run, path=RUN_HISTORY, ratio=CEILING, days=FLOOR_DAYS, min_days=FLOOR_MIN_DAYS, changes=None):
    """Sources whose records_clean today is more than `ratio` times the median of their last `days` earlier runs that had rows.
    The other direction from floor_flags: nothing used to catch a source that started returning several times its own normal
    volume. rows: (source, kind, status, requests, records_raw, records_clean). Needs `min_days` earlier days."""
    import statistics
    prev = previous_clean(run, path, days, changes)
    out = []
    for r in rows:
        hist = prev.get(r[0], [])
        if len(hist) >= min_days and (r[5] or 0) > ratio * statistics.median(hist):
            out.append(r[0])
    return out


def freshness(pairs, run, max_days=FRESH_MAX_DAYS, missing=FRESH_MISSING):
    """{source: {'n', 'median_age', 'missing_share', 'stale', 'why'}} for one day's postings.
    pairs: [(source, posted_at or '')]. A posting dated after the run date counts as age 0 rather than as a negative age, and
    a value that will not parse counts as missing, so a broken date field shows up as missing rather than as fresh."""
    import statistics
    today = datetime.date.fromisoformat(run)
    ages, absent = {}, {}
    for src, posted in pairs:
        a, b = ages.setdefault(src, []), absent.setdefault(src, 0)
        text = (posted or '').strip()[:10]
        if not text:
            absent[src] = b + 1
            continue
        try:
            d = datetime.date.fromisoformat(text)
        except ValueError:
            absent[src] = b + 1
            continue
        ages[src].append(max((today - d).days, 0))
    out = {}
    for src in set(ages) | set(absent):
        a, n_absent = ages.get(src, []), absent.get(src, 0)
        n = len(a) + n_absent
        share = (n_absent / n) if n else 0.0
        med = statistics.median(a) if a else None
        why = []
        if n == 0:
            why.append('no postings to date')
        else:
            why.append(f'{n} postings, {n_absent} without a date ({share:.0%})')
            if med is not None:
                why.append(f'median age {med:g} days')
            if share > missing:
                why.append(f'more than {missing:.0%} carry no posted_at, so the date field is broken')
            if med is not None and med > max_days:
                why.append(f'older than {max_days} days')
        stale = bool(n) and ((share > missing) or (med is not None and med > max_days) or med is None)
        out[src] = {'n': n, 'median_age': med, 'newest_age': min(a) if a else None, 'missing_share': share,
                    'stale': stale, 'why': '; '.join(why)}
    return out


def listing_age_rows(pairs, run):
    """G17 verdicts per named board, advisory only; absent dates belong to the separate date-coverage gate.

    The median age is reported next to the count and never blocks. A median measures the mix of old and new listings, not
    whether a board is alive: on 10 December 2026 greenhouse: Canonical showed an 878-day median with a posting three days
    old and a listing updated the day before, because the employer keeps evergreen postings. Blocking on that stopped the
    whole pipeline over a property that does not indicate a problem. Liveness is judged by the newest posting instead, in
    drop_boards below."""
    out=[]
    for board, values in sorted(freshness(pairs, run).items()):
        median=values['median_age']; newest=values.get('newest_age')
        ok=median is None or median < FRESH_MAX_DAYS
        detail=values['why'] if median is not None else 'NOT CHECKED: no usable listing dates'
        if newest is not None:
            detail+=f'; newest posting {newest} days before the run'
        out.append((board, ok, detail, 'advisory'))
    return out


def drop_boards(dates_by_board, run, live_days=LIVE_MAX_DAYS):
    """The boards with nothing newly published lately, from {board: [posted dates]} to a list of dicts.

    The date compared is the first publication the board lists, which is what `posted_at` carries, so this says "no new
    role since then", not "the board is dead": on 10 December three boards were dropped whose APIs still answered and
    still listed roles, and a reader was told they had "stopped producing", which was false. Liveness does not stop the
    run: the board is left out of this run's sources and named on the site with the date of its newest first publication. A pipeline that goes dark because one board died is worse than
    one that publishes and says which board is missing, and a source that silently disappears is the same lie as one that
    silently appears healthy."""
    today=datetime.date.fromisoformat(run)
    out=[]
    for board, dates in sorted(dates_by_board.items()):
        parsed=[]
        for d in dates:
            try: parsed.append(datetime.date.fromisoformat(str(d)[:10]))
            except (TypeError, ValueError): pass
        newest=max(parsed) if parsed else None
        age=(today-newest).days if newest else None
        if age is None or age > live_days:
            src, _, employer = board.partition(': ')
            out.append(dict(board=board, source=src, employer=employer or board, newest=newest.isoformat() if newest else '',
                            postings=len(dates), age=age))
    return out


def board_volume_flags(counts, run, path=BOARD_VOLUME, days=7, min_days=3, ratio=0.6):
    """Advisory volume floor per board: today's rows against the median of that board's own last runs that had rows.

    This is a volume floor, not a completeness check. No feed used here publishes an independent total to compare
    against (Greenhouse's meta.total equals exactly what it returned, and Ashby and Lever publish none), so a board
    serving a fraction of its usual rows is flagged for a look and the day still publishes."""
    import statistics
    hist={}
    path=Path(path)
    if path.exists():
        with open(path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['run_date'] < run:
                    hist.setdefault(r['board'], {})[r['run_date']]=int(r['postings'] or 0)
    out=[]
    for board, n in sorted(counts):
        days_with=[v for d, v in sorted(hist.get(board, {}).items())][-days:]
        days_with=[v for v in days_with if v]
        if len(days_with) < min_days:
            out.append((board, True, f'{n} postings; not judged yet, {len(days_with)} earlier run(s) with rows'))
            continue
        med=statistics.median(days_with)
        share=(n/med) if med else 1.0
        ok=share >= ratio
        out.append((board, ok, f'{n} postings against a median of {med:,.0f} over its last {len(days_with)} runs '
                               f'({share:.0%})' + ('' if ok else f'; under the {ratio:.0%} volume floor')))
    return out


def append_board_volume(counts, run, path=BOARD_VOLUME):
    """One block per run date, a rerun replacing its own rows, like every other history file."""
    path=Path(path)
    old=[]
    if path.exists():
        with open(path, newline='', encoding='utf-8') as f:
            old=[r for r in csv.DictReader(f) if r['run_date'] != run]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w=csv.DictWriter(f, ['run_date', 'board', 'postings'], lineterminator='\n'); w.writeheader()
        w.writerows(old)
        w.writerows({'run_date': run, 'board': b, 'postings': n} for b, n in sorted(counts))


def append_run_day(run, rows, path=RUN_HISTORY, flagged=()):
    """rows: (source, kind, status, requests, records_raw, records_clean). One block per run date, reruns replace it."""
    old = []
    if Path(path).exists():
        with open(path, newline='', encoding='utf-8') as f:
            old = [r for r in csv.DictReader(f) if r['run_date'] != run]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, RUN_COLS, lineterminator='\n'); w.writeheader(); w.writerows(old)
        w.writerows(dict(zip(RUN_COLS, [run, *r, 1 if r[0] in flagged else 0])) for r in rows)


def quality_of(source_rows, flagged=()):
    """source_rows: (source, kind, status, requests, records_raw). Returns (quality, ok, total) over the job sources.
    A job source is ok when its status is 'ok', it made requests, returned records, and is not below its floor (see floor_flags)."""
    jobs = [r for r in source_rows if r[1] != 'course']
    ok = sum(1 for r in jobs if r[0] not in flagged and (r[2] or '').strip() and all(x.strip() == 'ok' for x in r[2].split(',')) and (r[3] or 0) > 0 and (r[4] or 0) > 0)
    return ('full' if jobs and ok == len(jobs) else 'degraded'), ok, len(jobs)


def check(path=HISTORY, ids=None, reasons_path=REASONS):
    """Return (failures, warnings). Failures stop the run before anything is committed."""
    ids = ids if ids is not None else dictionary_ids()
    rows = read_skill_history(path, ids)
    fail, warn = [], []
    if len(set(ids.values())) != len(ids):
        fail.append('dictionary skill_id is not unique')
    seen = {}
    for r in rows:
        k = (r['run_date'], r['skill_id'] or r['skill'])
        if k in seen:
            fail.append(f'duplicate history row {k}')
        seen[k] = 1
        if not r['skill_id']:
            warn.append(f"{r['run_date']} {r['skill']}: skill no longer in the dictionary (kept, no skill_id)")
        elif r['skill'] in ids and int(r['skill_id']) != ids[r['skill']]:
            fail.append(f"skill {r['skill']} has skill_id {r['skill_id']} in history on {r['run_date']} but {ids[r['skill']]} in the dictionary: ids were reassigned")
    by_id = {}
    for r in rows:
        by_id.setdefault(r['skill_id'], set()).add(r['skill'])
    for i, names in by_id.items():
        if i and len(names) > 1:
            warn.append(f'skill_id {i} was renamed: {sorted(names)}')
    den = {}
    for r in rows:
        den[r['run_date']] = int(r['denominator_jobs'] or 0)
    days = sorted(den)
    why = reasons(reasons_path)
    for a, b in zip(days, days[1:]):
        if den[a] and abs(den[b] / den[a] - 1) > JUMP:
            cause = why.get(b) or why.get(a)
            warn.append(f'job denominator {den[a]} on {a} -> {den[b]} on {b} ({100*(den[b]/den[a]-1):+.0f}%): shares are not comparable across these days'
                        + (f'; recorded reason: {cause}' if cause else ''))
    return fail, warn


if __name__ == '__main__':
    f, w = check()
    for x in w: print('WARN', x)
    for x in f: print('FAIL', x)
    raise SystemExit(1 if f else 0)
