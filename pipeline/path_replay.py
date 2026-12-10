#!/usr/bin/env python3
"""Replay the learning-path builder twice from one frozen snapshot, and compute the best path its own rules allow.

The question this answers: is fact_family_path's 19 rows the natural ceiling of the MIT-only course pool, or is the
builder stopping early? The rules are frozen in reference/path_rules.md, and both sides here use exactly those rules.

  python pipeline/path_replay.py                 the report below
  python pipeline/path_replay.py --json          the same numbers as JSON

Three results per family, all from the committed files of one run:

  builder, whole catalogue   the greedy rule against every course whose skills are known (the pre-switch pool)
  builder, MIT only          the same rule against the courses whose provider may be published (today's pool)
  optimum, MIT only          the best coverage those rules allow, by exact search over covered-skill subsets

and the builder's stopping reason on the MIT pool: no eligible course at all, or the best candidate brought fewer than
two uncovered target skills, and in that second case whether an eligible course could still have added one.

A family is "at its ceiling" when the MIT-only builder reaches the same coverage as the optimum; it "stops early" when
the optimum covers more, or when the builder stopped while an eligible course could still add a target skill.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import publish as PUBLISH

HIST = ROOT / 'data' / 'history'
PUB = ROOT / 'data' / 'published'
MIN_JOBS = 30
TOP_REQUIRED = 12
MIN_DEMAND_SHARE = 0.08
MIN_SKILL_JOBS = 5
MIN_NEW = 2                 # the builder's stop rule: a step must bring at least two uncovered target skills
NO_HOURS = 9999


def rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def run_date():
    days = set()
    for name in ('mart_family_summary', 'mart_family_skill_gap', 'fact_course_skill'):
        days |= {r['run_date'] for r in rows(HIST / f'{name}.csv')}
    return max(days)


def snapshot(run):
    """Everything the builder reads, from one run: families, targets, course skills, hours, and the publish switch."""
    fams = [r['role_family'] for r in rows(HIST / 'mart_family_summary.csv')
            if r['run_date'] == run and int(float(r['jobs_all_sources'] or 0)) >= MIN_JOBS
            and r['role_family'] != 'Other / unclassified']
    targets = defaultdict(list)
    for r in rows(HIST / 'mart_family_skill_gap.csv'):
        if r['run_date'] != run or str(r['is_soft_skill']) not in ('0', '0.0'):
            continue
        if float(r['demand_share'] or 0) < MIN_DEMAND_SHARE or int(float(r['jobs'] or 0)) < MIN_SKILL_JOBS:
            continue
        targets[r['role_family']].append((float(r['demand_share']), r['skill_id']))
    want = {}
    for fam in fams:
        ranked = sorted(targets[fam], key=lambda x: (-x[0], x[1]))[:TOP_REQUIRED]
        want[fam] = {sid for _, sid in ranked}
    skills = defaultdict(set)
    for r in rows(HIST / 'fact_course_skill.csv'):
        if r['run_date'] == run:
            skills[r['course_key']].add(r['skill_id'])
    soft = {r['skill_id'] for r in rows(PUB / 'dim_skill.csv') if str(r['is_soft_skill']) in ('1', '1.0')}
    for key in list(skills):
        skills[key] -= soft
    hours = {r['course_key']: float(r['duration_hours']) if r['duration_hours'] else NO_HOURS
             for r in rows(PUB / 'stg_course.csv')}
    provider = {r['course_key']: r['source'] for r in rows(PUB / 'stg_course.csv')}
    for key in skills:                       # a course the published catalogue does not carry still has a provider
        provider.setdefault(key, key.split(':')[0])
    return fams, want, dict(skills), hours, provider


def builder(want, skills, hours, provider, pool):
    """The notebook's rule, step for step. pool: the set of course keys that may be used."""
    cov, steps, trace = set(), 0, []
    while True:
        cand = {k: skills[k] & want for k in pool if k in skills and (skills[k] & want) - cov}
        if not cand:
            return steps, cov, trace, 'no eligible course brings a target skill that is not covered'
        best = max(sorted(cand), key=lambda k: (len(cand[k] - cov), -hours.get(k, NO_HOURS)))
        gain = cand[best] - cov
        if len(gain) < MIN_NEW:
            left = sorted({k for k in cand if len(cand[k] - cov) >= 1})
            return steps, cov, trace, (f'the best candidate adds {len(gain)} uncovered target skill(s), under '
                                       f'{MIN_NEW}; {len(left)} eligible course(s) could still add one')
        cov |= gain
        steps += 1
        trace.append((best, len(gain)))
        if steps > len(want):                # cannot happen under the rules; a guard, not a limit
            return steps, cov, trace, 'guard: more steps than target skills'


def optimum(want, skills, pool):
    """Exact: maximum coverage over sequences whose every step adds >= MIN_NEW uncovered target skills; fewest steps."""
    ids = sorted(want)
    bit = {s: 1 << i for i, s in enumerate(ids)}
    full = (1 << len(ids)) - 1
    masks = sorted({sum(bit[s] for s in skills[k] & want if s in bit) for k in pool if k in skills} - {0})
    best = {0: 0}                            # covered mask -> fewest steps
    for _ in range(len(ids)):                # a path cannot be longer than the number of target skills
        nxt = dict(best)
        for mask, steps in best.items():
            for m in masks:
                gain = m & ~mask
                if bin(gain).count('1') >= MIN_NEW and (mask | gain) not in nxt:
                    nxt[mask | gain] = steps + 1
        if nxt == best:
            break
        best = nxt
    covered, steps = max(((bin(m).count('1'), -s) for m, s in best.items()))
    return covered, -steps, full


def report(run=None, as_json=False):
    run = run or run_date()
    fams, want, skills, hours, provider = snapshot(run)
    mit = {k for k in skills if PUBLISH.PROVIDER_PUBLISH.get(provider.get(k, ''), False)}
    whole = set(skills)
    out = []
    for fam in fams:
        tgt = want[fam]
        b_steps, b_cov, b_trace, b_why = builder(tgt, skills, hours, provider, mit)
        w_steps, w_cov, _, _ = builder(tgt, skills, hours, provider, whole)
        o_cov, o_steps, _ = optimum(tgt, skills, mit)
        out.append({'role_family': fam, 'required': len(tgt),
                    'whole_steps': w_steps, 'whole_covered': len(w_cov),
                    'mit_steps': b_steps, 'mit_covered': len(b_cov),
                    'opt_covered': o_cov, 'opt_steps': o_steps,
                    'stopping_reason': b_why,
                    'at_ceiling': o_cov == len(b_cov) and o_steps == b_steps,
                    'path': b_trace})
    return run, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default=None)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    run, out = report(a.run, a.json)
    if a.json:
        print(json.dumps({'run': run, 'families': out}, indent=1))
        return 0
    hdr = f'{"family":34s} {"req":>4s} {"whole":>11s} {"MIT":>11s} {"optimum":>9s}  verdict'
    print(f'path replay, run {run}; rules frozen in reference/path_rules.md')
    print(hdr)
    for r in out:
        verdict = 'at the ceiling' if r['at_ceiling'] else 'STOPS EARLY'
        print(f'{r["role_family"][:34]:34s} {r["required"]:4d} '
              f'{r["whole_covered"]:4d}/{r["whole_steps"]:<2d}st {r["mit_covered"]:4d}/{r["mit_steps"]:<2d}st '
              f'{r["opt_covered"]:4d}/{r["opt_steps"]:<2d}st  {verdict}')
    tot = lambda k: sum(r[k] for r in out)
    print(f'{"total":34s} {tot("required"):4d} {tot("whole_covered"):4d}/{tot("whole_steps"):<2d}st '
          f'{tot("mit_covered"):4d}/{tot("mit_steps"):<2d}st {tot("opt_covered"):4d}/{tot("opt_steps"):<2d}st')
    early = [r for r in out if not r['at_ceiling']]
    print()
    for r in out:
        print(f'{r["role_family"]}: stopped after {r["mit_steps"]} step(s) because {r["stopping_reason"]}')
    print()
    if not early:
        print('every family reaches the coverage the rules allow from the MIT pool: 19 is the ceiling, not an early stop')
    else:
        print(f'{len(early)} family(ies) reach less than the rules allow: '
              + ', '.join(f'{r["role_family"]} ({r["mit_covered"]} vs {r["opt_covered"]})' for r in early))
    return 0


if __name__ == '__main__':
    sys.exit(main())
