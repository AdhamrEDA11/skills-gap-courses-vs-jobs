"""Published Courses Teaching Nothing runs only where the run's course export is in the tree, and says so when it is not.

COUNTROWS(stg_course) is the model's own table and data/history does not hold it, so this measure is the one in the
model whose input is the run's export. The honest outcomes are two: a number checked both ways, or a line that says it
did not run and why. What must never happen is a pass that came from reading nothing.

Run: python tests/test_measure_audit_courses.py
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_audit as M

d = Path(tempfile.mkdtemp())
(d / 'history').mkdir()
(d / 'published').mkdir()
DAY = '2026-12-15'

# five catalogue courses, three of them with published metadata, two of those teaching a skill
(d / 'stg_course.csv').write_text('course_key,title\n' + ''.join(f'c{i},Course {i}\n' for i in range(5)),
                                  encoding='utf-8')
(d / 'published' / 'dim_course.csv').write_text(
    'course_key,metadata_published\nc0,1\nc1,1\nc2,1\nc3,0\nc4,0\n', encoding='utf-8')
(d / 'history' / 'fact_course_skill.csv').write_text(
    f'run_date,course_key,skill_id\n{DAY},c0,1\n{DAY},c1,2\n2026-12-14,c2,3\n', encoding='utf-8')
(d / 'published_run.json').write_text(json.dumps({'run_id': '1', 'run_date': DAY}), encoding='utf-8')

ran, dax, query, note = M.courses_teaching_nothing(export=str(d / 'stg_course.csv'), record=str(d / 'published_run.json'),
                                                   hist_dir=str(d / 'history') + '/',
                                                   published_dir=str(d / 'published') + '/', asof=DAY)
assert ran, note
# 5 catalogue courses, 2 of them teaching a published skill: 3 teach nothing, both routes
assert (dax, query) == (3, 3), (dax, query, note)
assert 'catalogue' in note, note

# an export from another run is not this day's data, and the check says which day it is instead of guessing
(d / 'published_run.json').write_text(json.dumps({'run_id': '9', 'run_date': '2026-12-14'}), encoding='utf-8')
ran, dax, query, note = M.courses_teaching_nothing(export=str(d / 'stg_course.csv'),
                                                   record=str(d / 'published_run.json'),
                                                   hist_dir=str(d / 'history') + '/',
                                                   published_dir=str(d / 'published') + '/', asof=DAY)
assert not ran and dax is None and query is None, (ran, dax, query)
assert 'not run' in note and '2026-12-14' in note and DAY in note, note

# no export at all: not run, and the reason names the file it looked for
ran, _, _, note = M.courses_teaching_nothing(export=str(d / 'missing.csv'), record=str(d / 'published_run.json'),
                                             hist_dir=str(d / 'history') + '/',
                                             published_dir=str(d / 'published') + '/', asof=DAY)
assert not ran and 'no course export' in note, note

# run7 answers one of two honest ways, and the test holds whichever this tree produces rather than assuming the tree:
# no export for the day means NOT RUN and an empty row list (a recount cannot see it), and an export that is this run's
# means a checked row whose two routes agree. On 19 December 2026 the tree gained the run's own exports and this test
# failed while the audit was right - it had pinned the checkout, not the property.
import contextlib
import io
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rows = M.run7()
printed = buf.getvalue()
if rows:
    name, dax, query, ok, note = rows[0]
    assert name == 'Published Courses Teaching Nothing', rows
    assert ok and dax == query and 'catalogue' in note, rows
    # run7 prints its batch summary line before the row, so the PASS is found in the text rather than at its start: this
    # branch asserted startswith('PASS') and could not pass on any tree that held the run's export, which is how it
    # stayed green in CI - the daily run reaches this test before publish, so it took the NOT RUN branch there.
    assert 'PASS | Published Courses Teaching Nothing' in printed, printed
else:
    assert printed.startswith('NOT RUN'), printed
assert 'Published Courses Teaching Nothing' in printed, printed

print('ok: the course-export measure reports a checked number or a plain not-run, never a silent pass')
