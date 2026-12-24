"""The evaluator answers for a stored day and for a range, and refuses a day whose tables were never kept.

Run: python tests/test_measure_values_dates.py

Fails on the commit before this one: `measure_values` reads run_date == max at import, has no select(), and every page
figure is therefore the newest run's whatever date is asked for. The fixture below is two days of stored tables, so each
assertion is a number this file can work out by hand.
"""
import csv, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import measure_values as MV
import page_reads as PR

D1, D2, D3 = '2026-01-01', '2026-01-02', '2026-01-03'
FAM_A, FAM_B = 'Data & AI', 'Sales & Business Development'


def w(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(header)
        cw.writerows(rows)


def fixture():
    """Two stored days. Day 1: 100 postings, Data & AI largest (60). Day 2: 180 postings, Sales largest (90).
    Skill s1 has 5 courses on day 1 and 6 on day 2; skill s2 has 20 postings on day 1 (below the 30 floor) and 40 on
    day 2 with no course, so it is uncovered on day 2 only."""
    d = Path(tempfile.mkdtemp())
    h, p = d / 'data' / 'history', d / 'data' / 'published'
    fs = ['run_date', 'role_family', 'jobs_all_sources', 'jobs_unfiltered_feed', 'share_of_unfiltered_feed',
          'jobs_himalayas_feed', 'share_of_himalayas_feed', 'usd_salary_jobs']
    w(h / 'mart_family_summary.csv', fs, [
        [D1, FAM_A, 60, 60, 0.6, 10, 0.1, 5], [D1, FAM_B, 30, 30, 0.3, 20, 0.2, 3], [D1, 'Other / unclassified', 10, 10, 0.1, 0, 0, 0],
        [D2, FAM_A, 70, 70, 0.39, 12, 0.07, 6], [D2, FAM_B, 90, 90, 0.5, 25, 0.14, 4], [D2, 'Other / unclassified', 20, 20, 0.11, 0, 0, 0]])
    sg = ['run_date', 'skill_id', 'skill', 'family', 'is_soft_skill', 'jobs', 'denominator_jobs', 'demand_share',
          'courses', 'denominator_courses', 'supply_share', 'gap_index']
    w(h / 'mart_skill_gap.csv', sg, [
        [D1, '1', 'Python', 'Data', 0, 50, 100, 0.5, 5, 30, 0.1667, 3.0],
        [D1, '2', 'Recruiting', 'People', 0, 20, 100, 0.2, 0, 30, 0.0, 40.0],
        [D2, '1', 'Python', 'Data', 0, 80, 180, 0.4444, 6, 32, 0.1875, 2.37],
        [D2, '2', 'Recruiting', 'People', 0, 40, 180, 0.2222, 0, 32, 0.0, 44.44]])
    fcs = ['run_date', 'skill_id', 'course_key']
    w(h / 'fact_course_skill.csv', fcs, [[D1, '1', f'c{i}'] for i in range(1, 6)] + [[D2, '1', f'c{i}'] for i in range(1, 7)])
    w(h / 'mart_source_region.csv', ['run_date', 'source', 'source_kind', 'region_group', 'jobs'],
      [[D1, 'src', 'job', 'Europe', 100], [D2, 'src', 'job', 'Europe', 180]])
    w(h / 'mart_country_coverage.csv', ['run_date', 'source', 'country_method', 'unresolved_reason', 'jobs'],
      [[D1, 'src', 'named', '', 90], [D1, 'src', 'unresolved', 'multiple_countries', 10],
       [D2, 'src', 'named', '', 150], [D2, 'src', 'unresolved', 'multiple_countries', 30]])
    w(h / 'mart_country_summary.csv', ['run_date', 'country_iso2', 'country', 'jobs', 'named_jobs', 'place_jobs',
                                       'share_of_placed_jobs', 'share_of_all_jobs'],
      [[D1, 'US', 'United States', 60, 60, 60, 0.67, 0.6], [D1, 'DE', 'Germany', 30, 30, 30, 0.33, 0.3],
       [D2, 'US', 'United States', 90, 90, 90, 0.6, 0.5], [D2, 'DE', 'Germany', 60, 60, 60, 0.4, 0.33]])
    w(h / 'mart_family_skill_gap.csv', ['run_date', 'role_family', 'skill_id', 'skill', 'skill_family', 'is_soft_skill',
                                        'jobs', 'family_jobs', 'demand_share', 'courses', 'supply_share', 'gap_index',
                                        'thin_coverage'],
      [[D1, FAM_A, '1', 'Python', 'Data', 0, 50, 60, 0.83, 5, 0.1667, 3.0, 0],
       [D1, FAM_B, '2', 'Recruiting', 'People', 0, 20, 30, 0.67, 0, 0.0, 40.0, 1],
       [D1, 'Other / unclassified', '2', 'Recruiting', 'People', 0, 10, 10, 0.33, 0, 0.0, 40.0, 1],
       [D2, FAM_A, '1', 'Python', 'Data', 0, 80, 70, 0.8, 6, 0.1875, 2.37, 0],
       [D2, FAM_B, '2', 'Recruiting', 'People', 0, 40, 90, 0.5, 0, 0.0, 44.44, 1],
       [D2, 'Other / unclassified', '2', 'Recruiting', 'People', 0, 20, 20, 0.33, 0, 0.0, 44.44, 1]])
    w(h / 'pipeline_run.csv', ['run_date', 'run_ts', 'source', 'requests', 'records_raw', 'records_clean', 'status'],
      [[D1, D1 + 'T00:00:00Z', 'src', 1, 100, 100, 'ok'], [D2, D2 + 'T00:00:00Z', 'src', 1, 180, 180, 'ok']])
    w(h / 'run_daily.csv', ['run_date', 'source', 'kind', 'status', 'requests', 'records_raw', 'records_clean', 'below_floor'],
      [[D1, 'src', 'job', 'ok', 1, 100, 100, 0], [D2, 'src', 'job', 'ok', 1, 180, 180, 0]])
    w(h / 'gate_results.csv', ['run_date', 'gate', 'scope', 'passed', 'detail', 'source', 'severity'],
      [[D1, 'G1 rows loaded > 0', 'src', 1, '100', 'src', 'blocking'],
       [D2, 'G1 rows loaded > 0', 'src', 1, '180', 'src', 'blocking']])
    w(h / 'fact_family_path.csv', ['run_date', 'role_family', 'step', 'course_key', 'title', 'provider', 'level',
                                   'level_raw', 'hours', 'new_skills', 'covered_after', 'required', 'source_url'],
      [[D1, FAM_A, 1, 'c1', 'T', 'P', 'Intro', '', 4, 'Python', 1, 2, ''],
       [D2, FAM_A, 1, 'c1', 'T', 'P', 'Intro', '', 4, 'Python', 1, 2, ''],
       [D2, FAM_A, 2, 'c2', 'T', 'P', 'Intro', '', 4, 'SQL', 2, 2, '']])
    w(p / 'dim_skill.csv', ['skill_id', 'skill', 'family', 'is_soft_skill', 'origin'],
      [['1', 'Python', 'Data', 0, 'job'], ['2', 'Recruiting', 'People', 0, 'job']])
    return d


def close(a, b, tol=1e-9):
    return abs(float(a) - float(b)) < tol


def main():
    d = fixture()
    ok = []

    def check(name, cond, detail=''):
        ok.append((name, bool(cond), detail))

    day1, day2 = MV.select(D1, root=d), MV.select(D2, root=d)
    rng = MV.select(D1, D2, root=d)

    check('a stored day answers with that day\'s postings', day1.total_jobs() == 100 and day2.total_jobs() == 180,
          f'{day1.total_jobs()} then {day2.total_jobs()}')
    check('a range sums the days', rng.total_jobs() == 280, rng.total_jobs())
    check('a day answers with that day\'s catalogue size', day1.courses() == 30 and day2.courses() == 32,
          f'{day1.courses()} then {day2.courses()}')
    try:
        rng.courses()
        check('a range refuses a catalogue size instead of summing the days\' sizes', False, 'it returned a number')
    except MV.NotMeaningful:
        check('a range refuses a catalogue size instead of summing the days\' sizes', True, 'NotMeaningful')
    check('a range counts a family once, not once per day', rng.role_families() == 2, rng.role_families())
    mean_of_days = (day1.unassigned_share() + day2.unassigned_share()) / 2
    check('a range recomputes a share from the sums, it does not average the days\' shares',
          close(rng.unassigned_share(), 30 / 280) and not close(rng.unassigned_share(), mean_of_days),
          f'{rng.unassigned_share():.6f} against the mean of the days {mean_of_days:.6f}')
    try:
        MV.select(D3, root=d)
        check('a day with no stored rows refuses and names the table', False, 'it returned a selection')
    except MV.NotStored as e:
        check('a day with no stored rows refuses and names the table', D3 in str(e) and 'pipeline_run' in str(e), str(e))
    bad = [(n, a, b) for n, a, b, k in day1.checks() if not k] + [(n, a, b) for n, a, b, k in day2.checks() if not k]
    check('the cross-checks pass on a stored day', not bad, bad)

    # the pages read the selection, not the newest run
    p2a, p2b = PR.read(2, day1), PR.read(2, day2)
    largest_a = p2a[0][1]
    largest_b = p2b[0][1]
    check('page 2 reports the day\'s largest family, and it changes between days',
          largest_a == FAM_A and largest_b == FAM_B, f'{largest_a} then {largest_b}')
    p5a, p5b, p5r = PR.read(5, day1), PR.read(5, day2), PR.read(5, rng)
    check('page 5 counts the day\'s uncovered skills', p5a[0][1] == 0 and p5b[0][1] == 1,
          f'{p5a[0][1]} then {p5b[0][1]}')
    check('page 5 says a range cannot give the gap index rather than reporting zero',
          isinstance(p5r[4][1], str) and 'not defined' in p5r[4][1], p5r[4][1])

    for name, good, detail in ok:
        print(('ok ' if good else 'FAILED ') + name + ('' if good else f'  -> {detail}'))
    n_bad = sum(1 for _, good, _ in ok if not good)
    print(f'{len(ok) - n_bad} of {len(ok)} passed')
    return 1 if n_bad else 0


if __name__ == '__main__':
    sys.exit(main())
