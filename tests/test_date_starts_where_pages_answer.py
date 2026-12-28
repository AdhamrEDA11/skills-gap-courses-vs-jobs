"""The Date table starts on the first day every page can answer, and the model says which day that is.

Before 18 December 2026 the slicer started on 5 December while pages 1 and 4 could only be read from the 10th, because the
course tables are rebuilt per day from the run's own raw snapshot and the snapshot starts on the 10th. Five selectable days
returned nothing on those two pages. The fix is not a typed date: the rebuild writes a day index, the model relates it to
Date, and the Date table's own rule - the newest first day among the tables it relates - moves the start to the first
rebuilt day by itself. This holds the three halves together: the index, the model's rule, and the pages.

Run: python tests/test_date_starts_where_pages_answer.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import archive_window as AW  # noqa: E402
import measure_values as MV  # noqa: E402
import model_rels  # noqa: E402
import page_reads as PR  # noqa: E402

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    shown = str(detail)
    print(f'PASS | {name}' + (f' | {shown}' if shown.startswith('starts') else ''))


readable = AW.readable_days(ROOT)
check('the archive holds at least one rebuilt day', bool(readable), 'no rebuilt day in data/history/course')

index_path = ROOT / 'data' / 'history' / 'course_day.csv'
check('the day index is committed beside the history', index_path.exists(), str(index_path))
with open(index_path, newline='', encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
days = [r['run_date'] for r in rows]
check('the index lists exactly the days the archive rebuilt', days == readable, f'{days} against {readable}')
check('the index starts on the first rebuilt day', days[:1] == readable[:1], f'starts {days[:1]}')
check('the index carries the day\'s catalogue size, not an empty marker',
      all(r.get('courses', '').isdigit() for r in rows), [r.get('courses') for r in rows[:3]])

check('the model relates the day index to Date', 'course_day' in model_rels.HISTORY_TABLES, model_rels.HISTORY_TABLES)
import powerbi_star as star
check('dim_date includes the course index', star.TARGET['course_day'] == 'dim_date', star.INPUTS['dim_date'])
check('the published set points the model at the index', 'course_day' in (ROOT / 'pipeline' / 'warehouse/publish.py').read_text(encoding='utf-8'),
      'publish.py does not point at data/history/course_day.csv')

first = PR._first_selectable_day()
# The archive outlives the rolling detail tables. Reproduce the DAX boundary
# independently from the CSVs and require every related table to answer.
tables = {t for t in star.TARGET if (index_path.parent / (t + '.csv')).exists()}
check('the published calendar covers all date inputs',
      tables == set(model_rels.HISTORY_TABLES) | {'skill_daily', 'pipeline_run'}, tables)
available = {}
for table in tables:
    with (index_path.parent / (table + '.csv')).open(encoding='utf-8-sig', newline='') as src:
        available[table] = {r['run_date'] for r in csv.DictReader(src)}
common = set(readable).intersection(*available.values())
calendar = list(star.calendar(lambda name: star.read(index_path.parent / (name + '.csv')), tables))
complete = {r['Date'] for r in calendar if r['complete_day']}
check('full coverage matches the archive', complete == common, complete)
check('all available dates are retained', set.union(*available.values()) <= {r['Date'] for r in calendar}, tables)
check('first day is the earliest common day', bool(common) and first == min(common),
      f'starts {first}, archive {readable[0]}, first common {min(common, default=None)}')
check('first day has a rebuilt course snapshot', first in readable, first)

for page in (1, 4):
    got = {name: value for name, value, _ in PR.read(page, MV.select(first))}
    numeric = [v for v in got.values() if not isinstance(v, str)]
    check(f'page {page} answers at the first selectable day', bool(numeric) and not any(
        isinstance(v, str) and 'no rebuild' in v for v in got.values()), got)

# and a day the archive cannot cover is no longer offered at all, rather than being offered and returning nothing
stored = AW.stored_days(ROOT)
before = [d for d in stored if d < readable[0]]
check('the model starts after the days the archive cannot cover', all(d < first for d in before),
      f'{before} against a start of {first}')

# Endpoints cannot detect missing intermediate observations or empty course partitions.
from tempfile import TemporaryDirectory
from history_tables import KEEP_DAYS_HEAVY
from datetime import date, timedelta

with TemporaryDirectory() as tmp:
    hist = Path(tmp) / 'data' / 'history'
    hist.mkdir(parents=True)
    fixture = [(date(2020, 1, 1) + timedelta(days=i)).isoformat() for i in range(KEEP_DAYS_HEAVY + 2)]
    for _, _, table, key, _ in model_rels.CALC_RELS:
        included = [d for d in fixture if table != 'skill_daily' or d != fixture[4]]
        (hist / (table + '.csv')).write_text(key + '\n' + '\n'.join(included), encoding='utf-8')
    for d in fixture:
        folder = hist / 'course' / d
        folder.mkdir(parents=True)
        for tab in AW.PARTITIONS:
            (folder / (tab + '.csv')).write_text('id\n1\n', encoding='utf-8')
    (hist / 'course' / fixture[5] / 'mart_course_hours.csv').write_text('id\n', encoding='utf-8')
    (hist / 'course' / fixture[6] / 'mart_course_level.csv').unlink()
    check('window excludes missing middle, empty and absent inputs',
          AW.selectable_days(tmp) == fixture[2:4] + fixture[7:])

    # A course-only archive upload cannot consume one of the retained report dates.
    expected = AW.selectable_days(tmp)
    extra = (date.fromisoformat(fixture[-1]) + timedelta(days=1)).isoformat()
    with (hist / 'course_day.csv').open('a', encoding='utf-8') as stream:
        stream.write('\n' + extra + '\n')
    folder = hist / 'course' / extra
    folder.mkdir(parents=True)
    for tab in AW.PARTITIONS:
        (folder / (tab + '.csv')).write_text('id\n1\n', encoding='utf-8')
    check('an archive ahead of publication preserves the oldest supported day',
          AW.selectable_days(tmp) == expected, AW.selectable_days(tmp))
    for _, _, table, _, _ in model_rels.CALC_RELS:
        if table != 'course_day':
            with (hist / (table + '.csv')).open('a', encoding='utf-8') as stream:
                stream.write('\n' + extra + '\n')
    check('the window advances when the remaining facts arrive',
          AW.selectable_days(tmp) == expected[1:] + [extra], AW.selectable_days(tmp))

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall Date-table start checks passed')
