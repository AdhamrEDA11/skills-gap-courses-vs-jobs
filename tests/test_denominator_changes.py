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

# placement, as well as numbers: a reason that describes the path table belongs to the path table, and the posting
# column keeps a posting reason or nothing. On 11 December 2026 the 12-11 row carried a path-builder sentence under a
# -0% posting change, explaining the wrong quantity for its column.
PATH_WORDS = re.compile(r'path builder|path table|step|skill', re.I)
misplaced = []
for entry in reasons:
    quantity = (entry.get('quantity') or 'postings').strip().lower()
    text = entry.get('reason') or ''
    describes_path = bool(re.search(r'path builder|path table', text, re.I) or FALL.search(text)
                        or COVER.search(text))
    if quantity not in ('postings', 'path'):
        misplaced.append(f"{entry['run_date']}: quantity {quantity!r} is neither postings nor path")
    if describes_path and quantity != 'path':
        misplaced.append(f"{entry['run_date']}: a reason that quotes the path table is filed as a {quantity} change, so it "
                         'prints under the posting count and explains the wrong number')
    if quantity == 'path' and not describes_path:
        misplaced.append(f"{entry['run_date']}: filed as a path change but it does not quote the path table")

assert not misplaced, 'a change reason explains the wrong quantity for its column: ' + '; '.join(misplaced)

# and the page honours it: only posting reasons reach the posting column
nb = (ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8')
assert "if (r.get('quantity') or 'postings').strip().lower()=='postings'" in nb, (
    'the health page no longer filters reasons by the quantity they explain, so a path reason can print under the '
    'posting count again')

assert not problems, 'a change reason does not match the run it is filed under: ' + '; '.join(problems)
# and no reason may type the path table's numbers at all. They move inside a single day - the 12-11 reason said 81 rows
# to 70 when it was written at 17:02 and the same commit's history said 69 by 18:22 - so a typed number is stale by
# construction. The numbers are generated on the Paths page from fact_family_path.csv; a reason states the cause.
typed = [f"{e['run_date']}: {m.group(0)!r}" for e in reasons
         for m in (FALL.search(e.get('reason') or ''), COVER.search(e.get('reason') or '')) if m]
assert not typed, ('a change reason types numbers that the run generates, and they go stale inside the same day: '
                   + '; '.join(typed))
print(f'ok: {checked} change reasons quote the numbers of the day they are filed under, against the run before it')
