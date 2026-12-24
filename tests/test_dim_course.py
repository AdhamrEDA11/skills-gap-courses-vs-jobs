"""dim_course must never drop a course key the history still names, and must say when it would.
Run: python tests/test_dim_course.py"""
import csv, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import dim_course as D


def stg(key, **kw):
    row = {c: '' for c in D.COLS}
    row['course_key'] = key
    row['source'], row['source_id'] = D.split_key(key)
    row['in_current_run'] = 1
    row.update(kw)
    return row


def test_a_course_collected_today_is_seen_only_today():
    rows = D.build([stg('mit_ocw:1', title='A course')], [], {}, {}, '2026-12-06')
    assert len(rows) == 1
    r = rows[0]
    assert (r['title'], r['first_seen_run'], r['last_seen_run'], r['in_current_run']) == ('A course', '2026-12-06', '2026-12-06', 1)


def test_a_course_that_leaves_the_catalogue_keeps_its_row_and_its_window():
    """The 12-02 snapshot had it, the 12-06 snapshot does not: the row stays, closed, with its attributes."""
    prev = D.build([stg('mit_ocw:21208', title='A course', provider='MIT')], [], {}, {}, '2026-12-02')
    rows = D.build([stg('mit_ocw:2', title='Other')], prev, {}, {}, '2026-12-06')
    gone = [r for r in rows if r['course_key'] == 'mit_ocw:21208'][0]
    assert (gone['title'], gone['provider']) == ('A course', 'MIT'), 'the description of a closed row was lost'
    assert (gone['first_seen_run'], gone['last_seen_run'], gone['in_current_run']) == ('2026-12-02', '2026-12-02', 0)


def test_a_course_that_returns_keeps_its_first_seen_run():
    prev = D.build([stg('mit_ocw:1')], [], {}, {}, '2026-12-02')
    prev = D.build([], prev, {}, {}, '2026-12-03')                     # absent that day
    rows = D.build([stg('mit_ocw:1', title='Back')], prev, {}, {}, '2026-12-04')
    r = rows[0]
    assert (r['first_seen_run'], r['last_seen_run'], r['in_current_run'], r['title']) == ('2026-12-02', '2026-12-04', 1, 'Back')


def test_a_key_the_history_names_is_seeded_with_its_own_window():
    """A course no snapshot has ever had in this file still gets a row, dated by the history, described by its last path row."""
    hist = {'mit_ocw:21208': ('2026-12-02', '2026-12-04')}
    attrs = {'mit_ocw:21208': {'title': 'Old course', 'provider': 'MIT OpenCourseWare', 'level': 'Advanced',
                               'level_raw': 'graduate', 'source_url': 'https://ocw.mit.edu/x'}}
    rows = D.build([stg('mit_ocw:2', source_name='MIT OpenCourseWare')], [], hist, attrs, '2026-12-06')
    seeded = [r for r in rows if r['course_key'] == 'mit_ocw:21208'][0]
    assert (seeded['first_seen_run'], seeded['last_seen_run'], seeded['in_current_run']) == ('2026-12-02', '2026-12-04', 0)
    assert (seeded['title'], seeded['provider'], seeded['source_name']) == ('Old course', 'MIT OpenCourseWare', 'MIT OpenCourseWare')
    assert seeded['is_free'] == '', 'a column the history never carried must stay blank, not be guessed'


def test_rerunning_the_same_day_changes_nothing():
    once = D.build([stg('mit_ocw:1', title='A')], [], {}, {}, '2026-12-06')
    twice = D.build([stg('mit_ocw:1', title='A')], once, {}, {}, '2026-12-06')
    assert once == twice


def test_problems_names_a_retained_key_the_dimension_lost():
    hist = {'mit_ocw:21208': ('2026-12-02', '2026-12-04')}
    rows = D.build([stg('mit_ocw:2')], [], {}, {}, '2026-12-06')
    bad = D.problems(rows, [stg('mit_ocw:2')], hist)
    assert bad and 'retained history key' in bad[0], bad
    assert D.problems(D.build([stg('mit_ocw:2')], [], hist, {}, '2026-12-06'), [stg('mit_ocw:2')], hist) == []


def test_a_backwards_window_is_reported():
    rows = [dict(stg('mit_ocw:1'), first_seen_run='2026-12-06', last_seen_run='2026-12-02')]
    assert any('first_seen_run is after' in b for b in D.problems(rows, [], {}))


def test_main_writes_the_file_and_checks_it_against_the_history():
    d = Path(tempfile.mkdtemp())
    (d / 'data' / 'exports').mkdir(parents=True)
    (d / 'data' / 'history').mkdir(parents=True)
    with open(d / 'data' / 'exports' / 'stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(D.COLS) + ['collected_at'])
        w.writeheader(); w.writerow(dict(stg('mit_ocw:2', title='Today'), collected_at='2026-12-06'))
    with open(d / 'data' / 'history' / 'fact_course_skill.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['run_date', 'course_key', 'skill_id']); w.writerow(['2026-12-02', 'mit_ocw:21208', 3])
    old = D.ROOT, D.EXPORTS, D.DIM
    D.ROOT, D.EXPORTS, D.DIM = d, d / 'data' / 'exports', d / 'data' / 'exports' / 'dim_course.csv'
    try:
        assert D.main([]) == 0
        rows = D.read(D.DIM)
        assert [r['course_key'] for r in rows] == ['mit_ocw:2', 'mit_ocw:21208'], rows
        assert D.main(['--check']) == 0
        D.write([r for r in rows if r['course_key'] != 'mit_ocw:21208'])
        assert D.main(['--check']) == 1, 'a check that lost a retained key must fail'
    finally:
        D.ROOT, D.EXPORTS, D.DIM = old


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v(); print('ok', k)
