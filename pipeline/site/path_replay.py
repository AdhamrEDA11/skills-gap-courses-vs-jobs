import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Replay the coverage-path builder, and the two proposed changes, from one frozen snapshot.

The question: fact_family_path's 19 rows and 45 covered target skills are not the best the MIT-only pool allows. The
rules are frozen in reference/path_rules.md; every build here uses exactly those rules, and the two changes the parent
asked for are recorded there as variants rather than only in commits.

Three builds, all on the same run's committed files:

  current            greedy pick, a step must bring two uncovered target skills (the baseline that built the table up
                     to 10 December 2026; the notebook no longer applies it)
  relaxed stop       greedy pick, a step must bring one uncovered target skill, then the leave-one-out post-pass
                     (what notebooks/05_marts.ipynb applies today, and the only build the gate compares against)
  relaxed + search   the exact search under the relaxed stop rule: maximum coverage, then fewest steps (a yardstick
                     for step count, never an expectation: the shipped builder does not minimise steps)

  python pipeline/site/path_replay.py            the comparison table
  python pipeline/site/path_replay.py --json     the same numbers
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import publish as PUBLISH

HIST = ROOT / 'data' / 'history'
PUB = ROOT / 'data' / 'published'
EXP = ROOT / 'data' / 'exports'   # carries the course text; the published copy drops description
MIN_JOBS = 30
TOP_REQUIRED = 12
MIN_DEMAND_SHARE = 0.08
MIN_SKILL_JOBS = 5
MIN_NEW = 2                 # today's stop rule: a step must bring at least two uncovered target skills
NO_HOURS = 9999


def rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def run_date():
    days = set()
    for name in ('mart_family_summary', 'mart_family_skill_gap', 'fact_course_skill'):
        days |= {r['run_date'] for r in rows(HIST / f'{name}.csv')}
    return max(days)


def ranked_targets(targets, limit=TOP_REQUIRED):
    # SQL uses BIN2 on skill names, so both sides use ordinal order, not a locale-specific collation or numeric ID.
    return {sid for _, _, sid in sorted(targets, key=lambda t: (-t[0], t[1]))[:limit]}


def snapshot(run):
    """Everything the builder reads, from one run: families, targets, course skills, hours, and the publish switch."""
    # ordinal order, the same sequence the notebook's "order by role_family" produces for these ASCII names: it only
    # fixes the order families are reported in, and nothing downstream reads a position
    fams = sorted({r['role_family'] for r in rows(HIST / 'mart_family_summary.csv')
                   if r['run_date'] == run and int(float(r['jobs_all_sources'] or 0)) >= MIN_JOBS
                   and r['role_family'] != 'Other / unclassified'})
    dim = {r["skill_id"]: r for r in rows(PUB / "dim_skill.csv")}
    targets = defaultdict(list)
    for r in rows(HIST / 'mart_family_skill_gap.csv'):
        if r['run_date'] != run or str(r['is_soft_skill']) not in ('0', '0.0'):
            continue
        demand = Decimal(r['demand_share'] or '0')
        if demand < Decimal(str(MIN_DEMAND_SHARE)) or int(float(r['jobs'] or 0)) < MIN_SKILL_JOBS:
            continue
        sid = r['skill_id']
        targets[r['role_family']].append((demand, r.get('skill') or dim[sid]['skill'], sid))
    want = {}
    for fam in fams:
        want[fam] = ranked_targets(targets[fam])
    soft = {r['skill_id'] for r in dim.values() if str(r['is_soft_skill']) in ('1', '1.0')}
    # A course may only carry a skill its own words evidence (pipeline/site/path_evidence.py), which is the rule the builder
    # applies. Without it here the replay and the table disagree about which courses are eligible, and the structure check
    # reports the table as internally inconsistent when it is the replay that is reading a different rule: on 11 December
    # 2026 that stopped a run at the row-loss gate with 28 faults whose covered_after lagged the rows by one or two.
    import path_evidence as _PE
    _AL, _ORD = _PE.aliases(), _PE.ordinary()
    _text = {}
    for _folder in (EXP, PUB):
        _p = _folder / 'stg_course.csv'
        if _p.exists():
            for _r in rows(_p):
                _text.setdefault(_r['course_key'], (_r.get('title') or '',
                                                    ' '.join(x for x in (_r.get('description'), _r.get('topics')) if x)))
    # The evidenced map this run's builder actually used, when it wrote one. It has to come from the run: stg_course's
    # export drops description (pipeline/warehouse/export_types.py drop_course_description), so a pair whose evidence is a
    # multi-word alias in the description cannot be re-derived from the export, and re-deriving from what is left
    # rejected 131 pairs across 14 families on 11 December 2026 and stopped the run at the row-loss gate. The title-level
    # rule is still checked from outside, in evidence_faults().
    _rec = EXP / 'path_evidence.csv'
    recorded = {(r['course_key'], r['skill_id']) for r in rows(_rec)} if _rec.exists() else None
    skills = defaultdict(set)
    for r in rows(HIST / 'fact_course_skill.csv'):
        if r['run_date'] == run and r['skill_id'] not in soft:
            _t, _b = _text.get(r['course_key'], ('', ''))
            if recorded is not None:
                # the run's own map decides; this loop only narrows it to this run's rows and to non-soft skills
                if (r['course_key'], r['skill_id']) in recorded:
                    skills[r['course_key']].add(r['skill_id'])
            elif _PE.evidences(dim[r['skill_id']]['skill'], _t, f'{_t}. {_b}', _AL, _ORD):
                skills[r['course_key']].add(r['skill_id'])
    hours = {r['course_key']: (float(r['duration_hours']) or NO_HOURS) if r['duration_hours'] else NO_HOURS
             for r in rows(PUB / 'stg_course.csv')}
    provider = {r['course_key']: r['source'] for r in rows(PUB / 'stg_course.csv')}
    for key in skills:
        provider.setdefault(key, key.split(':')[0])
    return fams, want, dict(skills), hours, provider


def evidence_faults(exp=None, pub=None, run=None):
    """Faults in the exported evidence map, using the evidence policy for the run.

    New runs require title evidence or a documented exact topic in the export. For older runs the map carries
    description-level evidence the export cannot reproduce. That historical evidence is
    trusted. The title-level rule is not: for every pair the map claims, the title either carries the skill by the same
    rules evidences() applies, or says nothing about it (not a contradiction - the evidence may be in the description),
    or carries only words this repository has ruled out for that skill. That last case is the map claiming evidence the
    title contradicts, and it is what stops a builder that over-reaches into a course title."""
    exp = Path(exp or EXP)
    pub = Path(pub or PUB)
    path = exp / 'path_evidence.csv'
    if not path.exists():
        return []
    import path_evidence as PE
    am, om = PE.aliases(), PE.ordinary()
    dim = {r['skill_id']: r['skill'] for r in rows(pub / 'dim_skill.csv') if r.get('skill')}
    title, topics = {}, {}
    for folder in (exp, pub):
        f = folder / 'stg_course.csv'
        if f.exists():
            for r in rows(f):
                title.setdefault(r['course_key'], r.get('title') or '')
                topics.setdefault(r['course_key'], r.get('topics') or '')
    faults = []
    for r in rows(path):
        key, sid = r['course_key'], r['skill_id']
        skill = dim.get(sid)
        if skill is None:
            faults.append(f'{key}: the exported evidence map names skill {sid}, which the published dim_skill does not hold')
            continue
        if run and run >= PE.TITLE_RULE_START:
            if not PE.path_supports(skill, title.get(key, ''), topics.get(key, ''), key, am, om):
                faults.append(f'{key}: {skill!r} is not supported by the course title or the documented MIT topic exception')
            continue
        banned = PE.contradicted_by_title(skill, title.get(key, ''), am, om)
        if banned:
            faults.append(f'{key}: the exported evidence map credits {skill!r} to a course whose title carries only '
                          f'{banned!r}, a word this repository ruled out for that skill')
    return faults


def builder(want, skills, hours, pool, min_new):
    """The notebook's greedy rule, step for step, with the stop rule as a parameter."""
    cov, path = set(), []
    while True:
        cand = {k: skills[k] & want for k in pool if k in skills and (skills[k] & want) - cov}
        if not cand:
            return len(cov), len(path), path, 'no eligible course brings a target skill that is not covered'
        best = max(sorted(cand), key=lambda k: (len(cand[k] - cov), -hours.get(k, NO_HOURS)))
        gain = cand[best] - cov
        if len(gain) < min_new:
            left = [k for k in cand if (cand[k] - cov)]
            return len(cov), len(path), path, (f'the best candidate adds {len(gain)} uncovered target skill(s), under '
                                               f'{min_new}; {len(left)} eligible course(s) could still add one')
        cov |= gain
        path.append(best)


def prune(path, skills, want):
    """Leave-one-out on the builder's own output: drop any step whose removal leaves coverage unchanged, repeat until
    none can go. Coverage and the objective are untouched; only padding leaves. Order of the kept steps is preserved."""
    path = list(path)
    def cover(ks):
        got = set()
        for k in ks:
            got |= skills[k] & want
        return got
    full = len(cover(path))
    changed = True
    while changed:
        changed = False
        for i in range(len(path)):
            rest = path[:i] + path[i + 1:]
            if len(cover(rest)) == full:
                path, changed = rest, True
                break
    return path


def search(want, skills, pool, min_new):
    """Exact: maximum coverage where every step adds >= min_new uncovered target skills, then fewest steps.

    Returns (covered, steps, path). The path is one sequence that reaches that coverage in that many steps."""
    ids = sorted(want)
    bit = {s: 1 << i for i, s in enumerate(ids)}
    masks = {}
    for k in sorted(pool):
        if k in skills:
            m = sum(bit[s] for s in skills[k] & want if s in bit)
            if m:
                masks.setdefault(m, k)          # one course per distinct mask is enough: the mask is all that matters
    best = {0: (0, None, None)}                 # covered mask -> (steps, previous mask, course)
    frontier = {0: 0}
    for _ in range(len(ids)):
        nxt = {}
        for mask, steps in frontier.items():
            for m, course in masks.items():
                gain = m & ~mask
                if bin(gain).count('1') >= min_new and (mask | gain) not in best:
                    best[mask | gain] = (steps + 1, mask, course)
                    nxt[mask | gain] = steps + 1
        if not nxt:
            break
        frontier = nxt
    mask, steps = max(((m, v[0]) for m, v in best.items()), key=lambda x: (bin(x[0]).count('1'), -x[1]))
    path, m = [], mask
    while best[m][2] is not None:
        path.append(best[m][2])
        m = best[m][1]
    return bin(mask).count('1'), steps, list(reversed(path))


def build(fam, want, skills, hours, pool, min_new, pick):
    if pick in ('greedy', 'greedy+prune'):
        covered, steps, path, why = builder(want, skills, hours, pool, min_new)
        if pick == 'greedy+prune':
            path = prune(path, skills, want)
            steps = len(path)
    else:
        covered, steps, path = search(want, skills, pool, min_new)
        why = f'the search reached {covered} of {len(want)} target skills in {steps} step(s)'
    got = set()
    for k in path:
        got |= skills[k] & want
    unused = [k for k in pool if k in skills and (skills[k] & want) - got]
    # padding: could a step be dropped and leave the same coverage? (the search minimises steps, so this must be no)
    droppable = 0
    for i in range(len(path)):
        without = set()
        for j, k in enumerate(path):
            if j != i:
                without |= skills[k] & want
        if len(without) == len(got):
            droppable += 1
    return {'role_family': fam, 'required': len(want), 'covered': covered, 'steps': steps,
            'unused_eligible': len(unused), 'droppable_steps': droppable, 'why': why, 'path': path}


def report(run=None):
    run = run or run_date()
    fams, want, skills, hours, provider = snapshot(run)
    mit = {k for k in skills if PUBLISH.PROVIDER_PUBLISH.get(provider.get(k, ''), False)}
    whole = set(skills)
    builds = [('current', 2, 'greedy'), ('relaxed stop', 1, 'greedy'), ('relaxed + search', 1, 'search')]
    out = {}
    for label, min_new, pick in builds:
        out[label] = {'min_new': min_new, 'pick': pick, 'families': []}
        for fam in fams:
            r = build(fam, want[fam], skills, hours, mit, min_new, pick)
            r['whole_steps'] = builder(want[fam], skills, hours, whole, min_new)[1]
            r['opt_covered'], r['opt_steps'], _ = search(want[fam], skills, mit, 1)
            out[label]['families'].append(r)
        out[label]['rows'] = sum(f['steps'] for f in out[label]['families'])
        out[label]['covered'] = sum(f['covered'] for f in out[label]['families'])
        out[label]['required'] = sum(f['required'] for f in out[label]['families'])
        out[label]['unused'] = sum(f['unused_eligible'] for f in out[label]['families'])
        out[label]['droppable'] = sum(f['droppable_steps'] for f in out[label]['families'])
    return run, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default=None)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    run, out = report(a.run)
    labels = list(out)
    if a.json:
        print(json.dumps({'run': run, 'builds': out}, indent=1))
        return 0
    print(f'path replay, run {run}; rules frozen in reference/path_rules.md, the two variants recorded there')
    print()
    print(f'{"family":32s} {"req":>3s} ' + ''.join(f'{l:>20s}' for l in labels))
    for i, fam in enumerate(f['role_family'] for f in out[labels[0]]['families']):
        cells = ''.join(f'{out[l]["families"][i]["covered"]:3d}/{out[l]["families"][i]["steps"]:<2d} steps{"":>6s}'
                        for l in labels)
        print(f'{fam[:32]:32s} {out[labels[0]]["families"][i]["required"]:3d} {cells}')
    print()
    for field, label in (('rows', 'rows in fact_family_path'), ('covered', 'target skills covered'),
                         ('required', 'target skills to cover'), ('unused', 'eligible courses unused at the stop'),
                         ('droppable', 'steps that could be dropped without losing coverage')):
        print(f'{label:48s} ' + ''.join(f'{out[l][field]:>20d}' for l in labels))
    print(f'{"whole-catalogue rows, for reference":48s} ' + ''.join(
        f'{sum(f["whole_steps"] for f in out[l]["families"]):>20d}' for l in labels))
    print()
    for l in labels:
        b = out[l]
        below = [f['role_family'] for f in b['families'] if f['covered'] < f['opt_covered']]
        print(f'{l}: {b["rows"]} rows, {b["covered"]} of {b["required"]} target skills, '
              f'{b["unused"]} eligible courses still unused, '
              f'{len(below)} family(ies) below the optimum' + (f' ({", ".join(below)})' if below else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
