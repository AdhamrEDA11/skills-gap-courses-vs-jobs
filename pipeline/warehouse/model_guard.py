"""Model guard: checks the published exports the way Power BI loads them, with no human in the loop.

It extends pipeline/warehouse/verify_model.py (which checks the warehouse) and does not repeat it. This file adds what that one
cannot see, because it reads the CSV files the model loads against the declared contract in reference/model_contract.json
(the latest export, and the newest stored day of every history table):

  A. Model     every relationship: key unique on the one side, no blank keys, zero orphans both ways, no many-to-many;
               every column holds the type the contract declares.
  B. Totals    job totals in every mart equal the run's figure, country totals add up, course totals equal stg_course,
               and the gap index recomputes from its inputs.
  C. Slicers   every slicer dimension reaches at least one mart through a declared relationship, so none is a silent no-op.

The model itself is not described here. The relationships (23 between the 25 sheet tables, and the Date table's one) and the unrelated tables come from pipeline/warehouse/model_rels.py (the
list the diagram and the measure document read), the column types that pipeline/warehouse/export_types.py names come from there, and
reference/model_contract.json holds only the rest: file locations, column lists, and the declared exceptions.

Run:  python pipeline/warehouse/model_guard.py [--expect-jobs N] [--root DIR] [--no-report]
Prints one PASS or FAIL line per check, writes data/exports/model_guard_report.csv and .md, exits 1 on any failure.
Notebook 05 calls run() after the exports are written, so a failed check stops the run before anything is committed.

stg_job is not in the Power BI model and is not published. When data/exports/stg_job.csv exists (in the pipeline) the job
total is taken from it; otherwise from mart_skill_gap.denominator_jobs.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, csv, json, re, argparse, datetime
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
FLOOR = 0.005          # supply floor in the gap index: demand_share / max(supply_share, 0.5%)
JOB_MARTS = [('mart_family_summary', 'jobs_all_sources'), ('mart_source_region', 'jobs'), ('mart_source_family', 'jobs'),
             ('mart_job_mix', 'jobs'), ('mart_country_coverage', 'jobs')]
GAP_MARTS = [('mart_skill_gap', 'denominator_jobs'), ('mart_family_skill_gap', 'family_jobs'), ('mart_country_skill_gap', 'country_jobs')]
import model_rels, export_types, powerbi_star
CHECKERS = {'int': lambda v: int(v), 'float': lambda v: float(v), 'text': lambda v: v,
            'date': lambda v: v if re.fullmatch(r'\d{4}-\d\d-\d\d', v) else (_ for _ in ()).throw(ValueError(v)),
            'timestamp': lambda v: v if re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', v) else (_ for _ in ()).throw(ValueError(v))}


def _read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def declared_type(col, contract_type):
    """export_types.py decides the type of every column it names; the contract decides the others."""
    if col in export_types.INT_COLS:
        return 'int'
    if col in export_types.DATE_COLS:
        return 'date'
    if col in export_types.TS_COLS:
        return 'timestamp'
    if col in export_types.NUM_COLS:
        return 'float'
    return contract_type


def load(root, contract):
    """Return (tables, missing required tables, derived dimensions, stored days). A history table is loaded the way the model
    answers with no date selected: only its newest run date, because the measures are pinned to that day. Derived dimensions are
    built from the exports, as the model builds them."""
    d, missing, derived, days, full = {}, [], [], {}, {}
    for name, t in contract['tables'].items():
        p = root / t['file']
        if p.exists():
            rows = _read(p)
            if name in model_rels.HISTORY_TABLES and rows and 'run_date' in rows[0]:
                days[name] = sorted({r['run_date'] for r in rows})
                newest = days[name][-1]
                full[name] = rows          # every stored day: the relationship checks read this, not the newest block
                rows = [r for r in rows if r['run_date'] == newest]
            d[name] = rows
        elif name in contract['derived_tables']:
            derived.append(name)
        else:
            missing.append(name)
    if 'dim_source' in d and 'dim_catalog' in derived:
        d['dim_catalog'] = [r for r in d['dim_source'] if r.get('kind') == 'course']
    if 'dim_country' in d and 'dim_country_region' in derived:
        d['dim_country_region'] = [{'region_group': v} for v in sorted({r['region_group'] for r in d['dim_country']})]
    if 'mart_source_region' in d and 'dim_source_region' in derived:
        d['dim_source_region'] = [{'region_group': v} for v in sorted({r['region_group'] for r in d['mart_source_region']})]
    if 'mart_family_summary' in d and 'dim_role_family' in derived:
        d['dim_role_family'] = [{'role_family': r['role_family']} for r in d['mart_family_summary']]
    for nm, f in (('dim_employment_type', 'employment_type_dim.csv'), ('dim_work_mode', 'work_mode_dim.csv')):
        if nm in derived and (root / 'reference' / f).exists():
            d[nm] = _read(root / 'reference' / f)
    if (root / 'data' / 'exports' / 'stg_job.csv').exists():
        d['stg_job'] = _read(root / 'data' / 'exports' / 'stg_job.csv')
    return d, missing, derived, days, full



def _bim_counts(root):
    """The built model's own counts, or (None, None) when the .bim has not been built yet."""
    path = root / 'dashboard' / 'model.bim'
    if not path.exists():
        return None, None
    m = json.loads(path.read_text(encoding='utf-8'))['model']
    return len(m['tables']), len(m['relationships'])


def count_conflicts(contract, rels, agg_rels, calc_rels, bim_tables=None, bim_rels=None):
    """Check warehouse inputs and the physical Power BI definition independently."""
    out = []

    def same(name, got, want, what):
        if got is not None and got != want:
            out.append(f'{name} says {got} and {what} is {want}')

    same('expected_tables', contract['expected_tables'], len(contract['tables']),
         'the number of tables the contract lists, which are what data/exports holds')
    same('expected_relationships', contract['expected_relationships'], len(rels),
         'the number of relationships model_rels.py declares between those tables')
    same('model_tables', contract['model_tables'], len(powerbi_star.INPUTS), 'Power BI imports')
    same('model_relationships', contract['model_relationships'], len(list(powerbi_star.relations())),
         'Power BI relationships')
    same('the .bim table count', bim_tables, contract['model_tables'] + contract.get('model_helper_tables', 0),
         'physical model tables, the published imports plus the disconnected helper tables')
    same('the .bim relationship count', bim_rels, contract['model_relationships'], 'physical relationships')
    same('warehouse date links', len(calc_rels), len(model_rels.HISTORY_TABLES) + 2, 'warehouse dated inputs')
    same('aggregate links', len(agg_rels), len(model_rels.AGG_RELS), 'warehouse aggregate relationships')
    return out


def run(root=ROOT, expect_jobs=None):
    root = Path(root)
    contract = json.loads((root / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))
    RELS, UNRELATED, PENDING = model_rels.RELS + model_rels.AGG_RELS, model_rels.UNRELATED, model_rels.PENDING_RELS
    data, missing, derived, days, full = load(root, contract)
    out = []

    def chk(group, name, ok, detail):
        out.append((group, name, 'pass' if ok else 'FAIL', detail))

    G = 'Model definition'
    tabs = {t for r in RELS for t in (r[0], r[2])} | set(UNRELATED)
    chk(G, 'warehouse source relationships are one-to-many', all(r[4] == '*' for r in RELS),
        f'{len(RELS)} source relationships')
    chk(G, 'the publisher covers every warehouse input',
        tabs == set(powerbi_star.TARGET) - {'Date', 'Measures', 'published_manifest'}, f'{len(tabs)} inputs')
    bim_tables, bim_rels = _bim_counts(root)
    conflicts = count_conflicts(contract, model_rels.RELS, model_rels.AGG_RELS, model_rels.CALC_RELS, bim_tables, bim_rels)
    chk(G, 'every count in the contract is the count of what it names', not conflicts,
        '; '.join(conflicts) or f'{contract["expected_tables"]} export tables and their {contract["expected_relationships"]} '
                                f'relationships, {contract["model_tables"]} model tables and their '
                                f'{contract["model_relationships"]} relationships, {bim_tables} tables and {bim_rels} '
                                'relationships in the .bim')
    declared = set(contract['tables']) | set(contract.get('published_aggregates', {}))
    chk(G, 'the contract lists exactly the tables model_rels.py names',
        tabs == declared, f'in model only {sorted(tabs - declared)}; in contract only {sorted(declared - tabs)}')
    pend_files = [t for t in {r[2] for r in PENDING} if (root / 'data' / 'exports' / f'{t}.csv').exists()]
    chk(G, 'pending relationships stay pending only while their tables are unpublished', not pend_files,
        f'{len(PENDING)} pending relationships on {sorted({r[2] for r in PENDING})}' + (f'; EXPORTED NOW, add to RELS and the contract: {pend_files}' if pend_files else '; their tables are not exported yet'))
    chk(G, 'pipeline_run has no dimension relationship: its only one is the Date table, so a day filter reaches it', not any('pipeline_run' in (r[0], r[2]) for r in RELS) and any(r[2] == 'pipeline_run' for r in model_rels.CALC_RELS), f'related to Date only: {[r for r in model_rels.CALC_RELS if r[2] == "pipeline_run"]}')

    G = 'Model files'
    chk(G, 'every model table is a file in the exports or the history store, or a dimension that can be derived', not missing,
        f'{len(contract["tables"]) - len(missing) - len(derived)} files read, {len(derived)} derived because no file exists {derived}' + (f'; MISSING {missing}' if missing else ''))
    if missing:
        return out
    col = lambda t, c: [r[c] for r in data[t]]
    col_all = lambda t, c: [r[c] for r in full.get(t, data[t])]   # a history table: every stored day, not the newest
    num = lambda t, c: sum(float(v) for v in col(t, c) if v != '')

    # ---- A. data types as declared, and no header drift
    G = 'Data types'
    typed_bad = False
    for name, t in contract['tables'].items():
        if name not in data or name in derived:
            continue
        decl = {c: declared_type(c, ty) for c, ty in t['columns'].items()}
        rows = data[name]
        head = list(rows[0].keys()) if rows else []
        extra, absent = [c for c in head if c not in decl], [c for c in decl if c not in head]
        bad = defaultdict(int)
        for r in rows:
            for c, ty in decl.items():
                v = r.get(c, '')
                if v == '':
                    continue
                try:
                    CHECKERS[ty](v)
                except ValueError:
                    bad[c] += 1
        ok = not extra and not absent and not bad
        typed_bad |= bool(bad)
        chk(G, f'{name}: columns and types match the contract and export_types.py', ok,
            f'{len(decl)} columns, {len(rows):,} rows; ' + ('no mismatch' if ok else f'undeclared {extra}, missing {absent}, wrong type {dict(bad)}'))
    if typed_bad or any(r[2] == 'FAIL' and r[0] == 'Data types' for r in out):
        chk('Data types', 'relationship, totals and gap checks need the declared columns and types, so they were not run', False, 'fix the failures above first')
        return out

    # ---- A. relationships (read from model_rels.py)
    G = 'Relationships'
    lookup, blank_ok = set(contract['lookup']), contract['allow_blank_many']
    def _sample(s):   # a few actual keys, so a failure can be diagnosed from the log without the exports
        return ', '.join(repr(v) for v in sorted(s)[:3]) if s else 'none'
    for ot, oc, mt, mc, _ in RELS:
        if ot not in data or mt not in data:   # a table the publisher derives and this machine has no file for
            continue
        label = f'{ot}.{oc} -> {mt}.{mc}'
        ones, manys = col(ot, oc), col_all(mt, mc)
        blank1, blankm = sum(v.strip() == '' for v in ones), sum(v.strip() == '' for v in manys)
        allow_blank = f'{mt}.{mc}' in blank_ok
        dup = len(ones) - len(set(ones))
        s1, sm = set(ones), set(manys) - {''}
        orph_m, orph_o = len(sm - s1), len(s1 - sm)
        orph_rows = sum(1 for v in manys if v != '' and v not in s1)
        chk(G, f'{label}: unique on the one side, no blank keys, no many-to-many, no orphan rows',
            not blank1 and (not blankm or allow_blank) and not dup and not orph_m,
            f'one side {len(ones):,} rows, {dup} repeated keys, {blank1} blank; many side {len(manys):,} rows, {blankm} blank'
            + (' (declared exception: ' + blank_ok[f'{mt}.{mc}'] + ')' if blankm and allow_blank else '') + f', {orph_m} unknown keys ({orph_rows} rows)')
        chk(G, f'{label}: every one-side key is used by the many side' + (' (declared lookup: unused members allowed, counted)' if label in lookup else ''),
            label in lookup or orph_o == 0,
            f'{orph_o} of {len(s1)} one-side keys unused; one side {len(s1)} keys ({_sample(s1)}); '
            f'many side {len(manys):,} rows, {len(sm)} distinct keys ({_sample(sm)}), {blankm} blank'
            + (f'; read over all {len(days[mt])} stored day(s) of {mt}' if mt in full else ''))

    # ---- A2. the course dimension: history names courses a later catalogue may not hold
    G = 'Course dimension'
    if 'dim_course' not in data:
        chk(G, 'dim_course is exported', False, 'data/exports/dim_course.csv is missing')
    else:
        dc = data['dim_course']
        keys = [r['course_key'] for r in dc]
        chk(G, 'dim_course holds one row per course key, no blank keys',
            len(keys) == len(set(keys)) and all(k.strip() for k in keys),
            f'{len(keys):,} rows, {len(keys) - len(set(keys))} repeated, {sum(1 for k in keys if not k.strip())} blank')
        back = [r['course_key'] for r in dc if r['first_seen_run'] > r['last_seen_run']]
        chk(G, 'every dim_course row has first_seen_run on or before last_seen_run', not back,
            f'{len(back)} row(s) backwards' + (f': {_sample(set(back))}' if back else ''))
        have = set(keys)
        named = set()
        for t in ('fact_course_skill', 'fact_family_path'):
            named |= {r['course_key'] for r in full.get(t, []) if r['course_key']}
        miss = sorted(named - have)
        held = sorted({d for t in ('fact_course_skill', 'fact_family_path') for d in days.get(t, [])})
        chk(G, 'every course key named by any stored day of the facts is in dim_course', not miss,
            f'{len(named):,} keys named by {len(held)} stored day(s), {len(miss)} missing' + (f' ({_sample(set(miss))})' if miss else ''))
        cur = {r['course_key'] for r in data.get('stg_course', []) if r.get('course_key')}
        marked = {r['course_key'] for r in dc if r['in_current_run'] == '1'}
        chk(G, 'dim_course holds every course this run collected and marks exactly those as in_current_run',
            cur <= have and marked == cur,
            f'{len(cur):,} collected this run, {len(marked):,} marked, {len(have - cur):,} kept from earlier runs')

    # ---- B. totals
    G = 'Job totals'
    if expect_jobs is not None:
        ref, how = int(expect_jobs), 'given by --expect-jobs'
    elif 'stg_job' in data:
        ref, how = sum(1 for r in data['stg_job'] if r['is_duplicate'] == '0'), 'non-duplicate rows of stg_job'
    else:
        ref, how = max(int(v) for v in col('mart_skill_gap', 'denominator_jobs')), 'mart_skill_gap.denominator_jobs (stg_job is not published)'
    got = {f'{t}.{c}': int(num(t, c)) for t, c in JOB_MARTS}
    bad = {k: v for k, v in got.items() if v != ref}
    chk(G, f'every mart that totals current postings equals {ref:,}', not bad,
        f'reference {ref:,} ({how}); ' + '; '.join(f'{k} {v:,}' for k, v in got.items()))
    vals = sorted(set(col('mart_skill_gap', 'denominator_jobs')))
    chk(G, 'mart_skill_gap.denominator_jobs is one value equal to the reference', vals == [str(ref)], f'values {vals}')
    by = {}
    for t in ('mart_source_region', 'mart_source_family', 'mart_country_coverage'):
        d = defaultdict(int)
        for r in data[t]:
            d[r['source']] += int(r['jobs'])
        by[t] = dict(d)
    same = by['mart_source_region'] == by['mart_source_family'] == by['mart_country_coverage']
    diff = [s for s in by['mart_source_region'] if len({by[t].get(s) for t in by}) > 1]
    chk(G, 'jobs per source agree in source_region, source_family and country_coverage', same,
        f'{len(by["mart_source_region"])} sources' + ('' if same else f'; differ: {diff}'))
    k1, k2 = defaultdict(int), defaultdict(int)
    for r in data['mart_source_region']:
        k1[r['source_kind']] += int(r['jobs'])
    for r in data['mart_job_mix']:
        k2[r['source_kind']] += int(r['jobs'])
    chk(G, 'jobs per board type agree in source_region and job_mix', dict(k1) == dict(k2), '; '.join(f'{k} {v:,}' for k, v in sorted(k1.items())))

    G = 'Country totals'
    cs = data['mart_country_summary']
    bad = [r['country_iso2'] for r in cs if int(r['named_jobs']) + int(r['place_jobs']) != int(r['jobs'])]
    chk(G, 'per country: named + place = jobs', not bad, f'{len(cs)} countries, {len(bad)} differ')
    resolved = int(num('mart_country_summary', 'jobs'))
    unres = sum(int(r['jobs']) for r in data['mart_country_coverage'] if r['country_method'] == 'unresolved')
    single = int(num('mart_country_reach', 'single_jobs'))
    chk(G, 'country_summary jobs = country_reach single_jobs = placed postings in country_coverage', resolved == single == ref - unres,
        f'summary {resolved:,}, reach {single:,}, coverage placed {ref - unres:,}')
    chk(G, 'placed + not placed = the job total', resolved + unres == ref, f'{resolved:,} + {unres:,} = {resolved + unres:,}; total {ref:,}')
    sh = sum(float(r['share_of_all_jobs']) for r in cs)
    chk(G, 'share_of_all_jobs sums to placed / total (rounding allowed)', abs(sh - resolved / ref) < 0.002 + 0.00005 * len(cs), f'{sh:.4f} vs {resolved / ref:.4f}')
    cj = {r['country_iso2']: int(r['jobs']) for r in cs}
    sk = {r['country_iso2']: int(r['country_jobs']) for r in data['mart_country_skill_gap']}
    bad = [c for c, v in sk.items() if cj.get(c) != v]
    chk(G, 'country_skill_gap.country_jobs equals country_summary.jobs for every country it lists', not bad, f'{len(sk)} countries, {len(bad)} differ')

    G = 'Course totals'
    nc = len(data['stg_course'])
    vals = sorted(set(col('mart_skill_gap', 'denominator_courses')))
    chk(G, 'mart_skill_gap.denominator_courses equals the rows of stg_course', vals == [str(nc)], f'stg_course {nc:,}; all_courses {vals}')
    per = defaultdict(set)
    for r in data['fact_course_skill']:
        per[r['skill_id']].add(r['course_key'])
    bad = [r['skill'] for r in data['mart_skill_gap'] if len(per.get(r['skill_id'], ())) != int(r['courses'])]
    chk(G, 'courses per skill in mart_skill_gap equals the distinct courses in fact_course_skill', not bad,
        f'{len(data["mart_skill_gap"])} skills, {len(bad)} differ {bad[:3]}')
    bysrc = defaultdict(int)
    for r in data['stg_course']:
        bysrc[r['source']] += 1
    chk(G, 'every course source is a catalog and every catalog has courses', set(bysrc) == {r['source'] for r in data['dim_catalog']},
        f'{len(bysrc)} catalogs: ' + ', '.join(f'{k} {v:,}' for k, v in sorted(bysrc.items())))
    mx = {r['skill']: int(r['courses']) for r in data['mart_skill_gap']}
    bad = {t: sum(1 for r in data[t] if mx.get(r['skill']) != int(r['courses'])) for t in ('mart_family_skill_gap', 'mart_country_skill_gap')}
    chk(G, 'courses per skill are the same in all three gap marts (supply is global)', not any(bad.values()), f'differences {bad}')

    G = 'Gap index'
    for t, den in GAP_MARTS:
        n_bad, worst = 0, 0.0
        for r in data[t]:
            d = int(r[den])
            ds, ss = (int(r['jobs']) / d if d else 0), int(r['courses']) / nc
            gap = ds / max(ss, FLOOR)
            err = abs(gap - float(r['gap_index']))
            worst = max(worst, err)
            if abs(ds - float(r['demand_share'])) > 0.00006 or abs(ss - float(r['supply_share'])) > 0.00006 or err > 0.011 + 0.0002 * gap:
                n_bad += 1
        chk(G, f'{t}: demand_share, supply_share and gap_index recompute from jobs, courses and the 0.5% floor', n_bad == 0,
            f'{len(data[t]):,} rows, {n_bad} differ, largest gap_index difference {worst:.4f}')

    G = 'Daily history'
    sd = data['skill_daily']
    days = sorted({r['run_date'] for r in sd})
    per = defaultdict(int)
    for r in sd:
        per[(r['run_date'], r['skill_id'])] += 1
    chk(G, 'skill_daily has one row per skill per run date', max(per.values()) == 1, f'{len(sd):,} rows, {len(days)} run dates {days[0]} to {days[-1]}, {sum(v > 1 for v in per.values())} repeated (date, skill)')
    n_sk = len(data['dim_skill'])
    short = [d for d in days if sum(1 for r in sd if r['run_date'] == d) != n_sk]
    chk(G, 'every run date lists every skill in dim_skill', not short, f'{n_sk} skills; dates with another count: {short}')
    idn = {r['skill_id']: r['skill'] for r in data['dim_skill']}
    wrong = sum(1 for r in sd if idn.get(r['skill_id']) != r['skill'])
    chk(G, 'skill_daily.skill_id and skill name agree with dim_skill on every row', wrong == 0, f'{len(sd):,} rows, {wrong} disagree')
    last = {r['skill_id']: r for r in sd if r['run_date'] == days[-1]}
    ms = {r['skill_id']: r for r in data['mart_skill_gap']}
    diff = [k for k in ms if k not in last or any(last[k][a] != ms[k][b] for a, b in (('jobs', 'jobs'), ('denominator_jobs', 'denominator_jobs'), ('courses', 'courses'), ('denominator_courses', 'denominator_courses'), ('demand_share', 'demand_share'), ('supply_share', 'supply_share')))]
    chk(G, 'the latest run date in skill_daily equals mart_skill_gap, skill by skill', not diff, f'latest {days[-1]}, {len(ms)} skills, {len(diff)} differ {diff[:3]}')
    qs = {r['run_quality'] for r in sd}
    odd = sorted(qs - {'full', 'degraded', 'unknown'})
    bad_q = [d for d in days if len({r['run_quality'] for r in sd if r['run_date'] == d}) != 1]
    chk(G, 'run_quality is one of full, degraded, unknown, and one value per run date (trend measures use only "full")', not odd and not bad_q,
        'per date: ' + ', '.join(f"{d} {next(r['run_quality'] for r in sd if r['run_date'] == d)}" for d in days) + (f'; unexpected {odd}' if odd else '') + (f'; mixed on {bad_q}' if bad_q else ''))
    runs = sorted({r['run_date'] for r in data['pipeline_run']})
    chk(G, 'the latest skill_daily run date is the run date of pipeline_run', runs == [days[-1]], f'pipeline_run {runs}, skill_daily latest {days[-1]}')
    ts_by_run = defaultdict(set)
    for r in data['pipeline_run']:
        if r.get('run_ts'):
            ts_by_run[r['run_date']].add(r['run_ts'])
    split_ts = sorted(d for d, s in ts_by_run.items() if len(s) != 1)
    chk(G, 'each run carries one UTC instant on every row of pipeline_run, not a per-row time', not split_ts,
        f'{len(ts_by_run)} run date(s), one instant each' if not split_ts else f'more than one instant on {split_ts}')
    import datetime as _dt
    gaps = [(a, b) for a, b in zip(days, days[1:]) if (_dt.date.fromisoformat(b) - _dt.date.fromisoformat(a)).days > 1]
    chk(G, 'run dates have no missing day inside the range (a gap shows as a flat stretch on a date axis)', not gaps, 'no gap' if not gaps else f'gaps: {gaps}')

    # ---- B2. the stored days: the model reads these files, so the days they hold are part of the model
    G = 'Stored days'
    import history_tables
    hd = root / 'data' / 'history'
    files, bad_col, bad_date, days_held = [], [], [], {}
    for t in model_rels.HISTORY_TABLES:
        f = hd / f'{t}.csv'
        if not f.exists():
            bad_col.append(f'{t}: no file')
            continue
        rows = _read(f)
        if not rows or list(rows[0])[:1] != ['run_date']:
            bad_col.append(f'{t}: run_date is not the first column')
            continue
        files.append(t)
        bad = [r['run_date'] for r in rows if not re.fullmatch(r'\d{4}-\d\d-\d\d', r['run_date'])]
        if bad:
            bad_date.append(f'{t}: {len(bad)} rows')
        days_held[t] = sorted({r['run_date'] for r in rows})
    chk(G, f'all {len(model_rels.HISTORY_TABLES)} history tables are stored with run_date as the first column', not bad_col,
        '; '.join(bad_col) or f'{len(files)} files, {sum(len(v) for v in days_held.values()):,} day-blocks')
    chk(G, 'every stored run_date is a real date', not bad_date, '; '.join(bad_date) or 'every row carries yyyy-mm-dd')
    rel = {r[2] for r in model_rels.CALC_RELS if r[0] == 'Date'}
    chk(G, 'every history table is related to the Date table on run_date, so a Date filter reaches it',
        set(model_rels.HISTORY_TABLES) <= rel, f'{len(rel)} Date relationships; missing {sorted(set(model_rels.HISTORY_TABLES) - rel)}')
    # course_day is the archive's day index and the archive rebuild writes it, starting when this run finishes. Requiring
    # it to hold the newest run date would fail every fresh-day run before the rebuild that fills it could ever fire, and a
    # failing run never fires the rebuild: on 19 December 2026 the 06:15 run died at this check with
    # "newest run 2026-12-19; stale: ['course_day']" while the day's own tables were complete. It may sit one day behind
    # the newest run and no further; two days is a rebuild that has stopped, and that is what this check is for.
    def _days_behind(day):
        return (_dt.date.fromisoformat(runs[0]) - _dt.date.fromisoformat(day)).days
    LAG_ONE_DAY = {'course_day'}
    # Extra course snapshots must never substitute for a missing publication day.
    asof = {t: [d for d in held if d <= runs[0]] if t == 'course_day' else held
            for t, held in days_held.items()}
    stale = [t for t in files if not asof[t] or (asof[t][-1] != runs[0]
             and not (t in LAG_ONE_DAY and _days_behind(asof[t][-1]) == 1))]
    lagging = [t for t in files if t not in stale and asof[t][-1] != runs[0]]
    chk(G, 'the newest stored day is the run date of the exports (history is not stale)', not stale,
        f'newest run {runs[0]}; ' + (f'stale: {stale}' if stale else
                                    (f'every history table holds it, except {lagging}, which the rebuild that follows '
                                     f'this run writes' if lagging else 'every history table holds it')))
    first_complete = max(v[0] for v in days_held.values() if v)
    early = [d for d in days if d < first_complete]
    full_early = [d for d in early if all(d in days_held[t] for t in days_held)]
    chk(G, 'the complete window starts when every history input is available',
        not full_early, f'starts {first_complete}; {len(early)} earlier day(s), every one missing at least one table'
        if not full_early else f'{len(full_early)} earlier day(s) hold every table but would not be selectable: {full_early}')
    late = {t: [d for d in v if d >= first_complete and d not in days
                and not (t == 'course_day' and d > runs[0])] for t, v in days_held.items()}
    late = {t: v for t, v in late.items() if v}
    chk(G, 'no history table holds a day on or after the Date table starts that the Date table cannot reach', not late,
        f'{late}' if late else f'Date covers {len(days) - len(early)} of {len(days)} stored days, from {first_complete}')
    # At this stage the CSVs of the current run precede the publication.
    # Validate the actual calendar generator against independent source sets.
    source_days = {t: set(ds) for t, ds in days_held.items()}
    for table in ('skill_daily', 'pipeline_run'):
        source_days[table] = {row['run_date'] for row in powerbi_star.read(hd / (table + '.csv'))}
    dated = {f for d, key, f, fk, _ in powerbi_star.relations(root) if d == 'dim_date' and fk == 'run_date'}
    required = set(model_rels.HISTORY_TABLES) | {'skill_daily', 'pipeline_run'}
    absent = {t for t in required if powerbi_star.TARGET.get(t) not in dated | {'dim_date'}}
    chk(G, 'each historical input maps to the imported calendar or a dated fact',
        not absent and required == set(source_days), f'missing {sorted(absent | (required - source_days.keys()))}')
    if not bad_col and not bad_date and all(source_days.values()):
        # Supply each distinct date once, preserving course_day amounts.
        def calendar_input(name):
            if name == 'course_day':
                return powerbi_star.read(hd / 'course_day.csv')
            return ({'run_date': d} for d in source_days[name])
        projected = list(powerbi_star.calendar(calendar_input, required))
        all_dates = {r['Date'] for r in projected}
        covered = {r['Date'] for r in projected if r['complete_day']}
        chk(G, 'dim_date spans all inputs and flags exactly the fully covered dates',
            set.union(*source_days.values()) <= all_dates and covered == set.intersection(*source_days.values()),
            f'{len(all_dates)} calendar dates, {len(covered)} complete')
    over = {t: len(v) for t, v in days_held.items() if len(v) > history_tables.window(t)}
    chk(G, f'every history file holds at most its own window of run dates (a year for the run logs and the summary marts, '
           f'{history_tables.KEEP_DAYS_HEAVY} days for the {len(history_tables.HEAVY)} drill tables)',
        not over, f'over the window: {over}' if over else f'largest {max((len(v) for v in days_held.values()), default=0)} days; {history_tables.windows()}')
    bad_day = []
    for d in days_held.get('mart_skill_gap', []):
        hdr, body = history_tables.read('mart_skill_gap')[0], history_tables.read_day('mart_skill_gap', d)
        rows_d = [[r[c] for c in hdr] for r in body]
        if not history_tables.gap_recomputes(hdr, rows_d):
            bad_day.append(d)
    chk(G, 'on every stored day, mart_skill_gap demand_share, supply_share and gap_index recompute from jobs and courses at the 0.5% floor',
        not bad_day, f'{len(days_held.get("mart_skill_gap", []))} days, {len(bad_day)} do not recompute {bad_day}')

    # ---- C. slicers: one per dimension of the model; it filters only what a chain of relationships reaches from the dimension
    G = 'Slicers'
    down = defaultdict(list)
    for ot, oc, mt, mc, _ in RELS:
        down[ot].append(mt)
    dims = sorted({r[0] for r in RELS if r[0].startswith('dim_')})
    # course_day is the day index the Date table starts from: it carries no measure and no slicer has anything to
    # filter on it, the same as the run log.
    measured = sorted(t for t in tabs if not t.startswith('dim_') and t not in ('pipeline_run', 'course_day'))
    dpr = contract['declared_partial_reach']
    reached_by = defaultdict(list)
    for dim in dims:
        seen, todo = set(), [dim]
        while todo:
            for m in down[todo.pop()]:
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        reach = sorted(t for t in seen if not t.startswith('dim_'))
        for t in reach:
            reached_by[t].append(dim)
        notr = sorted(set(measured) - set(reach))
        decl = dpr.get(dim, {})
        same = notr == sorted(decl.get('not_reached', []))
        if not reach:
            ok, note = bool(decl.get('reaches_nothing')), 'REACHES NOTHING' + (' (declared exception: ' + decl['reaches_nothing'] + ')' if decl.get('reaches_nothing') else '')
        else:
            ok, note = same, f'reaches {len(reach)} of {len(measured)} tables'
        chk(G, f'{dim} slicer reaches at least one table; tables it does not reach match the declared list', ok,
            f'{note}' + (f'; does not reach {len(notr)} (declared: {decl.get("reason", "")})' if notr and same else '')
            + ('' if same else f'; NOT AS DECLARED: actual unreached {notr}, declared {sorted(decl.get("not_reached", []))}'))
    orphan_t = [t for t in measured if not reached_by[t]]
    chk(G, 'every mart and fact table is reached by at least one slicer', not orphan_t, f'{len(measured) - len(orphan_t)} of {len(measured)} tables reached' + (f'; unreached: {orphan_t}' if orphan_t else ''))
    return out


def report(res, path_csv=None, path_md=None):
    bad = [r for r in res if r[2] == 'FAIL']
    skp = [r for r in res if r[2] == 'SKIP']
    if path_csv:
        with open(path_csv, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['group', 'check', 'result', 'detail'])
            w.writerows(res)
    if path_md:
        L = ['# Model guard report', '', f'{len(res) - len(bad) - len(skp)} passed, {len(bad)} failed, {len(skp)} skipped of {len(res)} checks.', '',
             '| Result | Group | Check | Numbers |', '|---|---|---|---|']
        L += [f'| {r[2]} | {r[0]} | {r[1]} | {r[3]} |' for r in sorted(res, key=lambda r: r[2] != 'FAIL')]
        Path(path_md).write_text('\n'.join(L) + '\n', encoding='utf-8')
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--expect-jobs', type=int, default=None)
    ap.add_argument('--no-report', action='store_true')
    a = ap.parse_args(argv)
    root = Path(a.root)
    res = run(root, a.expect_jobs)
    for g, n, r, d in res:
        print(f'{r.upper() if r != "pass" else "PASS":4} | {g} | {n} | {d}')
    exp = root / 'data' / 'exports'
    bad = report(res, None if a.no_report else exp / 'model_guard_report.csv', None if a.no_report else exp / 'model_guard_report.md')
    skp = sum(r[2] == 'SKIP' for r in res)
    print(f'{len(res) - len(bad) - skp} of {len(res)} checks passed, {len(bad)} failed, {skp} skipped')
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
