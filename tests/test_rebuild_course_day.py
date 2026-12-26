"""One archived day rebuilds from its landing store, and a day with no course pages refuses instead of looking empty.

The rebuild exists so pages 1 and 4 can be read on an archived day: stg_course is never kept by day, and the four course
marts are snapshots derived from it. This runs the real script against a scratch landing store shaped like data/raw.db,
so the check is on the files it writes, not on a helper.

Run: python tests/test_rebuild_course_day.py
"""
import csv
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import rebuild_course_day as R  # noqa: E402
import rebuild_archive as RA  # noqa: E402

RUN = '2026-12-10'
MIT_OCW = {'results': [
    {'id': 'ocw-1', 'resource_type': 'course', 'free': True, 'title': 'Intro to <b>Stats</b>',
     'description': 'A course.', 'offered_by': {'name': 'MIT Sloan'}, 'certification_type': {'name': 'Certificate'},
     'views': 10, 'last_modified': '2026-11-01', 'url': 'https://learn.mit.edu/c/1',
     'runs': [{'year': 2025, 'level': [{'name': 'Undergraduate'}],
               'instructors': [{'first_name': 'Ada', 'last_name': 'Lovelace'}]}],
     'topics': [{'name': 'Statistics'}]}]}
MITX = {'results': [
    {'id': 'mitx-9', 'title': 'Microeconomics', 'page': {'description': 'Prices and markets.',
                                                         'instructors': [{'name': 'R. Solow'}],
                                                         'page_url': 'https://mitxonline.mit.edu/x'},
     'courseruns': [{'language': 'en', 'is_primary_language': True, 'start_date': '2027-01-05'}],
     'max_price': 0, 'min_price': 0, 'certificate_type': 'Verified', 'required_prerequisites': True,
     'topics': [{'name': 'Economics'}]}]}
MS = {'modules': [{'uid': 'ms-1', 'title': 'Store data', 'summary': 'Storage.', 'levels': ['beginner'],
                   'duration_in_minutes': 120, 'locale': 'en-us', 'rating': {'average': 4.5}, 'popularity': 7,
                   'last_modified': '2026-10-02', 'roles': ['developer'], 'url': 'https://learn.microsoft.com/x'}]}


def landing(with_courses=True):
    path = Path(tempfile.mkdtemp()) / 'raw.db'
    db = sqlite3.connect(path)
    db.execute('create table raw (source text, run_date text, page_key text, body text)')
    if with_courses:
        db.execute('insert into raw values (?,?,?,?)', ('mit_ocw', RUN, 'p1', json.dumps(MIT_OCW)))
        db.execute('insert into raw values (?,?,?,?)', ('ms_learn', RUN, 'p1', json.dumps(MS)))
        db.execute('insert into raw values (?,?,?,?)', ('mitx_online', RUN, 'p1', json.dumps(MITX)))
    db.commit()
    db.close()
    return path


def a_day_rebuilds_into_stg_course_and_its_four_marts():
    out = Path(tempfile.mkdtemp())
    hist = Path(tempfile.mkdtemp())
    (hist / 'fact_course_skill.csv').write_text('run_date,skill_id,course_key\n'
                                                f'{RUN},skill_stats,mit_ocw:ocw-1\n'
                                                '2026-12-09,skill_old,mit_ocw:gone\n', encoding='utf-8')
    written, stats, pages = R.rebuild(landing(), RUN, out, history=hist)
    day = out / RUN
    assert pages == {'mit_ocw': 1, 'ms_learn': 1, 'mitx_online': 1}, pages
    # the full per-course table is a work input, never a committed one: Microsoft Learn's terms allow aggregates only
    assert not (day / 'stg_course.csv').exists(), 'the full stg_course was written where the repository commits from'
    work = out / '.work' / RUN
    rows = list(csv.DictReader(open(work / 'stg_course.csv', newline='', encoding='utf-8')))
    assert len(rows) == 3 and written['stg_course_built'] == 3, written
    assert {r['source'] for r in rows} == {'mit_ocw', 'ms_learn', 'mitx_online'}
    # the export leaves the catalogue's own text out and types the rest: level on one scale with the source label kept,
    # dates as calendar dates. Skipping that typing is what made the first diff disagree with the published set.
    assert 'description' not in rows[0], 'the rebuild kept the catalogue text the export leaves out'
    assert rows[0]['level'] == 'Intermediate' and rows[0]['level_raw'] == 'Undergraduate', rows[0]
    assert rows[0]['last_modified'] == '2026-11-01', rows[0]
    assert rows[0]['collected_at'] == RUN, rows[0]
    # a year after the export year is a scheduled run, not a teaching year: the export moves it to next_run_year
    mitx = [r for r in rows if r['source'] == 'mitx_online'][0]
    assert mitx['year_taught'] == '' and mitx['next_run_year'] == '2027', mitx
    for mart in ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill'):
        path = day / f'{mart}.csv'
        assert path.exists(), f'{mart} was not written'
        got = list(csv.DictReader(open(path, newline='', encoding='utf-8')))
        assert got, f'{mart} is empty for a day with two courses'
        assert written[mart] == len(got), (mart, written)
    # the per-course table a reader sees is the publish switch's subset, without the catalogue's prose
    shown = list(csv.DictReader(open(day / 'stg_course_published.csv', newline='', encoding='utf-8')))
    assert {r['source'] for r in shown} == {'mit_ocw', 'mitx_online'}, (
        f'a provider off the publish switch reached the published rows: {shown}')
    assert 'description' not in shown[0] and 'instructors' not in shown[0], shown[0]
    prov = list(csv.DictReader(open(day / 'mart_course_provider.csv', newline='', encoding='utf-8')))
    assert {r['source'] for r in prov} == {'mit_ocw', 'ms_learn', 'mitx_online'}, prov
    hours = list(csv.DictReader(open(day / 'mart_course_hours.csv', newline='', encoding='utf-8')))
    assert any(r['hours_bucket'] == '2 to 5' and r['courses'] == '1' for r in hours), hours   # 120 minutes
    # the skill bridge is that day's pairs and only that day's: a pair from the day before is not this run's
    pairs = list(csv.DictReader(open(day / 'mart_course_provider_skill.csv', newline='', encoding='utf-8')))
    assert [(r['source'], r['skill_id'], r['courses']) for r in pairs] == [('mit_ocw', 'skill_stats', '1')], pairs
    print('ok a day rebuilds into stg_course and its four marts')


def a_day_with_no_course_pages_refuses():
    out = Path(tempfile.mkdtemp())
    try:
        R.rebuild(landing(with_courses=False), RUN, out)
    except SystemExit as stop:
        assert 'no course page' in str(stop), stop
        print('ok a landing store with no course pages refuses instead of writing an empty set')
        return
    raise AssertionError('the rebuild wrote an empty set for a day with no course pages')


def a_rebuilt_day_is_diffed_against_what_shipped():
    """The auditor's check: the day rebuilt from its own raw snapshot against the set that run published.

    Only the four marts and the publish switch's row count can be compared, because the full per-course table is never
    published. A difference here means the archive, the cleaning or the derivation has drifted from what shipped.
    """
    out = Path(tempfile.mkdtemp())
    hist = Path(tempfile.mkdtemp())
    (hist / 'fact_course_skill.csv').write_text('run_date,skill_id,course_key\n'
                                                f'{RUN},skill_stats,mit_ocw:ocw-1\n', encoding='utf-8')
    R.rebuild(landing(), RUN, out, history=hist)
    # a published set built from the same rebuild: every table has to match
    published = Path(tempfile.mkdtemp())
    day = out / RUN
    for name in ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill'):
        (published / f'{name}.csv').write_bytes((day / f'{name}.csv').read_bytes())
    (published / 'stg_course.csv').write_bytes((day / 'stg_course_published.csv').read_bytes())
    rows = RA.compare_with_published(RUN, out, published)
    assert rows and all(same for *_, same in rows), rows
    # and a set that disagrees is caught, not smoothed: one extra provider row is enough
    extra = (day / 'mart_course_provider.csv').read_text(encoding='utf-8').splitlines()
    (published / 'mart_course_provider.csv').write_text('\n'.join(extra + ['x,y,z,1,0,0,,,0,0']) + '\n', encoding='utf-8')
    rows = RA.compare_with_published(RUN, out, published)
    assert not all(same for *_, same in rows), 'a published set with an extra row was reported as matching'
    print('ok a rebuilt day is diffed against the published set, and a difference is caught')


def a_failed_fcc_pull_cannot_replace_a_complete_day():
    raw = landing()
    out = Path(tempfile.mkdtemp())
    existing = out / RUN / 'mart_course_provider.csv'
    existing.parent.mkdir()
    existing.write_text('already validated', encoding='utf-8')
    with sqlite3.connect(raw) as db:
        db.execute('create table pull_log (id integer primary key, source text, run_date text, status text)')
        db.executemany("insert into pull_log(source,run_date,status) values ('freecodecamp',?,?)",
                       [(RUN, 'ok'), (RUN, 'error')])
    try:
        R.rebuild(raw, RUN, out)
    except SystemExit as exc:
        assert 'freeCodeCamp' in str(exc)
    else:
        raise AssertionError('A failed pull overwrote an archived day')
    assert existing.read_text(encoding='utf-8') == 'already validated'
    print('ok a failed freeCodeCamp attempt cannot overwrite a complete archive')


def main():
    for test in (a_day_rebuilds_into_stg_course_and_its_four_marts, a_day_with_no_course_pages_refuses,
                 a_rebuilt_day_is_diffed_against_what_shipped, a_failed_fcc_pull_cannot_replace_a_complete_day):
        test()
    print('4 tests passed')


if __name__ == '__main__':
    main()
