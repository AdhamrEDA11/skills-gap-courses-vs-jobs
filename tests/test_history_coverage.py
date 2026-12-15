"""The coverage section of docs/Page1-Numbers.md is read from the stored days, and a stale copy fails.

A reader who selects a date the model cannot answer has no way to tell a gap in the sources from a fault: the Date
table starts on the first day every table it relates has a row, so a table first loaded after that day is blank on the
earlier dates, and a table that reaches back before it holds days the slicer cannot reach. The section names both, and
`--check` fails when the committed section and data/history disagree, so it cannot go stale the way a typed sentence
would.

Run: python tests/test_history_coverage.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import history_coverage as HC


d = Path(tempfile.mkdtemp())
hist = d / 'history'
hist.mkdir()


def table(name, days):
    (hist / f'{name}.csv').write_text('run_date,value\n' + ''.join(f'{x},1\n' for x in days), encoding='utf-8')


table('skill_daily', ['2026-12-02', '2026-12-03', '2026-12-04'])
table('mart_job_mix', ['2026-12-03', '2026-12-04'])
table('board_volume', ['2026-12-10'])
# the tables that decide where the Date table starts, as the fixture has them: the real list is the sixteen the model
# relates, and every one of them has to be present or date_start refuses to name a start
HC.DATE_TABLES = ['skill_daily', 'mart_job_mix']

days = HC.first_days(hist)
assert days['skill_daily'] == ('2026-12-02', '2026-12-04', 3), days
assert days['board_volume'] == ('2026-12-10', '2026-12-10', 1), days
assert HC.date_start(days) == '2026-12-03', HC.date_start(days)

text = '\n'.join(HC.section(days, hist))
assert 'starts on **2026-12-03**' in text, text
# the table that starts after the slicer is named with its own first day, because that is the day it goes blank
assert '`board_volume` from 2026-12-10' in text, text
# and the table that reaches back before the slicer is named too: its earlier days are stored but unreachable
assert 'hold days from **2026-12-02**' in text and '`skill_daily`' in text, text
# every table has a row, in first-day order, with the count of days stored
rows = [ln for ln in text.split('\n') if ln.startswith('| `')]
assert rows[0].startswith('| `skill_daily` | 2026-12-02 | 2026-12-04 | 3 |'), rows[0]
assert rows[1].startswith('| `mart_job_mix` | 2026-12-03 | 2026-12-04 | 2 |'), rows[1]
assert rows[2].startswith('| `board_volume` | 2026-12-10 | 2026-12-10 | 1 |'), rows[2]

# a stored day that arrives later is in the section the next time it is written: nothing here is typed
table('skill_daily', ['2026-11-30', '2026-12-02', '2026-12-03', '2026-12-04'])
later = '\n'.join(HC.section(hist=hist))
assert 'hold days from **2026-11-30**' in later, later
assert 'from **2026-12-02**' not in later, later

# --check: the committed section must be the one the stored days produce
doc = d / 'Page1-Numbers.md'
doc.write_text('# Page 1\n\n## 3. Cross-checks\n\n| a | b |\n\n' + '\n'.join(HC.section(hist=hist)) + '\n', encoding='utf-8')
assert HC.check(doc, hist) == '', HC.check(doc, hist)

stale = d / 'stale.md'
stale.write_text(doc.read_text(encoding='utf-8').replace('| `board_volume` | 2026-12-10 |',
                                                          '| `board_volume` | 2026-12-09 |'), encoding='utf-8')
problem = HC.check(stale, hist)
assert problem, 'a section naming the wrong first day passed the check'
assert 'does not match the stored days' in problem, problem

missing = d / 'missing.md'
missing.write_text('# Page 1\n\n## 3. Cross-checks\n', encoding='utf-8')
assert 'has no section' in HC.check(missing, hist), HC.check(missing, hist)

# a table the fixture does not have is not guessed at: with a Date table it relates missing, no start is claimed
HC.DATE_TABLES = ['skill_daily', 'mart_job_mix', 'mart_country_summary']
assert HC.date_start(HC.first_days(hist)) == '', 'a start was named while a related table had no stored day'
assert 'has no stored day' in '\n'.join(HC.section(hist=hist))

print('ok: the coverage section is read from the stored days, and a stale or missing one fails')
