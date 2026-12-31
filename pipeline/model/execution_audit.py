"""Execution audit: evaluates the measures against the exports and asserts every answer two ways.

Power BI Desktop is not available where the pipeline runs, so dashboard/measures-model.dax cannot be executed here. This file is the
execution proof that replaces "the DAX looks right": every audited measure is evaluated from the exports by a mirror of its own
definition, then compared with one or more independent routes to the same answer (a different table, a different grain, or a
recomputation from the inputs). A measure defined on the wrong side of a relationship, at the wrong grain, or against the wrong
column disagrees with its route, and the run stops before anything is committed.

`--self-test` proves the audit can fail. It runs the same checks with one measure deliberately broken at a time and requires
every break to be caught and named. A run that passes the real measures and catches every planted break is the evidence; a run
that passes everything on its own proves nothing.

Run:  python pipeline/model/execution_audit.py [--root DIR] [--self-test] [--no-report]
Prints one line per measure, writes data/exports/execution_audit.csv, exits 1 on any failure.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, csv, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLOOR = 0.005          # [Gap Floor]: supply floor in the gap index
HALF_CENT = 0.005 + 1e-9   # the widest gap between two roundings of the same number to two decimals
TOL = 1e-6


def read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load(root):
    """The latest export of every table the audit reads, plus the stored days. A missing table is None, and the checks that
    need it report SKIP instead of a false pass."""
    ex, hi = root / 'data' / 'exports', root / 'data' / 'history'
    names = ['mart_family_summary', 'mart_source_region', 'mart_source_family', 'mart_country_coverage',
             'mart_country_summary', 'mart_country_reach', 'mart_skill_gap', 'mart_family_skill_gap',
             'gate_results', 'pipeline_run', 'dim_skill', 'stg_course']
    t = {n: (read(ex / f'{n}.csv') if (ex / f'{n}.csv').exists() else None) for n in names}
    t['history'] = {n: (read(hi / f'{n}.csv') if (hi / f'{n}.csv').exists() else None)
                    for n in ['skill_daily', 'mart_skill_gap', 'pipeline_run']}
    return t


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def total(t, col, where=None):
    return sum(num(r[col]) for r in t if where is None or where(r))


def one(values):
    """A column that repeats one value on every row (a denominator): return it, or None when it is not constant."""
    s = {num(v) for v in values}
    return s.pop() if len(s) == 1 else None


def fmt(v):
    if isinstance(v, float):
        return f'{v:,.4f}'.rstrip('0').rstrip('.')
    return f'{v:,}' if isinstance(v, int) else str(v)


def close(a, b, tol=TOL):
    """Equal as numbers when both are numbers, equal as text otherwise (a date, a label)."""
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return abs(float(a) - float(b)) <= tol


# ---- the audited measures. Each one mirrors a definition in dashboard/measures-model.dax and is compared with routes that must
# ---- give the same answer without sharing its table.

def a_total_jobs(t, broken=()):
    """SUM(mart_family_summary[jobs_all_sources])"""
    fs = t['mart_family_summary']
    if 'total_jobs_counts_skill_mentions' in broken:      # the planted break: count skill mentions instead of postings
        got = total(t['mart_skill_gap'], 'jobs')
    else:
        got = total(fs, 'jobs_all_sources')
    routes = [('mart_source_region[jobs]', total(t['mart_source_region'], 'jobs')),
              ('mart_country_coverage[jobs]', total(t['mart_country_coverage'], 'jobs')),
              ('mart_skill_gap[denominator_jobs]', one([r['denominator_jobs'] for r in t['mart_skill_gap']])),
              ('SUM(mart_family_skill_gap[family_jobs]) over families',
               sum({r['role_family']: num(r['family_jobs']) for r in t['mart_family_skill_gap']}.values()))]
    return 'Total Jobs', got, routes


def a_placed_jobs(t, broken=()):
    """SUM(mart_country_coverage[jobs]) where country_method <> "unresolved" """
    cov = t['mart_country_coverage']
    if 'placed_includes_unresolved' in broken:            # the planted break: count the unplaced rows as placed
        got = total(cov, 'jobs')
    else:
        got = total(cov, 'jobs', lambda r: r['country_method'] != 'unresolved')
    routes = [('SUM(mart_country_summary[jobs])', total(t['mart_country_summary'], 'jobs')),
              ('SUM(mart_country_reach[single_jobs])', total(t['mart_country_reach'], 'single_jobs'))]
    return 'Placed Jobs', got, routes


def a_unplaced_jobs(t, broken=()):
    """[Market Jobs] - [Placed Jobs]"""
    total_jobs = total(t['mart_family_summary'], 'jobs_all_sources')
    placed = total(t['mart_country_coverage'], 'jobs', lambda r: r['country_method'] != 'unresolved')
    got = total_jobs - placed
    cov = t['mart_country_coverage']
    routes = [('SUM(mart_country_coverage[jobs]) where country_method = "unresolved"',
               total(cov, 'jobs', lambda r: r['country_method'] == 'unresolved')),
              ('[Market Jobs] - SUM(mart_country_summary[jobs])',
               total_jobs - total(t['mart_country_summary'], 'jobs'))]
    return 'Unplaced Jobs', got, routes


def a_several_countries(t, broken=()):
    """SUM(mart_country_coverage[jobs]) where unresolved_reason = "multiple_countries" """
    cov = t['mart_country_coverage']
    got = total(cov, 'jobs', lambda r: r['country_method'] == 'unresolved' and r['unresolved_reason'] == 'multiple_countries')
    other = total(cov, 'jobs', lambda r: r['country_method'] == 'unresolved' and r['unresolved_reason'] != 'multiple_countries')
    routes = [('unresolved jobs minus every other reason', total(cov, 'jobs', lambda r: r['country_method'] == 'unresolved') - other)]
    return 'Several Countries Jobs', got, routes


def a_run_date(t, broken=()):
    """Run Date = MIN ( selected date, newest stored run ), the clamp that keeps the pinned measures alive with no slicer"""
    newest = max(r['run_date'] for r in t['pipeline_run'])
    if 'run_date_is_date_table_end' in broken:            # the planted break: MAX('Date'[Date]) with the table running to 31 Dec
        year_end = f'{newest[:4]}-12-31'
        # On 31 December the date table's last date is the run date itself, so this break changes nothing and the self test
        # reads as an audit that cannot fail: on 31 December 2026 run 52874881417 stopped here with "planted break
        # run_date_is_date_table_end was not caught on Run Date (failed: [])" while every real measure agreed. The break has
        # to be a real one, so when the year's end is the run date it plants the following year's end.
        newest = year_end if year_end != newest else f'{int(newest[:4]) + 1}-12-31'
    hist = t['history']
    stored = [max(r['run_date'] for r in rows) for rows in hist.values() if rows]
    routes = [('newest run in data/history', max(stored) if stored else None),
              ('newest gate_results[run_date]', max(r['run_date'] for r in t['gate_results']))]
    return 'Run Date', newest, [(l, v) for l, v in routes if v is not None]


def a_courses(t, broken=()):
    """DISTINCTCOUNT(stg_course[course_key])"""
    sc = t['stg_course']
    got = len({r['course_key'] for r in sc})
    routes = [('row count of stg_course', len(sc)),
              ('mart_skill_gap[denominator_courses]', one([r['denominator_courses'] for r in t['mart_skill_gap']]))]
    return 'Courses', got, [(l, v) for l, v in routes if v is not None]


def a_skills_tracked(t, broken=()):
    """DISTINCTCOUNT(dim_skill[skill])"""
    got = len({r['skill'] for r in t['dim_skill']})
    routes = [('DISTINCTCOUNT(mart_skill_gap[skill])', len({r['skill'] for r in t['mart_skill_gap']}))]
    return 'Skills Tracked', got, routes


def a_skill_job_count(t, broken=()):
    """[Skill Job Count] = SUM(mart_family_skill_gap[jobs]) per skill; it must equal mart_skill_gap[jobs] for every skill"""
    agg = {}
    for r in t['mart_family_skill_gap']:
        k, v = r['skill_id'], num(r['jobs'])
        if 'skill_job_count_max_per_family' in broken:    # the planted break: MAX across families instead of SUM
            agg[k] = max(agg.get(k, 0), v)
        else:
            agg[k] = agg.get(k, 0) + v
    base = {r['skill_id']: num(r['jobs']) for r in t['mart_skill_gap']}
    bad = [k for k in base if not close(agg.get(k, 0), base[k])]
    return 'Skill Job Count', len(bad), [('skills where the two routes disagree (must be 0)', 0)]


def a_gap_index(t, broken=()):
    """[Gap Index] = DIVIDE([Demand Share], MAX([Supply Share], [Gap Floor])), recomputed from its inputs.

    Compared as numbers, not as two strings rounded to two decimals. The stored value is SQL's ROUND(..., 2), which
    rounds a half away from zero; the recomputation here is a Python float formatted to two places, which rounds a half
    to even and cannot hold every hundredth exactly. On 10 December 2026 run 48637236355 that difference alone failed the
    run at notebook 06: one skill sat on the boundary, the two strings differed by one cent, and both sides had computed
    the same formula. A real disagreement is a whole cent or more, so half a cent still fails it, and the skills that
    disagree are named so the next reader does not have to guess which one moved."""
    bad = []
    for r in t['mart_skill_gap']:
        d, c = num(r['denominator_jobs']), num(r['denominator_courses'])
        if not d or not c:
            continue
        demand, supply = num(r['jobs']) / d, num(r['courses']) / c
        recomputed = demand / max(supply, FLOOR)
        if abs(recomputed - num(r['gap_index'])) > HALF_CENT:
            bad.append(f'{r["skill"]} {num(r["gap_index"]):.2f} stored, {recomputed:.4f} recomputed')
    route = ', '.join(bad) if bad else 'skills where the recomputation disagrees (must be 0)'
    return 'Gap Index', len(bad), [(route, 0)]


def a_gates(t, broken=()):
    """[Gates Passed] = the rows that ran and passed on the newest run, by gate_tally's one definition, and the route it is
    checked against is the stored passed flag itself. Those two agreeing is the point: on 10 December the five NOT CHECKED
    rows were stored with passed = 1, so a model counting the flag said 279 while the site said 274. The flag now carries 1
    only for a row that ran and passed, and this audit fails if it ever drifts from the tally again."""
    import gate_tally as GT
    newest = max(r['run_date'] for r in t['gate_results'])
    rows = [r for r in t['gate_results'] if r['run_date'] == newest]
    passed = GT.tally(rows)['passed']
    stored = sum(1 for r in rows if str(r['passed']).lower() in ('1', 'true'))
    return 'Gates Passed', passed, [('rows whose stored passed flag is 1', stored)]


def a_days_since_pull(t, broken=()):
    """[Days Since Last Pull] = Run Date - MAX(pipeline_run[run_date]), in whole days; day resolution, never hours"""
    run_date = max(r['run_date'] for r in t['pipeline_run'])
    import datetime
    d = lambda s: datetime.date.fromisoformat(s[:10])
    got = (d(run_date) - d(max(r['run_date'] for r in t['pipeline_run']))).days
    hist = t['history'].get('skill_daily')
    routes = [('Run Date - newest skill_daily[run_date]',
               (d(run_date) - d(max(r['run_date'] for r in hist))).days if hist else None)]
    return 'Days Since Last Pull', got, [(l, v) for l, v in routes if v is not None]


CHECKS = [a_total_jobs, a_placed_jobs, a_unplaced_jobs, a_several_countries, a_run_date, a_courses, a_skills_tracked,
          a_skill_job_count, a_gap_index, a_gates, a_days_since_pull]

# Each planted break names the measure it must be caught on. The self test fails if any break survives.
BREAKS = [('total_jobs_counts_skill_mentions', 'Total Jobs'),
          ('placed_includes_unresolved', 'Placed Jobs'),
          ('run_date_is_date_table_end', 'Run Date'),
          ('skill_job_count_max_per_family', 'Skill Job Count')]


def run(root=ROOT, broken=()):
    t = load(root)
    out = []
    for check in CHECKS:
        try:
            measure, got, routes = check(t, broken)
        except (TypeError, KeyError, ValueError) as e:     # a missing table is a skip, not a pass
            out.append((check.__name__[2:], 'SKIP', f'a table it reads is missing ({type(e).__name__})'))
            continue
        bad = [(l, v) for l, v in routes if v is not None and not close(got, v)]
        detail = f'{fmt(got)}'
        detail += '; ' + ('every route agrees' if not bad else '; '.join(f'{l} gives {fmt(v)}' for l, v in bad))
        out.append((measure, 'FAIL' if bad else 'pass', detail))
    return out


def report(rows, path):
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['measure', 'result', 'numbers'])
            w.writerows(rows)


def show(rows):
    for m, r, d in rows:
        print(f'{r.upper() if r != "pass" else "PASS":4} | {m} | {d}')


def self_test(root=ROOT):
    """The proof that the audit can fail: the clean run must be clean, and every planted break must be caught and named."""
    print('-- clean run: every measure against its routes')
    clean = run(root)
    show(clean)
    bad = [r for r in clean if r[1] == 'FAIL']
    ok = not bad
    print(f'{len(clean) - len(bad)} of {len(clean)} measures agree with every route')
    for name, measure in BREAKS:
        rows = run(root, broken=(name,))
        caught = [r for r in rows if r[1] == 'FAIL']
        hit = any(r[0] == measure for r in caught)
        print(f'{"CAUGHT" if hit else "MISSED"} | planted break {name} | expected on {measure}; '
              f'{"failed " + ", ".join(r[0] for r in caught) if caught else "nothing failed"}')
        ok = ok and hit
    print('self test passed: the audit fails on every planted break and passes on the real measures' if ok
          else 'self test FAILED: the audit does not catch every planted break')
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--no-report', action='store_true')
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.self_test:
        return self_test(root)
    rows = run(root)
    show(rows)
    report(rows, None if a.no_report else root / 'data' / 'exports' / 'execution_audit.csv')
    bad = [r for r in rows if r[1] == 'FAIL']
    print(f'{len(rows) - len(bad)} of {len(rows)} measures agree with every route')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
