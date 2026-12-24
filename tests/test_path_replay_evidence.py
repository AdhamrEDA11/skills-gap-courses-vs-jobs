"""The path structure check must read the evidence map the builder used, and still check the title from outside.

On 11 December 2026 run 111 stopped at the row-loss gate with 131 faults across all 14 families. Every fault was the
replay finding fewer course-to-skill links than the table: "mit_ocw:4735 adds no uncovered required skill" with
"new_skills ['Java','Python','System Design'] != []", "mit_ocw:4474 is not an eligible published course". The table was
right. pipeline/warehouse/export_types.py drops description from the stg_course export ("it is catalogue text for the site, not a
model column"), and path_evidence.evidences() accepts a multi-word alias anywhere in the description, so the replay
re-deriving evidence from the export rejected pairs the builder had accepted from the database.

Two directions, both in this file:
  * a pair only the description supports is kept, because the run's exported map carries it and the title says nothing
    against it;
  * a pair the map claims while the title carries only a word this repository ruled out for that skill is a fault, so a
    builder that over-reaches into a course title is still caught from outside.

Run: python tests/test_path_replay_evidence.py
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
import path_replay as PR

RUN = '2026-12-11'
DESCRIPTION_ONLY = ('mit_ocw:1', '10')     # Financial Reporting, evidenced only in the description
CONTRADICTED = ('mit_ocw:2', '11')         # Jira / Confluence, claimed for a course titled about Notion


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def tree(with_map=True):
    """A tree shaped like the run's: history, published tables, and the export that drops description."""
    root = Path(tempfile.mkdtemp())
    hist, pub, exp = root / 'data' / 'history', root / 'data' / 'published', root / 'data' / 'exports'
    for d in (hist, pub, exp):
        d.mkdir(parents=True)
    write(hist / 'mart_family_summary.csv', ['run_date', 'role_family', 'jobs_all_sources'],
          [[RUN, 'Finance', 100]])
    write(hist / 'mart_family_skill_gap.csv',
          ['run_date', 'role_family', 'skill_id', 'skill', 'demand_share', 'jobs', 'is_soft_skill'],
          [[RUN, 'Finance', '10', 'Financial Reporting', '0.5', 40, 0],
           [RUN, 'Finance', '11', 'Jira / Confluence', '0.4', 30, 0]])
    write(hist / 'fact_course_skill.csv', ['run_date', 'course_key', 'skill_id'],
          [[RUN, DESCRIPTION_ONLY[0], DESCRIPTION_ONLY[1]], [RUN, CONTRADICTED[0], CONTRADICTED[1]]])
    write(pub / 'dim_skill.csv', ['skill_id', 'skill', 'is_soft_skill'],
          [['10', 'Financial Reporting', 0], ['11', 'Jira / Confluence', 0]])
    # the export carries no description column, which is the whole reason the map has to travel with the run
    header = ['course_key', 'title', 'source', 'duration_hours']
    rows = [[DESCRIPTION_ONLY[0], 'Accounting Fundamentals', 'mit_ocw', ''],
            [CONTRADICTED[0], 'Notion for Teams', 'mit_ocw', '']]
    write(pub / 'stg_course.csv', header, rows)
    write(exp / 'stg_course.csv', header, rows)
    if with_map:
        write(exp / 'path_evidence.csv', ['course_key', 'skill_id'], [list(DESCRIPTION_ONLY), list(CONTRADICTED)])
    return root


def skills_from(root):
    PR.HIST, PR.PUB, PR.EXP = root / 'data' / 'history', root / 'data' / 'published', root / 'data' / 'exports'
    fams, want, skills, hours, provider = PR.snapshot(RUN)
    return skills


def main():
    # 1. the description-only pair survives, because the run's map carries it and the title does not contradict it
    root = tree(with_map=True)
    skills = skills_from(root)
    assert DESCRIPTION_ONLY[1] in skills.get(DESCRIPTION_ONLY[0], set()), (
        'the description-only pair was dropped even though the run exported it: the replay is re-deriving evidence from '
        f'an export that cannot carry description. skills={skills}')

    # 2. the pair the title contradicts is a fault, named with the course and the ruled-out word
    faults = PR.evidence_faults(exp=root / 'data' / 'exports', pub=root / 'data' / 'published')
    assert any(CONTRADICTED[0] in f and 'notion' in f for f in faults), faults
    assert not any(DESCRIPTION_ONLY[0] in f for f in faults), (
        f'a silent title is not a contradiction, and it was reported as one: {faults}')

    # The same old map fails the new run's gate: a silent title is no longer enough.
    faults = PR.evidence_faults(exp=root / 'data' / 'exports', pub=root / 'data' / 'published', run='2026-12-13')
    assert all(any(key in fault for fault in faults) for key in (DESCRIPTION_ONLY[0], CONTRADICTED[0])), faults

    # 3. without the map the replay falls back to re-deriving evidence from the export, and that is exactly the fault
    #    run 111 hit: the pair is dropped and the table would be reported as inconsistent
    bare = skills_from(tree(with_map=False))
    assert DESCRIPTION_ONLY[1] not in bare.get(DESCRIPTION_ONLY[0], set()), (
        'the fallback kept a pair it cannot evidence from the export, so this test proves nothing about the fault')
    print('ok: a pair the export carries is kept, a pair the title contradicts is named, and the fallback still '
          're-derives from the export when no map was written')


if __name__ == '__main__':
    main()
