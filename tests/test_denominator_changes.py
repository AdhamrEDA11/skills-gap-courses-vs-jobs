"""A day's stated change must compare that day with the newest run before it, and with nothing else.

On 11 December 2026 the health page's change table filed the 10 December comparison under 11 December: the row dated
2026-12-11 said "the table goes from 19 rows to about 83 and covers 109 of the 162 required skills instead of 45", which
are the 9 December to 10 December numbers, while the same day's Paths page said 70 steps and 91 skills. Two pages, one
day, different numbers, and a reader with no way to tell which to believe.

The reasons live in reference/denominator_changes.csv, keyed by run date, and the table prints them against that date.
So the numbers a reason quotes have to be that date's, measured against the newest run before it. This checks every
reason that quotes the path table against the history the run keeps.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

history = list(csv.DictReader(open(ROOT / 'data' / 'history' / 'fact_family_path.csv', encoding='utf-8')))
assert history, 'the path history is empty, so no reason can be checked'

by_day = {}
for row in history:
    by_day.setdefault(row['run_date'], []).append(row)
days = sorted(by_day)


def rows_of(day):
    return len(by_day[day])


def pairs_of(day):
    return sum(len([s for s in (r['new_skills'] or '').split(', ') if s]) for r in by_day[day])


def required_of(day):
    fams = {r['role_family'] for r in by_day[day]}
    return sum(max(int(r['required'] or 0) for r in by_day[day] if r['role_family'] == f) for f in fams)


FALL = re.compile(r'from (\d+) rows to (?:about )?(\d+) rows?')
COVER = re.compile(r'covers (\d+) of the (\d+) required skills instead of (\d+)')

reasons = list(csv.DictReader(open(ROOT / 'reference' / 'denominator_changes.csv', encoding='utf-8')))
assert reasons, 'no change reasons to check'

problems = []
checked = 0
for entry in reasons:
    day, text = entry['run_date'], entry.get('reason') or ''
    if day not in by_day:
        # the history keeps a window of recent run dates, so an older reason has nothing left to be checked against
        if day > days[-1]:
            problems.append(f'{day}: a reason is recorded for a day the path history does not hold')
        continue
    earlier = [d for d in days if d < day]
    previous = earlier[-1] if earlier else None
    fall, cover = FALL.search(text), COVER.search(text)
    if fall:
        checked += 1
        was, now = int(fall.group(1)), int(fall.group(2))
        if previous is None:
            problems.append(f'{day}: the reason quotes a change from {was} rows but no run comes before it')
        else:
            if now != rows_of(day):
                problems.append(f'{day}: the reason says the table is now {now} rows, the history holds '
                                f'{rows_of(day)} for that day')
            if was != rows_of(previous):
                problems.append(f'{day}: the reason says it was {was} rows, {previous} holds {rows_of(previous)} - the '
                                'comparison is against the wrong run')
    if cover:
        checked += 1
        now_cov, required, was_cov = (int(g) for g in cover.groups())
        if now_cov != pairs_of(day):
            problems.append(f'{day}: the reason says {now_cov} skills are covered, the history gives {pairs_of(day)}')
        if required != required_of(day):
            problems.append(f'{day}: the reason says {required} required skills, the history gives {required_of(day)}')
        if previous and was_cov != pairs_of(previous):
            problems.append(f'{day}: the reason says {was_cov} were covered before, {previous} holds '
                            f'{pairs_of(previous)}')

assert not problems, 'a change reason does not match the run it is filed under: ' + '; '.join(problems)
assert checked >= 2, f'no reason quoting the path table was checked ({checked}), so this test proves nothing'
print(f'ok: {checked} change reasons quote the numbers of the day they are filed under, against the run before it')
