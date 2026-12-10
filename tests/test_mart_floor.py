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
