"""A table that publishes a fraction of its usual rows must stop the run (pipeline/mart_floor.py).

fact_family_path.csv held 19 rows on 10 December 2026 against 40, 41 and 42 on the three days before it, and every gate
passed. This proves the floor reads a table's own history, blocks under 60% of the median, flags between 60% and 80%
without blocking, and judges nothing until it has three earlier days.
"""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import mart_floor as MF


def table(root, name, rows_per_day):
    with open(Path(root) / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'id'])
        for day, n in rows_per_day.items():
            for i in range(n):
                w.writerow([day, f'{day}-{i}'])


root = Path(tempfile.mkdtemp())
days = ['2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']
table(root, 'healthy', dict(zip(days, [40, 41, 42, 40, 39])))     # 97% of the median
table(root, 'half', dict(zip(days, [40, 41, 42, 40, 20])))        # 49% of the median
table(root, 'low', dict(zip(days, [40, 41, 42, 40, 30])))         # 73% of the median
table(root, 'young', {'2026-12-10': 1, '2026-12-09': 50})         # one earlier day: not judged

rows = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-10', root)}
assert rows['healthy'][3] == 'ok', rows
assert rows['half'][3] == 'blocking', rows
assert rows['low'][3] == 'advisory', rows
assert 'young' not in rows, f'a table with fewer than {MF.H.FLOOR_MIN_DAYS} earlier days is not judged: {rows}'

# the same table on its own history is fine: the floor is relative, not absolute
rows = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-09', root)}
assert all(v[3] != 'blocking' for v in rows.values()), rows

# the run's own history files today, judged: fact_family_path is the table that exposed this
today = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-10', ROOT / 'data' / 'history')}
assert today, 'the committed history has no table with a run_date to judge'
print(f'ok: under {MF.BLOCK:.0%} of a table\'s own median blocks, {MF.BLOCK:.0%}-{MF.ADVISORY:.0%} is advisory, '
      f'a young table is not judged, and the committed history judges {len(today)} tables '
      f'({", ".join(sorted(t for t, v in today.items() if v[3] == "blocking")) or "none"} below the floor today)')

# --- the structural checks: they must run inside a coverage-change grace window, and each one must bite ------------
def fixture(rows, families=('Data & AI', 'Finance & Accounting'), dim=('c:1', 'c:2'), pub=('c:1', 'c:2')):
    """A tiny tree: the path table, the family summary, and the two published catalogue files."""
    root = Path(tempfile.mkdtemp())
    for d in ('data/history', 'data/published'):
        (root / d).mkdir(parents=True)
    cols = ['run_date', 'role_family', 'step', 'course_key', 'title', 'provider', 'level', 'level_raw', 'hours',
            'new_skills', 'covered_after', 'required', 'source_url']
    with open(root / 'data/history/fact_family_path.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, '') for c in cols})
    with open(root / 'data/history/mart_family_summary.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['run_date', 'role_family', 'jobs_all_sources'])
        for fam in families:
            w.writerow(['2026-12-10', fam, 500])
        w.writerow(['2026-12-10', 'Other / unclassified', 900])
    with open(root / 'data/published/dim_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key'])
        for k in dim:
            w.writerow([k])
    with open(root / 'data/published/stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key', 'source'])
        for k in pub:
            w.writerow([k, k.split(':')[0].replace('c', 'mit_ocw')])
    return root


GOOD = [
    {'role_family': 'Data & AI', 'step': 1, 'course_key': 'c:1', 'required': 6},
    {'role_family': 'Data & AI', 'step': 2, 'course_key': 'c:2', 'required': 6},
    {'role_family': 'Finance & Accounting', 'step': 1, 'course_key': 'c:1', 'required': 4},
]
for r in GOOD:
    r['run_date'] = '2026-12-10'

base = fixture(GOOD)
checks = {c: (ok, d) for c, ok, d in MF.structure(base)}
assert all(ok for ok, _ in checks.values()), checks
assert len(checks) == 5, checks

# a structural fault is reported even when the row-count floor would be in its grace window
broken = [
    dict(GOOD[0], course_key='c:missing'),                       # a course that does not resolve
    dict(GOOD[1], step=1),                                       # a duplicate family-step
]
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(broken))}
assert not checks['every course reference resolves'][0], checks
assert not checks['no duplicate family-step rows'][0], checks
assert not checks['expected family coverage present'][0], checks

checks = {c: (ok, d) for c, ok, d in MF.structure(fixture([]))}
assert not checks['non-empty'][0], checks

# a path longer than its own rule allows: three steps for a 4-skill target, where each step must add two
long = [dict(GOOD[2], step=n) for n in (1, 2, 3)] + GOOD[:2]
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(long))}
assert not checks['no family exceeding the step limit'][0], checks

# and the committed table passes every structural check today
today = {c: (ok, d) for c, ok, d in MF.structure(ROOT)}
assert all(ok for ok, _ in today.values()), today

print('ok: the five structural checks pass on the committed table and each one fails when it should: '
      + ', '.join(f'{c} {d.split(":")[0]}' for c, (ok, d) in today.items()))
