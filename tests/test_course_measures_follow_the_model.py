"""The course measures must answer the model's question, not the publish switch's.

[Free Courses] in the model is ROUND(SUMX(mart_course_provider, courses * free_share), 0) and [Free Share] divides it by
[Courses], the whole market. measure_values computed it from stg_course instead, whose per-course rows are the publish
switch's providers only, so the numerator was a filtered set over a market denominator. On this catalogue the exports
route happened to land on the same 96.9%, which is exactly why it survived; on a stored day it could not answer at all.

This holds both measures to the model's own definition on the route that ships (the run's exports) and on a stored day the
archive has rebuilt, and it pins the figure the documents print so a change to either shows up here.

Run: python tests/test_course_measures_follow_the_model.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import pandas as pd  # noqa: E402
import measure_values as MV  # noqa: E402
import publish  # noqa: E402


def by_the_model(mp):
    """[Free Courses], [Courses] and [Catalogs Collected] straight from the mart, as the DAX defines them."""
    courses = int(mp.courses.sum())
    free = int(round(float((mp.courses * mp.free_share).sum())))
    return free, courses, int(mp.source.nunique())


def the_exports_route_answers_the_model():
    """Derived from this run's own exports by the code that ships, not read from a published copy of another day."""
    ev = MV.from_exports()
    run_day = ev.days[-1]
    free, courses, catalogs = by_the_model(pd.DataFrame(publish.course_aggregates(MV.EX, run_day)['mart_course_provider']))
    assert ev.free_courses() == free, (ev.free_courses(), free)
    assert ev.courses() == courses, (ev.courses(), courses)
    assert ev.catalogs_collected() == catalogs, (ev.catalogs_collected(), catalogs)
    assert round(ev.free_share(), 3) == 0.969, f'the free share the documents print moved: {ev.free_share()}'
    assert ev.catalogs_collected() == 4, ev.catalogs_collected()
    print(f'ok exports: {free:,} free of {courses:,} courses, {ev.free_share():.4f} free share, {catalogs} catalogues')


def a_stored_day_answers_the_same_way():
    """The day the archive rebuilt, read from its own mart rather than from the newest day's copy."""
    day = '2026-12-16'
    sel = MV.select(day)
    free, courses, catalogs = by_the_model(sel.table('mart_course_provider'))
    assert (free, courses, catalogs) == (7795, 8041, 4), (free, courses, catalogs)
    assert sel.free_courses() == free and sel.catalogs_collected() == catalogs, (sel.free_courses(), sel.catalogs_collected())
    assert round(sel.free_share(), 4) == round(free / courses, 4), (sel.free_share(), free / courses)
    print(f'ok {day}: {free:,} free of {courses:,}, {sel.free_share():.4f} free share, {catalogs} catalogues')


def a_day_without_a_rebuild_refuses_rather_than_substitutes():
    """A day the archive does not cover must not borrow the newest day's catalogue."""
    try:
        MV.select('2026-12-08').catalogs_collected()
    except MV.NotStored as refused:
        assert 'rebuilt' in str(refused), refused
        print('ok a day with no rebuild refuses instead of borrowing the newest day')
        return
    raise AssertionError('a stored day without a rebuild answered from another day')


def main():
    for test in (the_exports_route_answers_the_model, a_stored_day_answers_the_same_way,
                 a_day_without_a_rebuild_refuses_rather_than_substitutes):
        test()
    print('3 tests passed')


if __name__ == '__main__':
    main()
