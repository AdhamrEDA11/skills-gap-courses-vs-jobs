"""A check that cannot see its inputs must say so, not accuse the table.

Run 111 stopped at the row-loss gate with 131 faults across all 14 families because the replay re-derived course-to-skill
evidence from an export that cannot carry description. The table was right; the check was blind. The same blindness is
what a committed tree shows today: fact_family_path's rows against a replay that has no map, which reads as a
disagreement and is not one.

So the structure check now refuses to judge without the map and says exactly that. This test pins both states: absent, it
names the missing file and produces no per-row fault; present, it judges and the complaint is gone.

Run: python tests/test_path_evidence_map_required.py
"""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mart_floor

RUN = '2026-12-11'
MESSAGE = 'wrote no evidence map'


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def tree(with_map):
    root = Path(tempfile.mkdtemp())
    hist, pub, exp = root / 'data' / 'history', root / 'data' / 'published', root / 'data' / 'exports'
    for d in (hist, pub, exp):
        d.mkdir(parents=True)
    write(hist / 'fact_family_path.csv',
          ['run_date', 'role_family', 'step', 'course_key', 'new_skills', 'covered_after', 'required'],
          [[RUN, 'Finance', '1', 'mit_ocw:1', 'Financial Reporting', '1', '1']])
    write(hist / 'mart_family_summary.csv', ['run_date', 'role_family', 'jobs_all_sources'], [[RUN, 'Finance', 100]])
    write(hist / 'mart_family_skill_gap.csv',
          ['run_date', 'role_family', 'skill_id', 'skill', 'demand_share', 'jobs', 'is_soft_skill'],
          [[RUN, 'Finance', '10', 'Financial Reporting', '0.5', 40, 0]])
    write(hist / 'fact_course_skill.csv', ['run_date', 'course_key', 'skill_id'], [[RUN, 'mit_ocw:1', '10']])
    write(pub / 'dim_skill.csv', ['skill_id', 'skill', 'is_soft_skill'], [['10', 'Financial Reporting', 0]])
    write(pub / 'stg_course.csv', ['course_key', 'title', 'source', 'duration_hours'],
          [['mit_ocw:1', 'Accounting Fundamentals', 'mit_ocw', '']])
    write(exp / 'stg_course.csv', ['course_key', 'title', 'source', 'duration_hours'],
          [['mit_ocw:1', 'Accounting Fundamentals', 'mit_ocw', '']])
    if with_map:
        write(exp / 'path_evidence.csv', ['course_key', 'skill_id'], [['mit_ocw:1', '10']])
    return root


def path_check(root):
    for name, ok, detail in mart_floor.structure(root=root, run=RUN):
        if name.startswith("every family's path"):
            return ok, detail
    raise AssertionError('the row-by-row check did not run at all')


def main():
    ok, detail = path_check(tree(with_map=False))
    assert not ok, 'a check with no map reported success'
    assert MESSAGE in detail, detail
    assert 'path_evidence.csv' in detail, detail
    assert 'adds no uncovered required skill' not in detail, (
        f'a check that cannot see its inputs accused the table anyway: {detail}')
    assert 'covered skill IDs missing' not in detail, detail

    ok, detail = path_check(tree(with_map=True))
    assert MESSAGE not in detail, f'the map was there and the check still refused to judge: {detail}'
    print('ok: without the map the check names the missing file and judges nothing; with it, it judges')


if __name__ == '__main__':
    main()
