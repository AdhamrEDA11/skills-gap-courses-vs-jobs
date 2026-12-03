"""Compares the exports and the site pages of two checkouts that ran the pipeline on the same raw store.
Usage: python pipeline/compare_runs.py BASELINE_DIR BRANCH_DIR. Prints aggregate differences only: for the job-level tables
(stg_job, fact_job_skill, fact_daily_snapshot) it prints counts, never rows, because those rows are not public."""
import csv, sys, hashlib
from pathlib import Path
A, B = Path(sys.argv[1]), Path(sys.argv[2])
JOB_LEVEL = {'stg_job.csv', 'fact_job_skill.csv', 'fact_daily_snapshot.csv'}


def rows(p):
    with open(p, newline='', encoding='utf-8') as f:
        r = list(csv.reader(f))
    return r[0], r[1:]


def num(x):
    try:
        return float(x)
    except Exception:
        return None


bad = 0
for pa in sorted((A / 'data' / 'exports').glob('*.csv')):
    pb = B / 'data' / 'exports' / pa.name
    if not pb.exists():
        print(f'MISSING in branch: {pa.name}'); bad += 1; continue
    ha, ra = rows(pa); hb, rb = rows(pb)
    if ha != hb:
        print(f'{pa.name}: COLUMNS DIFFER {ha} vs {hb}'); bad += 1; continue
    sa, sb = sorted(map(tuple, ra)), sorted(map(tuple, rb))
    same_set, same_order = sa == sb, ra == rb
    if same_set:
        print(f'{pa.name}: identical rows ({len(ra)}); row order {"same" if same_order else "differs"}')
        continue
    bad += 1
    ca, cb = set(sa), set(sb)
    only_a, only_b = [r for r in sa if r not in cb], [r for r in sb if r not in ca]
    print(f'{pa.name}: DIFFERENT rows {len(ra)} vs {len(rb)}; only in baseline {len(only_a)}, only in branch {len(only_b)}')
    if pa.name in JOB_LEVEL:
        cols = [i for i in range(len(ha)) if sorted(r[i] for r in ra) != sorted(r[i] for r in rb)]
        print('   columns whose value multiset differs:', [ha[i] for i in cols])
        continue
    for r in only_a[:6]: print('   baseline:', r)
    for r in only_b[:6]: print('   branch  :', r)
    # same key, numeric difference only
    if len(only_a) == len(only_b):
        mx = 0
        for x, y in zip(only_a, only_b):
            for u, v in zip(x, y):
                nu, nv = num(u), num(v)
                if nu is not None and nv is not None and u != v: mx = max(mx, abs(nu - nv))
        print('   largest numeric difference between the unmatched rows (paired in sort order):', mx)
for pa in sorted((A / 'site').glob('*.html')) + sorted((A / 'docs' / 'reference').glob('*.md')) + sorted((A / 'docs' / 'phases').glob('*.md')):
    pb = B / pa.relative_to(A)
    if not pb.exists():
        print(f'MISSING in branch: {pa.relative_to(A)}'); bad += 1; continue
    a, b = pa.read_bytes(), pb.read_bytes()
    if a == b:
        print(f'{pa.relative_to(A)}: identical')
    else:
        bad += 1
        la, lb = a.decode('utf-8', 'replace').splitlines(), b.decode('utf-8', 'replace').splitlines()
        d = [i for i in range(min(len(la), len(lb))) if la[i] != lb[i]]
        print(f'{pa.relative_to(A)}: DIFFERENT, {len(d)} changed lines of {len(la)} vs {len(lb)}')
        for i in d[:3]:
            x, y = la[i], lb[i]
            k = next((j for j in range(min(len(x), len(y))) if x[j] != y[j]), min(len(x), len(y)))
            print(f'   line {i + 1}, first difference at character {k}')
            print('   baseline: ...' + x[max(0, k - 150):k + 250])
            print('   branch  : ...' + y[max(0, k - 150):k + 250])
print('RESULT:', 'identical' if not bad else f'{bad} files differ')
