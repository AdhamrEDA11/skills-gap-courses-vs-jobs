"""Compare unfiltered job shares on adjacent stored runs without changing any gate."""
import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOVE_PP = 2.0


def compare(rows, dates, day):
    """Return percentages based on the counts, including Other / unclassified."""
    days = sorted({d for d in dates if d <= day})
    if len(days) < 2 or days[-1] != day:
        raise ValueError('two stored runs ending on the requested day are required')
    before, after = days[-2:]
    totals = {before: {}, after: {}}
    for row in rows:
        current = totals.get(row['run_date'])
        if current is None:
            continue
        name = row['role_family'].strip()
        count = int(row['jobs_unfiltered_feed'])
        if not name or name in current or count < 0:
            raise ValueError('missing, duplicate or invalid family row')
        current[name] = count
    for counts in totals.values():
        total = sum(counts.values())
        if not total:
            raise ValueError('missing family data or empty unfiltered feed')
        for name in counts:
            counts[name] = 100 * counts[name] / total
    names = set(totals[before]) | set(totals[after])
    return before, after, {k: (totals[before].get(k), totals[after].get(k)) for k in sorted(names)}


def report(rows, dates, day):
    try:
        before, after, shares = compare(rows, dates, day)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return f'Family coverage unavailable for {day} ({exc}).'
    lines = ['### Family share of unfiltered postings', '',
             f'| Family | {before} | {after} | Change |', '|---|---:|---:|---:|']
    for name, (old, new) in shares.items():
        if old is None or new is None:
            lines.append(f'| {name} | unavailable | unavailable | unavailable |')
            continue
        delta = new - old
        marker = ' **review**' if abs(delta) >= MOVE_PP else ''
        lines.append(f'| {name} | {old:.2f}% | {new:.2f}% | {delta:+.2f} pp{marker} |')
    return '\n'.join(lines)


def main():
    history = ROOT / 'data' / 'history'
    try:
        with (history / 'pipeline_run.csv').open(encoding='utf-8-sig', newline='') as runs, \
                (history / 'mart_family_summary.csv').open(encoding='utf-8-sig', newline='') as rows:
            summary = report(csv.DictReader(rows), [r['run_date'] for r in csv.DictReader(runs)],
                             os.environ['RUN_DATE'])
    except (OSError, csv.Error, KeyError, ValueError) as exc:
        summary = f'Family coverage unavailable ({exc}).'
    print(summary)
    for line in summary.splitlines():
        if 'unavailable' in line or '**review**' in line:
            print(f'::warning::Family coverage {line}')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
            print(summary, file=out)


if __name__ == '__main__':
    main()
