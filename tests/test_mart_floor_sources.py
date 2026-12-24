"""A table short because a source did not answer is not data loss, and an empty success page still is.

The row-count floor compares a table with its own recent size. On 11 December 2026 three sources returned nothing at all
(MIT OCW HTTP 502, a board HTTP 403, freeCodeCamp rate limited) and arbeitnow was capped, so a table drawn from them
would read as a table that lost most of its rows. A source that answers with an empty page is a different thing: it
delivered, and its rows are missing, so the floor must still stop the run.

This proves both directions, and that the gate judges only the sources that answered.
"""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mart_floor as MF

DAYS = ['2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']


def tree(statuses):
    """A history where 'good' held its size and 'broken' returned nothing today, plus a table with no source column
    that halved."""
    root = Path(tempfile.mkdtemp())
    hist = root / 'data' / 'history'
    hist.mkdir(parents=True)
    with open(hist / 'mart_source_family.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'source', 'id'])
        for day in DAYS:
            for i in range(40):
                w.writerow([day, 'good', f'{day}g{i}'])
            if day != DAYS[-1]:
                for i in range(60):
                    w.writerow([day, 'broken', f'{day}b{i}'])
    with open(hist / 'mart_family_summary.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'id'])
        for day, n in zip(DAYS, [100, 100, 100, 100, 50]):
            for i in range(n):
                w.writerow([day, f'{day}{i}'])
    with open(hist / 'run_daily.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'source', 'kind', 'status', 'requests', 'records_raw', 'records_clean', 'below_floor'])
        for source, status in statuses:
            w.writerow([DAYS[-1], source, 'jobs', status, 5, 40, 40, ''])
    return hist


def verdicts(hist):
    return {t: v for t, n, med, share, v in MF.judge(DAYS[-1], hist)}


errored = verdicts(tree([('good', 'ok'), ('broken', 'error')]))
assert errored['mart_source_family'] == 'ok', errored
assert errored['mart_family_summary'] == 'unattributable', errored

capped = verdicts(tree([('good', 'ok'), ('broken', 'error:capped'), ('other', 'error:github-ratelimit')]))
assert capped['mart_source_family'] == 'ok', capped
assert capped['mart_family_summary'] == 'unattributable', capped

empty = verdicts(tree([('good', 'ok'), ('broken', 'ok')]))
assert empty['mart_source_family'] == 'blocking', empty
assert empty['mart_family_summary'] == 'blocking', empty

drift = verdicts(tree([('good', 'ok'), ('broken', 'schema drift: field renamed')]))
assert drift['mart_source_family'] == 'blocking', drift

print('ok: a source that did not answer is not data loss, an empty success page still is, and only answered sources are judged')
