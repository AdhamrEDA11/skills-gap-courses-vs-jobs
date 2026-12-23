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
sys.path.insert(0, str(ROOT / 'pipeline'))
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
check('the Date table reads the index\'s first day',
      'MIN ( course_day[run_date] )' in (ROOT / 'dashboard' / 'date-table.dax').read_text(encoding='utf-8'),
      'the DAX does not read course_day')
check('the published set points the model at the index', 'course_day' in (ROOT / 'pipeline' / 'publish.py').read_text(encoding='utf-8'),
      'publish.py does not point at data/history/course_day.csv')

first = PR._first_selectable_day()
import json
from history_tables import KEEP_DAYS_HEAVY
import build_bim
date_code = (ROOT / 'dashboard/date-table.dax').read_text(encoding='utf-8')
model = json.loads((ROOT / 'dashboard/model.bim').read_text(encoding='utf-8'))['model']
tables = {t['name']: t for t in model['tables']}
relations = {r['fromTable'] for r in model['relationships'] if r['toTable'] == 'Date'}
expected = set(days[-KEEP_DAYS_HEAVY:])
for _, _, name, key, _ in model_rels.CALC_RELS:
    assert name in relations and f'DISTINCT ( {name}[run_date] )' in date_code, name
    if name in model_rels.ARCHIVE_TABLES:
        source = tables[name]['partitions'][0]['source']['expression']
        fields = [c['sourceColumn'] for c in tables[name]['columns'] if c.get('sourceColumn') not in (None, 'run_date')]
        assert source == build_bim.archive_source(name, fields), name
    else:
        with (ROOT / 'data/history' / f'{name}.csv').open(newline='', encoding='utf-8') as fh:
            expected.intersection_update({r[key] for r in csv.DictReader(fh)})
assert expected and sorted(expected) == AW.selectable_days(ROOT)
assert '"Is Available", [Date] IN Available' in date_code
assert 'INTERSECT' in date_code and 'Is Available' in next(
    m['expression'] for m in tables['Measures']['measures'] if m['name'] == 'Run Date')
check('the first and last selectable dates are shared by every table',
      first == min(expected) and PR._last_stored_day() == max(expected), f'starts {first}')
# Interior gaps, late refresh and rolling retention are independent failure modes.
assert AW.intersect_days([[1, 2, 3], [1, 3]]) == [1, 3]
assert AW.intersect_days([[1, 2, 3], [1, 2]]) == [1, 2]
assert AW.intersect_days([[1, 2, 3], [2, 3, 4]]) == [2, 3]
assert AW.intersect_days([[1, 2], []]) == []
for day in sorted(expected):
    sel = MV.select(day)
    folder = ROOT / 'data/history/course' / day
    with (folder / 'stg_course_published.csv').open(newline='', encoding='utf-8') as fh:
        paid = {r['course_key'] for r in csv.DictReader(fh) if r['is_free'] == '0'}
    total = next(int(r['courses']) for r in rows if r['run_date'] == day)
    assert total == sel.courses() == int(sel.table('mart_course_provider').courses.sum()), day
    assert total - len(paid) == sel.free_courses(), day
    assert len(sel.fcs) and sel.market_jobs() > 0, day
    counts = sel.fcs.groupby('skill_id').course_key.nunique()
    assert (sel.sg.skill_id.map(counts).fillna(0) == sel.sg.courses).all(), day
    assert (sel.sg.denominator_courses == total).all(), day
    assert (sel.sg.denominator_jobs == sel.market_jobs()).all(), day
    for page in (1, 4):
        result = PR.read(page, sel)
        assert result and all('no rebuild' not in str(v) for _, v, _ in result), (day, page)
print(f'PASS | checked {len(expected)} shared snapshot dates against the archive')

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

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall Date-table start checks passed')
