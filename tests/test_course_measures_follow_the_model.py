"""The course measures must answer the model's question, not the publish switch's.

[Free Courses] in the model is ROUND(SUMX(mart_course_provider, courses * free_share), 0) and [Free Share] divides it by
[Courses], the whole market. measure_values computed it from stg_course instead, whose per-course rows are the publish
switch's providers only, so the numerator was a filtered set over a market denominator. On this catalogue the exports
route happened to land on the same 96.9%, which is exactly why it survived; on a stored day it could not answer at all.

This holds both measures to the model's own definition on the route that ships (the run's exports) and on a stored day the
archive has rebuilt, and it pins the figure the documents print so a change to either shows up here.

Run: python tests/test_course_measures_follow_the_model.py
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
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


def a_second_run_of_a_day_reads_its_own_numbers():
    """Two runs of one date: the published set names the same day but was built from the earlier collection.

    This is the 17 December failure, planted. The published mart says 10 free courses and the exports derive a different
    number, and the manifest's run_date is the exports' own day. Read by day, the measures take the published copy and
    the run prints the earlier run's figures under its own date; read by identity, the hash of pipeline_run says the set
    was built from another run and the marts are derived from these exports instead.
    """
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(MV.EX, tmp / 'data' / 'exports')
    (tmp / 'data' / 'published').mkdir(parents=True)
    (tmp / 'data' / 'history').mkdir(parents=True)
    for name in ('fact_course_skill.csv', 'pipeline_run.csv'):
        shutil.copy(MV.HIST / name, tmp / 'data' / 'history' / name)
    day = str(pd.read_csv(tmp / 'data' / 'exports' / 'pipeline_run.csv', usecols=['run_date']).run_date.max())

    # the published copy is a different collection of the same day: 10 courses, none of them free
    (tmp / 'data' / 'published' / 'mart_course_provider.csv').write_text(
        'source,provider,courses,free_share,hours_stated,hours_avg,hours_median,certificate_share,updated_recent_share\n'
        'freecodecamp,freeCodeCamp,10,0.0,0,,,0.0,0.0\n', encoding='utf-8')

    def write_manifest(pipeline_run_sha):
        (tmp / 'data' / 'published' / 'manifest.json').write_text(json.dumps({
            'generated_at': '2026-12-17T16:11:28Z', 'run_date': day,
            'history': {'pipeline_run': {'path': 'data/history/pipeline_run.csv', 'rows': 1,
                                         'sha256': pipeline_run_sha}},
            'tables': {'mart_course_provider': {'rows': 1, 'sha256': '0' * 64}},
        }), encoding='utf-8')

    derived = int(round(float((lambda mp: mp.courses * mp.free_share)(
        pd.DataFrame(publish.course_aggregates(tmp / 'data' / 'exports', day)['mart_course_provider'])).sum())))
    assert derived != 0, f'the fixture needs the exports to disagree with the published copy, and it derives {derived}'

    saved = (MV.ROOT, MV.EX, MV.HIST, MV.PUB)
    MV.ROOT, MV.EX, MV.HIST = tmp, tmp / 'data' / 'exports', tmp / 'data' / 'history'
    try:
        write_manifest('1' * 64)          # an earlier run of the same day wrote this set
        got = MV.from_exports().free_courses()
        assert got == derived, f'a second run of {day} read the earlier run\'s mart: {got} where its own exports give {derived}'
        print(f'ok a second run of {day} derives its own {got:,} free courses, not the published {0:,}')

        # the same set, this time built from this run's own history: reading it is right, and it proves the gate opens
        write_manifest(hashlib.sha256((tmp / 'data' / 'history' / 'pipeline_run.csv').read_bytes()).hexdigest())
        got = MV.from_exports().free_courses()
        assert got == 0, f"this run's own published set should have been read, and it was not: {got}"
        print('ok a published set built from this run is read, so the gate is an identity and not a refusal')
    finally:
        MV.ROOT, MV.EX, MV.HIST, MV.PUB = saved
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for test in (the_exports_route_answers_the_model, a_stored_day_answers_the_same_way,
                 a_day_without_a_rebuild_refuses_rather_than_substitutes, a_second_run_of_a_day_reads_its_own_numbers):
        test()
    print('4 tests passed')


if __name__ == '__main__':
    main()
