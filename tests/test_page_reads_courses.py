"""Pages 1 and 4 read a stored day from that day's own tables, and say so when they cannot.

The course tables were snapshots, so these two pages could only be read on the newest day. The archive rebuild gives them
a per-day source, and this holds the reads to three rules: a day the archive covers answers with numbers, a day it does
not cover says why rather than borrowing the newest day, and a range says a catalogue size has no value across several
days instead of printing the newest day's copy.

Run: python tests/test_page_reads_courses.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_values as MV  # noqa: E402
import page_reads as PR  # noqa: E402

COVERED, NOT_COVERED = '2026-12-16', '2026-12-05'


def figures(page, day):
    return {name: value for name, value, _ in PR.read(page, MV.select(day))}


def a_day_the_archive_covers_answers_with_numbers():
    p1 = figures(1, COVERED)
    assert p1['courses in the market'] == 8041, p1
    assert p1['courses with no price'] == 7795, p1
    assert round(p1['free share of the catalogue'], 4) == 0.9694, p1
    assert p1['course catalogues collected'] == 4, p1
    assert isinstance(p1['postings in the market'], (int, float)), p1
    p4 = figures(4, COVERED)
    assert p4['courses stating a length'] == 4518, p4
    assert p4['median length band'] == '2 to 5', p4
    assert p4['per-course rows a reader sees'] == 3270, p4
    assert 0 < p4['beginner share'] < 1, f'beginner share is not a share: {p4["beginner share"]}'
    print(f'ok {COVERED}: page 1 and page 4 answer from that day\'s own tables')


def a_day_the_archive_does_not_cover_says_so():
    p1 = figures(1, NOT_COVERED)
    for figure in ('courses in the market', 'free share of the catalogue', 'course catalogues collected'):
        assert isinstance(p1[figure], str) and p1[figure].startswith('not defined'), (figure, p1[figure])
        assert NOT_COVERED in p1[figure], (figure, p1[figure])
    # and the figures that never needed a course table still answer for that day
    assert isinstance(p1['postings in the market'], (int, float)), p1
    print(f'ok {NOT_COVERED}: a day with no rebuild says why instead of borrowing the newest day')


def a_range_does_not_report_one_day_as_the_range():
    sel = MV.select('2026-12-10', '2026-12-16')
    p1 = {name: value for name, value, _ in PR.read(1, sel)}
    assert isinstance(p1['courses in the market'], str), p1['courses in the market']
    assert 'across several days' in p1['courses in the market'], p1['courses in the market']
    assert isinstance(p1['postings in the market'], (int, float)), p1['postings in the market']
    print('ok a range says a catalogue size has no value across days, and the additive figures still answer')


def main():
    for test in (a_day_the_archive_covers_answers_with_numbers, a_day_the_archive_does_not_cover_says_so,
                 a_range_does_not_report_one_day_as_the_range):
        test()
    print('3 tests passed')


if __name__ == '__main__':
    main()
