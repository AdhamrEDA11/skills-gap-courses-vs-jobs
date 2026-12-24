"""A table that publishes a fraction of its usual rows must stop the run (pipeline/warehouse/mart_floor.py).

fact_family_path.csv held 19 rows on 10 December 2026 against 40, 41 and 42 on the three days before it, and every gate
passed. This proves the floor reads a table's own history, blocks under 60% of the median, flags between 60% and 80%
without blocking, and judges nothing until it has three earlier days.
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
import mart_floor as MF


def table(root, name, rows_per_day):
    with open(Path(root) / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'id'])
        for day, n in rows_per_day.items():
            for i in range(n):
                w.writerow([day, f'{day}-{i}'])


root = Path(tempfile.mkdtemp())
days = ['2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']
table(root, 'healthy', dict(zip(days, [40, 41, 42, 40, 39])))     # 97% of the median
table(root, 'half', dict(zip(days, [40, 41, 42, 40, 20])))        # 49% of the median
table(root, 'low', dict(zip(days, [40, 41, 42, 40, 30])))         # 73% of the median
table(root, 'young', {'2026-12-10': 1, '2026-12-09': 50})         # one earlier day: not judged

rows = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-10', root)}
assert rows['healthy'][3] == 'ok', rows
assert rows['half'][3] == 'blocking', rows
assert rows['low'][3] == 'advisory', rows
assert 'young' not in rows, f'a table with fewer than {MF.H.FLOOR_MIN_DAYS} earlier days is not judged: {rows}'

# the same table on its own history is fine: the floor is relative, not absolute
rows = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-09', root)}
assert all(v[3] != 'blocking' for v in rows.values()), rows

# the run's own history files today, judged: fact_family_path is the table that exposed this
today = {t: (n, med, share, verdict) for t, n, med, share, verdict in MF.judge('2026-12-10', ROOT / 'data' / 'history')}
assert today, 'the committed history has no table with a run_date to judge'
print(f'ok: under {MF.BLOCK:.0%} of a table\'s own median blocks, {MF.BLOCK:.0%}-{MF.ADVISORY:.0%} is advisory, '
      f'a young table is not judged, and the committed history judges {len(today)} tables '
      f'({", ".join(sorted(t for t, v in today.items() if v[3] == "blocking")) or "none"} below the floor today)')

# --- the structural checks: they must run inside a coverage-change grace window, and each one must bite ------------
def fixture(rows, families=('Data & AI', 'Finance & Accounting'), dim=('c:1', 'c:2'), pub=('c:1', 'c:2'),
            names=None, exports_pub=None):
    """A tiny tree: the path table, the family summary, and the two published catalogue files."""
    root = Path(tempfile.mkdtemp())
    for d in ('data/history', 'data/published'):
        (root / d).mkdir(parents=True)
    cols = ['run_date', 'role_family', 'step', 'course_key', 'title', 'provider', 'level', 'level_raw', 'hours',
            'new_skills', 'covered_after', 'required', 'source_url']
    with open(root / 'data/history/fact_family_path.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, '') for c in cols})
    with open(root / 'data/history/mart_family_summary.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['run_date', 'role_family', 'jobs_all_sources'])
        for fam in families:
            w.writerow(['2026-12-10', fam, 500])
        w.writerow(['2026-12-10', 'Other / unclassified', 900])
    with open(root / 'data/published/dim_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key'])
        for k in dim:
            w.writerow([k])
    # A course carries a skill only when its own words evidence it (pipeline/site/path_evidence.py, the rule the builder and
    # the replay now share), so the fixture's courses state the skills they are meant to carry. Without that text the
    # replay drops them as ineligible and the table is reported inconsistent with a rule it never had a chance to meet.
    course_skills = [('c:1', 's1'), ('c:1', 's2'), ('c:1', 'f1'), ('c:2', 's3')]
    carries = {}
    for k, sk in course_skills:
        carries.setdefault(k, []).append(sk)
    with open(root / 'data/published/stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key', 'source', 'duration_hours', 'title', 'description'])
        for k in pub:
            w.writerow([k, k.split(':')[0].replace('c', 'mit_ocw'), '',
                        ' '.join(carries.get(k, [])) + ' course',
                        'covers ' + ', '.join(carries.get(k, []))])
    # the inputs the rules read: required skills per family, course skills, and which skills are soft
    need = {'Data & AI': ['s1', 's2', 's3'], 'Finance & Accounting': ['f1', 'f2']}
    with open(root / 'data/history/mart_family_skill_gap.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['run_date', 'role_family', 'skill_id', 'is_soft_skill', 'demand_share', 'jobs'])
        for fam in families:
            for sk in need.get(fam, []):
                w.writerow(['2026-12-10', fam, sk, 0, 0.5, 50])
    with open(root / 'data/history/fact_course_skill.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['run_date', 'course_key', 'skill_id'])
        for k, sk in course_skills:
            w.writerow(['2026-12-10', k, sk])
    with open(root / 'data/published/dim_skill.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['skill_id', 'skill', 'is_soft_skill'])
        for sk in ('s1', 's2', 's3', 'f1', 'f2'):
            w.writerow([sk, (names or {}).get(sk, sk), 0])
    # the evidence map the builder used: the structure check refuses to judge without it, because the export cannot
    # carry description and re-deriving from what is left rejects pairs the builder accepted (run 48796310833)
    (root / 'data/exports').mkdir(parents=True, exist_ok=True)
    with open(root / 'data/exports/stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key', 'source', 'duration_hours', 'title'])
        # exports_pub is the catalogue the run itself is publishing; data/published is the previous run's until the
        # publish step has run, which is the gap run 48854749219 fell into
        for k in (pub if exports_pub is None else exports_pub):
            w.writerow([k, k.split(':')[0].replace('c', 'mit_ocw'), '', ' '.join(carries.get(k, [])) + ' course'])
    with open(root / 'data/exports/path_evidence.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['course_key', 'skill_id'])
        for k, sk in course_skills:
            w.writerow([k, sk])
    return root


GOOD = [
    {'role_family': 'Data & AI', 'step': 1, 'course_key': 'c:1', 'required': 3, 'covered_after': 2, 'new_skills': 's1, s2'},
    {'role_family': 'Data & AI', 'step': 2, 'course_key': 'c:2', 'required': 3, 'covered_after': 3, 'new_skills': 's3'},
    {'role_family': 'Finance & Accounting', 'step': 1, 'course_key': 'c:1', 'required': 2, 'covered_after': 1, 'new_skills': 'f1'},
]
for r in GOOD:
    r['run_date'] = '2026-12-10'

base = fixture(GOOD)
checks = {c: (ok, d) for c, ok, d in MF.structure(base)}
assert all(ok for ok, _ in checks.values()), checks
assert len(checks) == 6, checks

# a structural fault is reported even when the row-count floor would be in its grace window
broken = [
    dict(GOOD[0], course_key='c:missing'),                       # a course that does not resolve
    dict(GOOD[1], step=1),                                       # a duplicate family-step
]
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(broken))}
assert not checks['every course reference resolves'][0], checks
# and the message names the key and its provider, so the next run does not have to be opened to find out which one
assert 'c:missing' in checks['every course reference resolves'][1], checks

assert not checks['no duplicate family-step rows'][0], checks
assert not checks['expected family coverage present'][0], checks

# A course this run's own snapshot holds for the first time, while the pre-publish files in data/published are still
# the previous run's. Run 48854749219 stopped on exactly this: the path named mitx_online:493, the run's snapshot held
# it, and the published dim_course could not have, because the publish step had not run yet.
new_course = fixture(GOOD, dim=('c:1',), pub=('c:1',), exports_pub=('c:1', 'c:2'))
checks = {c: (ok, d) for c, ok, d in MF.structure(new_course)}
assert checks['every course reference resolves'][0], checks
# the same row is still a fault when the run's own catalogue does not carry it either
gone = fixture(GOOD, dim=('c:1',), pub=('c:1',), exports_pub=('c:1',))
checks = {c: (ok, d) for c, ok, d in MF.structure(gone)}
assert not checks['every course reference resolves'][0], checks
assert 'c:2' in checks['every course reference resolves'][1], checks

# the switch is read from the provider, not inferred from a file that happens not to list the key: a course from a
# provider off the switch is a fault even when both catalogues carry it, and the message says which provider
off_switch = fixture([dict(GOOD[0], course_key='ms_learn:9')] + GOOD[1:],
                     dim=('c:1', 'c:2', 'ms_learn:9'), pub=('c:1', 'c:2', 'ms_learn:9'))
checks = {c: (ok, d) for c, ok, d in MF.structure(off_switch)}
detail = checks['every course reference resolves'][1]
assert not checks['every course reference resolves'][0], checks
assert 'ms_learn:9' in detail and 'off the publish switch' in detail, checks

checks = {c: (ok, d) for c, ok, d in MF.structure(fixture([]))}
assert not checks['non-empty'][0], checks

# a path longer than its own rule allows: three steps for a 2-skill target, where each step must add one
long = [dict(GOOD[2], step=n) for n in (1, 2, 3)] + GOOD[:2]
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(long))}
assert not checks['no family exceeding the step limit'][0], checks

# the totals check bites: a table that covers less than the rules give on the same inputs, however it got there
short = [r for r in GOOD if r['course_key'] != 'c:2']            # the Data & AI path stops a step early
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(short))}
assert not checks["every family's path matches the rules, row by row"][0], checks
shrunk = [dict(r, covered_after=1) if r['step'] == 2 else r for r in GOOD]   # same steps, lower coverage
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(shrunk))}
assert not checks["every family's path matches the rules, row by row"][0], checks
# the weaknesses of a sum: offsetting faults, a wrong counter, an extra family, a row that adds nothing
offset = [dict(r) for r in GOOD]
offset[0]['covered_after'] = 3; offset[1]['covered_after'] = 3     # step 1 claims one too many, the totals still add up
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(offset))}
assert not checks["every family's path matches the rules, row by row"][0], checks
extra_family = GOOD + [{'role_family': 'Astrology', 'step': 1, 'course_key': 'c:1', 'required': 1, 'covered_after': 1,
                       'run_date': '2026-12-10', 'new_skills': 's1'}]
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(extra_family))}
assert not checks['expected family coverage present'][0], checks
nothing = GOOD[:2] + [dict(GOOD[2]), dict(GOOD[2], step=2, new_skills='')]      # a second Finance step adds no skill
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(nothing))}
assert not checks["every family's path matches the rules, row by row"][0], checks
wrong_skill = [dict(r) for r in GOOD]; wrong_skill[0]['new_skills'] = 's1, s3'
checks = {c: (ok, d) for c, ok, d in MF.structure(fixture(wrong_skill))}
assert not checks["every family's path matches the rules, row by row"][0], checks
# a family the rules give no path to may have no rows: no eligible course brings any of its required skills
zero = fixture(GOOD, families=('Data & AI', 'Finance & Accounting', 'Astrology'))
checks = {c: (ok, d) for c, ok, d in MF.structure(zero)}
assert checks['expected family coverage present'][0] and checks["every family's path matches the rules, row by row"][0], checks

# no inputs to replay is a failure, not a pass
nofiles = fixture(GOOD); (nofiles / 'data/history/fact_course_skill.csv').unlink()
checks = {c: (ok, d) for c, ok, d in MF.structure(nofiles)}
assert not checks["every family's path matches the rules, row by row"][0], checks

# the committed table: the five shape checks pass; the totals check reports the rules' own numbers from the committed
# inputs, and passes once the table is the one those rules build (a table that predates a rule change fails it, which
# is what it is for: the nightly run rebuilds the table before this step)
import path_replay as PR
today = {c: (ok, d) for c, ok, d in MF.structure(ROOT)}
assert all(ok for c, (ok, d) in today.items() if not c.startswith('every family')), today
if not (ROOT / 'data' / 'exports' / 'path_evidence.csv').exists():
    # the map is written by a run, not committed, so a checkout without one cannot be judged. The check says so itself
    # (tests/test_path_evidence_map_required.py pins that); here the totals comparison has nothing to compare.
    print('  (no data/exports/path_evidence.csv in this tree: the committed table was not judged, only a run writes it)')
else:
    run = max(r['run_date'] for r in PR.rows(PR.HIST / 'fact_family_path.csv'))
    fams, want, skills, hours, prov = PR.snapshot(run)
    pool = {k for k in skills if PR.PUBLISH.PROVIDER_PUBLISH.get(prov.get(k, ''), False)}
    res = [PR.build(f, want[f], skills, hours, pool, 1, 'greedy+prune') for f in fams]
    _res_txt = f'the rules give {sum(r["covered"] for r in res)} covered in {sum(r["steps"] for r in res)} steps'
    assert _res_txt in today["every family's path matches the rules, row by row"][1], today

# the table carries skill names and the replay keys on skill_id: two target skills sharing a name cannot be compared,
# so the check says so instead of quietly comparing the wrong sets
same = fixture(GOOD, families=('Data & AI',), names={'s1': 'Same', 's2': 'Same'})
checks = {c: (ok, d) for c, ok, d in MF.structure(same)}
assert not checks["every family's path matches the rules, row by row"][0], checks
assert 'not unique' in checks["every family's path matches the rules, row by row"][1], checks

from decimal import Decimal
assert PR.ranked_targets([(Decimal('0.1200'),'Zeta','1'),(Decimal('0.1200'),'Alpha','90')],1)=={'90'}
assert PR.ranked_targets([(Decimal('0.1200'),'Zeta','1'),(Decimal('0.1199'),'Alpha','90')],1)=={'1'}

print('Structural fixtures pass; committed/pre-publish path diagnostic (not the post-publish gate):')
for label,(ok,detail) in today.items():
    print(f'{"ok" if ok else "DIAG"} {label}: {detail}')
