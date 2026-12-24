"""The run's figures in one place: what the documents quote, and what the checks compare them against.

The four documents that describe the run quote its totals in prose, typed by hand, so each run left them further
behind: on 9 Dec 2026 `docs/Dashboard-Page-Spec.md` still quoted an earlier run's current-postings and course
figures while the run held larger ones, and nothing compared the two. This module is the other side of that comparison. Every
figure is read from a file the run writes (data/history/ and docs/Page1-Numbers.md), so no figure is typed twice.

  python pipeline/warehouse/run_manifest.py            print the manifest as JSON
  python pipeline/warehouse/run_manifest.py --write     also write data/history/run_manifest.json, the record of the run

Two routes to the same total are compared here, and a disagreement stops the run: the postings total is
mart_country_reach/mart_country_coverage on one side and the page-1 numbers on the other. A manifest built from two
files that disagree is worse than no manifest, because every document would then be checked against a coin toss.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import publish                                        # the same absence list and the same publish switch, so the
                                                      # count the documents quote is the one publish.py will write
import model_rels                                     # HISTORY_TABLES: which files the model reads from data/history
import gate_tally as GT                               # one definition of a gate that passed, shared with the site

# The tables the model reads from data/history: one block of rows per run date. skill_daily and pipeline_run take no
# Date relationship, so they are not in model_rels.HISTORY_TABLES, but their files are history files and that is
# where the model reads them, so their row count is every stored day too.
HISTORY = set(model_rels.HISTORY_TABLES) | {'skill_daily', 'pipeline_run'}
RECORD = ROOT / 'data' / 'history' / 'run_manifest.json'
FIGURES = __import__('re').compile(r'\b\d{1,3}(?:,\d{3})+\b|\b\d+(?:\.\d+)?%')   # the shape of a figure a document quotes
WORDS = {n: w for n, w in zip(range(0, 21), 'zero one two three four five six seven eight nine ten eleven twelve '
                                  'thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split())}
REASONS = ('multiple_countries', 'unrecognised', 'region_only', 'remote_only', 'no_text', 'region_and_country')


def _rows(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def _int(value):
    return int(str(value).replace(',', '').strip())


def _int_or_none(value):
    """An int, or None when the field is empty. A source that reports no total is a fact, not a zero."""
    text = str('' if value is None else value).replace(',', '').strip()
    return int(text) if text else None


def job_store_note(hist, run, path=None):
    """The job store's count for the day against this run's pull, when a re-run left them disagreeing.

    pipeline/collect/job_store_load.py keeps the first load of a day and does not reload it, so a re-run commits a later
    collection while the store holds the earlier one. It writes both counts to data/history/job_store_day.json; this
    carries them into the run's record so the disagreement is visible to a reader of data/history/run_manifest.json, and
    not only in a log. None when the file is another day's or the two counts agree.
    """
    p = Path(path) if path else Path(hist) / 'job_store_day.json'
    try:
        note = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if str(note.get('run_date') or '') != str(run) or not note.get('difference'):
        return None
    return {'store_rows': int(note['store_rows']), 'pulled_rows': int(note['pulled_rows']),
            'difference': int(note['difference']), 'note': str(note.get('note') or '')}


def _page1(path):
    """{('KPI 1.1', 'Current postings'): '<the run's figure>'} from the table Page1-Numbers.md carries, which the run writes."""
    rows = {}
    source = Path(path)
    if not source.exists():
        # The page-one numbers document was retired on 24 December 2026, so there is no table to read: the manifest
        # carries the run's own figures and the second route through the document is simply not available.
        return rows
    for line in source.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line.startswith('|') or line.startswith('|---') or line.startswith('| Area'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if len(cells) >= 3:
            rows[(cells[0], cells[1])] = cells[2]
    return rows


def _model(root):
    """The model's own counts, read from the .bim the run builds. A document that says how many tables or measures the
    model has is describing this file, so this file is where the number comes from."""
    import json as _json
    path = root / 'dashboard' / 'model.bim'
    m = _json.loads(path.read_text(encoding='utf-8'))['model']
    date = sum(1 for r in m['relationships'] if 'Date' in (r.get('fromTable'), r.get('toTable')))
    return dict(model_data_tables=len(m['tables']) - 2,     # less the calculated Date table and Measures
                model_tables=len([t for t in m['tables'] if t['name'] not in ('Date', 'Measures')]),  # counted from the .bim,
                                                                                    # not typed: the -3 that stood
                                                                                    # here counted a published_manifest
                                                                                    # table the model no longer has
                model_tables_total=len(m['tables']),
                model_relationships=len(m['relationships']) - date,
                model_date_relationships=date,
                model_relationships_total=len(m['relationships']),
                model_measures=sum(len(t.get('measures', [])) for t in m['tables']))


def _pages(root):
    return len(sorted((root / 'site').glob('p[0-9]*.html')))


def _tests(root):
    """How many plain-script tests the repository holds, and how many the workflow names."""
    import re as _re
    held = len(sorted((root / 'tests').glob('test_*.py')))
    wf = root / '.github' / 'workflows' / 'daily.yml'
    named = set()
    if wf.exists():
        text = wf.read_text(encoding='utf-8')
        named = set(_re.findall(r'tests/(test_[a-z0-9_]+)\.py', text))       # a test named on its own line
        for line in text.splitlines():
            hit = _re.search(r'for t in ([^;]+);', line)                     # or one the loop runs
            if hit:
                named.update(_re.findall(r'\b(test_[a-z0-9_]+)\b', hit.group(1)))
    return held, len(named)


def _families(root):
    """The role families the rules name, and the rows the dimension carries (named plus the unclassified bucket)."""
    rows = _rows(root / 'reference' / 'role_families.csv')
    names = {r['family'] for r in rows}
    return len(names - {'Other / unclassified'}), len(names)


def _count(path):
    with open(path, encoding='utf-8') as fh:
        return sum(1 for _ in fh) - 1


CONTRACT = ROOT / 'reference' / 'model_contract.json'


def _declared(root):
    """The tables a document may quote a row count for, from the one declaration of the model.

    reference/model_contract.json is where the model is defined; build_load_docs reads it for the columns, the diagram and
    the guard read it too. Reading it here is what makes the key set declared instead of discovered: before 11 December
    2026 this function globbed data/published and data/history, so any file that appeared on either path became a figure a
    document was allowed to state, with nobody having decided that it should be one.
    """
    contract = json.loads((root / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))
    return list(contract['tables']), list(contract.get('published_aggregates', ()))


def _source(root, table):
    """The file the model loads this run: the stored history for a history table, this run's export for everything else."""
    folder = 'history' if table in HISTORY else 'exports'
    return root / 'data' / folder / f'{table}.csv'


def table_rows(root):
    """Every declared table's row count, counted from the file the model loads this run.

    Declared, not discovered. The 28 model tables are required: build_load_docs already stops a run whose exports and
    history do not cover exactly those tables, so a missing one here is a real fault and stops the run by name rather
    than leaving a guide to state a count nobody can check.

    The four course aggregates are the exception, and it is written here because this is where the exception lives: the
    publisher builds them, they are never exported, and their files exist only once a publish has run, so before one they
    are EXPECTED-ABSENT, not missing. They are counted when the committed published file is there and left out when it is
    not; the load guide says published_manifest is their authority.

    Counted from data/exports and not from data/published for the rest, because data/published is committed: on a fresh
    checkout it is the PREVIOUS run's set. Counting it made the manifest describe yesterday's files while the guides, which
    counted the exports, described today's, which is how docs/Power-BI-Sheet-Load.md came to print 8,029 rows for
    dim_course in a run whose manifest owned 8,031. Two builders, two files, one line, and whichever ran last won.
    """
    tables, aggregates = _declared(root)
    out, missing = {}, []
    for table in tables:
        path = _source(root, table)
        if not path.exists():
            missing.append(f'{table} ({path.relative_to(root).as_posix()})')
            continue
        if table == 'stg_course':
            # the model loads the rows the publish switch allows, not every catalogue row in the export
            with open(path, newline='', encoding='utf-8') as fh:
                out[table] = sum(1 for r in csv.DictReader(fh)
                                 if publish.PROVIDER_PUBLISH.get(r.get('source', ''), False))
        else:
            out[table] = _count(path)
    if missing:
        raise SystemExit(f'run_manifest: the model loads {missing} and this run has no file for them, so no guide can '
                         'state their row counts. A declared table is not optional: either the run did not produce it or '
                         'it is missing from the export set the documents step runs on.')
    for table in aggregates:
        path = root / 'data' / 'published' / f'{table}.csv'
        if path.exists():
            out[table] = _count(path)
    undeclared = sorted({p.stem for folder in ('published', 'history', 'exports')
                         for p in (root / 'data' / folder).glob('*.csv')}
                        - set(tables) - set(aggregates))
    if undeclared:
        print(f'run_manifest: {undeclared} are on disk and not in reference/model_contract.json, so they are not tables '
              'the model loads and no document may state their counts')
    return out


def _site_figures(root):
    """Every figure the site published this run, as it printed it. The site is drawn from the warehouse in the same run,
    so this is the set a document describing that run may quote from without owning a second copy of the arithmetic.

    Only text the reader can see counts. Until 12 December 2026 this searched the raw HTML, and page 8 draws its maps as
    inline SVG: 3,760 of the 4,201 numbers it collected were path coordinates, so "4,317" and "2,331" passed as figures
    the site published because a curve happened to pass through those digits. A document could carry a pair count from
    6 December and another from 9 December and the check called both the run's."""
    seen = set()
    for path in sorted((root / 'site').glob('*.html')):
        html = path.read_text(encoding='utf-8', errors='replace')
        html = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', html, flags=re.S)
        text = re.sub(r'<[^>]+>', ' ', html)          # every tag and every attribute, so no path data survives
        seen.update(FIGURES.findall(text))
    return sorted(seen)


def _path_required(hist, run):
    """{family: [skill_id]} - the same top-12 target the path builder uses, from the stored day."""
    fam = {r['role_family'] for r in _rows(hist / 'mart_family_summary.csv')
           if r['run_date'] == run and int(float(r['jobs_all_sources'] or 0)) >= 30
           and r['role_family'] != 'Other / unclassified'}
    out = {}
    for r in _rows(hist / 'mart_family_skill_gap.csv'):
        if r['run_date'] != run or str(r['is_soft_skill']) not in ('0', '0.0'):
            continue
        if r['role_family'] not in fam or float(r['demand_share'] or 0) < 0.08 or int(float(r['jobs'] or 0)) < 5:
            continue
        out.setdefault(r['role_family'], []).append(r['skill_id'])
    return out


def _source_coverage(hist, run):
    """{source: {records_read, reported_total, coverage, share}} for the run, from data/history/source_coverage.csv.

    A board that reports 122,682 roles and is read 7,800 deep is not a small board: it is a recency window, and until
    12 December 2026 nothing in the repository said so (pipeline/collect/source_coverage.py). The documents quote that window,
    so the manifest carries it: a sentence naming the depth and the board's own total reads both from here.
    """
    path = hist / 'source_coverage.csv'
    if not path.exists():
        return {}
    out = {}
    for r in _rows(path):
        if r.get('run_date') != run:
            continue
        out[r['source']] = {'records_read': _int_or_none(r.get('records_read')),
                            'reported_total': _int_or_none(r.get('reported_total')),
                            'coverage': (r.get('coverage') or '').strip(),
                            'share': float(r['share']) if (r.get('share') or '').strip() else None}
    return out


def _path_covered(hist, run):
    """Target skills the built path actually covers, summed over families: the highest covered_after in each path."""
    best = {}
    for r in _rows(hist / 'fact_family_path.csv'):
        if r['run_date'] != run:
            continue
        best[r['role_family']] = max(best.get(r['role_family'], 0), int(float(r['covered_after'] or 0)))
    return sum(best.values())


def certificate_counts(export, courses, switch=None):
    """The certificate figures, each share over the population its count comes from.

    Two claims, not one. `cert_count`/`cert_pct` are the catalogue's: every row of this run's course export, all
    sources, over the same `courses` figure the course-items card prints. `cert_published_*` are the published
    per-course set's: the rows on the publish switch, over their own row count.

    Until 12 December 2026 there was one pair, and it divided certificates among the rows on the publish switch by the
    whole catalogue: 564 certificates among 3,263 MIT rows over 8,031 items, printed as "7.0%", which was neither
    population's share (the published set was 17.3%). The documents read that as a catalogue-wide statement, so the
    catalogue-wide number is the one computed here, and the published share is kept beside it under its own keys.

    The catalogue share is counted over the export's own rows, the population the numerator comes from, and `courses`
    (the figure the course-items card prints) is cross-checked against that row count: when they differ the manifest
    says so, because a document pairing the share with the card would then be pairing two sets. The run is not stopped
    for it, since the page-1 comparison already stops a run whose catalogue figure disagrees with the run's own count.
    """
    switch = publish.PROVIDER_PUBLISH if switch is None else switch
    rows = _rows(export)
    on_switch = [r for r in rows if switch.get(r.get('source', ''), False)]
    if courses and len(rows) != courses:
        print(f'run_manifest: the course export holds {len(rows):,} rows and mart_skill_gap[denominator_courses] is '
              f'{courses:,}, so the certificate share is of the export\'s {len(rows):,} rows and not of the '
              'catalogue figure a document may print beside it')
    certs = sum(1 for r in rows if publish.has_certificate(r.get('certificate')))
    pub_certs = sum(1 for r in on_switch if publish.has_certificate(r.get('certificate')))
    return {
        'cert_count': certs,
        'cert_pct': round(100 * certs / len(rows), 1) if rows else 0.0,
        'cert_published_count': pub_certs,
        'cert_published_courses': len(on_switch),
        'cert_published_pct': round(100 * pub_certs / len(on_switch), 1) if on_switch else 0.0,
    }


def build(root=ROOT, cross_check=True):
    """Every figure the documents quote, from the run's own files. Stops when two files disagree.

    cross_check=False is the record-only path, for the write that happens at the data commit. The documents are rebuilt
    after that commit, so at that moment docs/ still holds the previous day's set: comparing against it stops a write
    that has nothing wrong with it, which on 17 December 2026 left data/history/run_manifest.json naming the 16th while
    the CSVs carried the 17th. On this path the run's own figures are written and the document's cells are not read at
    all - they are left empty rather than filled from another day's document - and the cross-check runs where the
    documents are this run's, in the documents step, which fails the run by name when they disagree.
    """
    root = Path(root)
    hist = root / 'data' / 'history'
    page1 = _page1(root / 'docs' / 'Page1-Numbers.md') if cross_check else {}

    def p1(area, shown):
        try:
            return page1[(area, shown)]
        except KeyError:
            raise SystemExit(f'run_manifest: docs/Page1-Numbers.md has no row "{area} | {shown}", so that figure '
                             'cannot be read and must not be guessed')

    skills = _rows(hist / 'skill_daily.csv')
    run = max(r['run_date'] for r in skills)
    today = [r for r in skills if r['run_date'] == run]
    coverage = [r for r in _rows(hist / 'mart_country_coverage.csv') if r['run_date'] == run]
    reach = [r for r in _rows(hist / 'mart_country_reach.csv') if r['run_date'] == run]
    if not today or not coverage or not reach:
        raise SystemExit(f'run_manifest: run {run} is not in every history file the manifest reads '
                         '(skill_daily, mart_country_coverage, mart_country_reach)')
    reasons = {name: 0 for name in REASONS}
    for row in coverage:
        if row['country_method'] == 'unresolved':
            reasons[row['unresolved_reason']] = reasons.get(row['unresolved_reason'], 0) + _int(row['jobs'])
    postings = _int(today[0]['denominator_jobs'])
    courses = _int(today[0]['denominator_courses'])
    placed = sum(_int(r['jobs']) for r in coverage if r['country_method'] != 'unresolved')
    unplaced = postings - placed
    runs = [r for r in _rows(hist / 'run_daily.csv') if r['run_date'] == run]
    gates = [r for r in _rows(hist / 'gate_results.csv') if r['run_date'] == run]
    if not runs or not gates:
        raise SystemExit(f'run_manifest: run {run} has no rows in run_daily.csv or gate_results.csv, so the run log '
                         'the documents quote cannot be read')
    dates = sorted({r['run_date'] for r in skills})
    _tally = GT.tally(gates)

    # The data commit precedes the PDF build. Its manifest must not read yesterday's guide.
    if not cross_check:
        families = [row for row in _rows(hist / 'mart_family_summary.csv') if row['run_date'] == run]
        ranked_rows = [row for row in today if _int(row['jobs']) >= 30]
        other = sum(_int(row['jobs_all_sources']) for row in families if row['role_family'] == 'Other / unclassified')
        several = reasons['multiple_countries']
        page1.update({
            ('Insight', 'ranked skills'): len(ranked_rows),
            ('Insight', 'ranked skills with no course'): sum(_int(row['courses']) == 0 for row in ranked_rows),
            ('Higher course representation', 'ranked skills with a bigger share of courses'):
                sum(float(row['supply_share']) > float(row['demand_share']) for row in ranked_rows),
            ('KPI 1.5', 'Unassigned postings'): f'{100 * other / postings:.1f}%',
            ('Map strip', 'SEVERAL COUNTRIES'): several,
            ('Map strip', 'NOT PLACEABLE'): unplaced - several,
            ('Salary coverage', 'postings with annual USD pay'): sum(_int(row['usd_salary_jobs']) for row in families),
        })

    def clean_status(status):
        return all(part.strip() == 'ok' for part in str(status).split(','))

    ok_sources = {r['source'] for r in runs if clean_status(r['status'])}
    day = datetime.date.fromisoformat(run)

    def label(value):
        d = datetime.date.fromisoformat(value)
        return f'{d.day} {d:%B}'

    m = {
        'run_date': run,
        'run_label_long': f'{day.day} {day:%B} {day.year}',      # 9 December 2026
        'run_label_day': f'{day.day} {day:%B}',                  # 9 December
        'run_label_short': f'{day.day} {day:%b} {day.year}',     # 9 Dec 2026
        'postings': postings,
        'courses': courses,
        'skills_tracked': len(today),
        'skills_30plus': sum(1 for r in today if _int(r['jobs'] or 0) >= 30),
        'placed': placed,
        'unplaced': unplaced,
        'placed_pct': round(100 * placed / postings, 1),
        'unplaced_pct': round(100 * unplaced / postings, 1),
        'listed_mentions': sum(_int(r['listed_country_mentions']) for r in reach),
        # These came from the page-one table. The page-one numbers document was retired on 24 December 2026, so they
        # are present only when the document is there; nothing else may fill them from another file.
        **({'page1_ranked': _int(p1('Insight', 'ranked skills')),
            'page1_uncovered': _int(p1('Insight', 'ranked skills with no course')),
            'page1_over': _int(p1('Higher course representation', 'ranked skills with a bigger share of courses')),
            'page1_unassigned_pct': float(p1('KPI 1.5', 'Unassigned postings').rstrip('%')),
            'page1_several': _int(p1('Map strip', 'SEVERAL COUNTRIES')),
            'page1_not_placeable': _int(p1('Map strip', 'NOT PLACEABLE')),
            'page1_salary': _int(p1('Salary coverage', 'postings with annual USD pay'))} if page1 else {}),
        'page1_salary_pct': 0.0,      # filled below, once postings is known
        # The tally the site prints, counted from gate_results by gate_tally's one definition. It used to be read
        # out of docs/Page1-Numbers.md, which made the manifest inherit the document's figures and then compare
        # documents against them: a stale page passed every check. The document is now checked against this.
        'gates': f"{_tally['passed']}/{_tally['total']}",
        'gates_passed': _tally['passed'],
        'gates_run': _tally['total'],
        'gates_failed_blocking': _tally['failed_blocking'],
        'gates_failed_advisory': _tally['failed_advisory'],
        'gates_not_checked': _tally['not_checked'],
        'sources_reported': len({r['source'] for r in runs}),
        'sources_ok': len(ok_sources),
        'sources_flagged': len({r['source'] for r in runs} - ok_sources),
        'raw_rows': sum(_int(r['records_raw']) for r in runs),
        'clean_rows': sum(_int(r['records_clean']) for r in runs),
        'dates_count': len(dates),
        'full_days': len({r['run_date'] for r in skills if r.get('run_quality') == 'full'}),
        'span_from': label(dates[0]),
        'span_to': label(dates[-1]),
    }
    m['clean_pct'] = round(100 * m['clean_rows'] / m['raw_rows'], 1) if m['raw_rows'] else 0.0
    m['sources_phrase'] = ('all ok' if not m['sources_flagged'] else
                           f"{m['sources_ok']} ok, {m['sources_flagged']} flagged in the run log")
    for name, value in reasons.items():
        m['reason_' + name] = value
    # Page 8's figures: the page-1 list carries them and the same totals are recomputed here from the stored day, so a
    # list that lags the run is caught before a document quotes it. Two routes, as everywhere else in this file.
    summary = [r for r in _rows(hist / 'mart_country_summary.csv') if r['run_date'] == run]
    mix = [r for r in _rows(hist / 'mart_job_mix.csv') if r['run_date'] == run]
    if not summary or not mix:
        raise SystemExit(f'run_manifest: run {run} has no rows in mart_country_summary.csv or mart_job_mix.csv, so the '
                         'page-8 figures cannot be read')
    by_country = {r['country_iso2']: _int(r['jobs']) for r in summary}
    top5 = sum(sorted(by_country.values(), reverse=True)[:5])
    mix_jobs = sum(_int(r['jobs']) for r in mix)

    def unknown(column):
        return sum(_int(r['jobs']) for r in mix if r[column] == 'unknown')

    m.update({
        'us_share': round(100 * by_country.get('US', 0) / placed, 1),
        'de_share': round(100 * by_country.get('DE', 0) / placed, 1),
        'gb_share': round(100 * by_country.get('GB', 0) / placed, 1),
        'top5_share': round(100 * top5 / placed, 1),
        'countries_only_multi': sum(1 for r in reach if _int(r['single_jobs']) == 0 and _int(r['listed_country_mentions']) > 0),
        'work_mode_stated': round(100 * (mix_jobs - unknown('work_mode')) / mix_jobs, 1),
        'employment_stated': round(100 * (mix_jobs - unknown('employment_type_std')) / mix_jobs, 1),
        'work_mode_unknown': round(100 * unknown('work_mode') / mix_jobs, 1),
        'employment_unknown': round(100 * unknown('employment_type_std') / mix_jobs, 1),
        'source_family_skill_rows': len([r for r in _rows(hist / 'mart_source_family_skill.csv') if r['run_date'] == run]),
        'source_family_skill_sources': len({r['source'] for r in _rows(hist / 'mart_source_family_skill.csv')
                                            if r['run_date'] == run}),
        'family_skill_pairs': len({(r['role_family'], r['skill_id']) for r in _rows(hist / 'mart_family_skill_gap.csv')
                                   if r['run_date'] == run}),
        'source_country_rows': len([r for r in _rows(hist / 'mart_source_country.csv') if r['run_date'] == run]),
        'source_country_sources': len({r['source'] for r in _rows(hist / 'mart_source_country.csv')
                                       if r['run_date'] == run}),
        'source_country_countries': len({r['country_iso2'] for r in _rows(hist / 'mart_source_country.csv')
                                         if r['run_date'] == run}),
        'source_country_jobs': sum(_int(r['jobs']) for r in _rows(hist / 'mart_source_country.csv')
                                   if r['run_date'] == run),
    })
    # The path table and the certificate count: two figures the pages quote that nothing compared. The path rows are in
    # the stored day. The certificate count is counted here from this run's own export, filtered by the same switch and
    # judged by the same absence list publish.py uses, so the figure in the documents is this run's catalogue and not
    # the copy publish wrote yesterday: this file runs in the documents step, before publish.py has rewritten
    # data/published.
    path = [r for r in _rows(hist / 'fact_family_path.csv') if r['run_date'] == run]
    export = root / 'data' / 'exports' / 'stg_course.csv'
    if not export.exists():
        raise SystemExit(f'run_manifest: {export} is missing, so the certificate count the documents quote cannot be '
                         'counted for this run')
    certs = certificate_counts(export, courses)
    m.update({
        'path_rows': len(path),
        'path_families': len({r['role_family'] for r in path}),
        'path_run': run,
        'cert_count': certs['cert_count'],
        'cert_pct': certs['cert_pct'],
        'cert_published_count': certs['cert_published_count'],
        'cert_published_courses': certs['cert_published_courses'],
        'cert_published_pct': certs['cert_published_pct'],
    })
    # The figures pages 2, 3, 5 and 6 quote, computed from the stored day the way the pages are drawn from the warehouse.
    # They were typed into the page spec by hand and had drifted three runs behind, which is the whole reason a document
    # may not state a figure the run does not own (pipeline/docs/doc_figures.py).
    if m.get('page1_salary'):
        m['page1_salary_pct'] = round(100 * m['page1_salary'] / m['postings'], 1)
    feed = sum(_int(r['jobs_unfiltered_feed']) for r in [x for x in _rows(hist / 'mart_family_summary.csv')
                                                         if x['run_date'] == run])
    m['family_feed_total'] = feed
    top2 = sorted((_int(r['jobs_unfiltered_feed']) for r in _rows(hist / 'mart_family_summary.csv')
                   if r['run_date'] == run), reverse=True)[:2]
    m['family_feed_top2_pct'] = round(100 * sum(top2) / feed, 1)
    csg = [r for r in _rows(hist / 'mart_country_skill_gap.csv') if r['run_date'] == run]
    m['country_skill_mentions'] = sum(_int(r['jobs']) for r in csg)
    m['countries_ranked'] = len({r['country_iso2'] for r in csg})
    m['family_feed'] = {r['role_family']: {'feed_jobs': _int(r['jobs_unfiltered_feed']),
                                           'feed_share_pct': round(100 * _int(r['jobs_unfiltered_feed']) / feed, 1),
                                           'himalayas_feed_jobs': _int(r['jobs_himalayas_feed'])}
                        for r in [x for x in _rows(hist / 'mart_family_summary.csv') if x['run_date'] == run]}
    # Hardware's share of all postings and of the Himalayas feed: the two figures page 2 draws in its KPI row
    # (build_powerbi: jobs_all_sources / sum of jobs_all_sources, and share_of_himalayas_feed) and the guide repeats in
    # prose. Until 11 December 2026 neither was in the manifest, so doc_figures, whose owner is the manifest, reported
    # the guide's 9.9% and 3.1% as nobody's figure even though the builder had computed them from this same mart. The
    # arithmetic here is the builder's, from the same file and the same run, so the page and the guide have one owner.
    fam_rows = [x for x in _rows(hist / 'mart_family_summary.csv') if x['run_date'] == run]
    fam_jobs = sum(_int(x['jobs_all_sources']) for x in fam_rows)
    hw_row = next(x for x in fam_rows if x['role_family'] == 'Hardware, Research & Engineering')
    m['hardware_sample_share'] = round(100 * _int(hw_row['jobs_all_sources']) / fam_jobs, 1)
    m['hardware_himalayas_share'] = round(100 * float(hw_row['share_of_himalayas_feed']), 1)
    skill_rows = [r for r in _rows(hist / 'mart_skill_gap.csv') if r['run_date'] == run]
    m['mentions_total'] = sum(_int(r['jobs']) for r in skill_rows)
    soft = [r for r in skill_rows if r['is_soft_skill'] == '1']
    m['soft_mentions'] = sum(_int(r['jobs']) for r in soft)
    m['soft_mention_pct'] = round(100 * m['soft_mentions'] / m['mentions_total'], 1)
    hard = sorted((r for r in skill_rows if r['is_soft_skill'] == '0'), key=lambda r: -_int(r['jobs']))
    ranked = sorted(skill_rows, key=lambda r: -_int(r['jobs']))[:20]
    m['top_skills'] = {r['skill']: {'jobs': _int(r['jobs']), 'demand_share_pct': round(100 * float(r['demand_share']), 1),
                                    'courses': _int(r['courses']), 'gap_index': round(float(r['gap_index']), 1),
                                    'is_soft_skill': _int(r['is_soft_skill'])}
                       for r in ranked}
    regions = {}
    for r in [x for x in _rows(hist / 'mart_source_region.csv') if x['run_date'] == run]:
        regions.setdefault(r['source'], {})[r['region_group']] = _int(r['jobs'])
    m['source_region'] = regions
    uncovered = [r for r in hard if _int(r['courses']) == 0 and _int(r['jobs']) >= 30]
    m['uncovered_skills'] = len(uncovered)
    if uncovered:
        big = uncovered[0]
        m['largest_uncovered'] = {'skill': big['skill'], 'jobs': _int(big['jobs']),
                                  'demand_share_pct': round(100 * float(big['demand_share']), 1)}
    thin = [r for r in _rows(hist / 'mart_family_skill_gap.csv') if r['run_date'] == run and r['thin_coverage'] == '1']
    m['thin_pairs'] = len(thin)
    m['thin_pairs_pct'] = round(100 * len(thin) / m['family_skill_pairs'], 1) if m.get('family_skill_pairs') else 0.0
    by_family = {}
    for r in thin:
        by_family[r['role_family']] = by_family.get(r['role_family'], 0) + 1
    if by_family:
        fam, count = max(by_family.items(), key=lambda kv: kv[1])
        m['thin_family'] = {'role_family': fam, 'thin_pairs': count}
    paths = [r for r in _rows(hist / 'fact_family_path.csv') if r['run_date'] == run]
    per = {}
    for r in paths:
        d = per.setdefault(r['role_family'], {'steps': 0, 'covered': 0, 'required': _int(r['required']), 'hours': 0.0})
        d['steps'] += 1
        d['covered'] = max(d['covered'], _int(r['covered_after']))
        d['hours'] += float(r['hours'] or 0)
    m['path_by_family'] = {k: {'steps': v['steps'], 'covered': v['covered'], 'required': v['required'],
                              'coverage_pct': round(100 * v['covered'] / v['required'], 1) if v['required'] else 0.0,
                              'hours': round(v['hours'], 1)} for k, v in per.items()}
    held, named = _tests(root)
    named_families, family_rows = _families(root)
    m.update(_model(root))
    m.update({
        # The coverage path: what the page 6 note and the build guide state. Required is the same top-12 target the
        # builder uses; covered is what the built path reaches; the rest have no course in the publishable pool at all.
        'path_required_total': sum(min(12, len(v)) for v in _path_required(hist, run).values()),
        'path_covered_total': _path_covered(hist, run),
        'path_uncovered_total': sum(len(v[:12]) for v in _path_required(hist, run).values()) - _path_covered(hist, run),
        'pages': _pages(root),
        'tests': held,
        'tests_in_workflow': named,
        'families_named': named_families,
        'families_rows': family_rows,
        'table_rows': table_rows(root),
        'catalogs': table_rows(root).get('dim_catalog', 0),   # the course catalogs, the one count a guide spells out
        'site_figures': _site_figures(root),
        'source_coverage': _source_coverage(hist, run),
        'pages_word': WORDS.get(_pages(root), str(_pages(root))),
    })
    # Only when a re-run left the store holding an earlier collection of the day than the one committed: on a normal run
    # the day is loaded and the two counts are one, and the record is unchanged.
    store_note = job_store_note(hist, run)
    if store_note:
        m['job_store'] = store_note
    if cross_check:
        if page1:
            cross(m, page1)
    return m


def cross(m, page1):
    """The two routes to one total, and the arithmetic the documents spell out. A disagreement stops the run."""
    def same(name, got, want):
        if got != want:
            raise SystemExit(f'run_manifest: {name} is {got} in data/history and {want} in docs/Page1-Numbers.md. '
                             'One of the two is stale, so neither can be the figure the documents are checked against')

    same('postings', m['postings'], _int(page1[('KPI 1.1', 'Current postings')]))
    same('courses', m['courses'], _int(page1[('KPI 1.2', 'Course items')]))
    same('skills tracked', m['skills_tracked'], _int(page1[('KPI 1.4', 'Skills mapped')]))
    same('placed postings', m['placed'], _int(page1[('Map strip', 'ONE COUNTRY')]))
    same('placed + unplaced', m['placed'] + m['unplaced'], m['postings'])
    same('unplaced postings', m['unplaced'], _int(page1[('Insight', 'postings that fit no single country')]))
    same('several countries', m['reason_multiple_countries'], m['page1_several'])
    same('unrecognised location text', m['reason_unrecognised'],
         _int(page1[('Insight', 'postings with unrecognised location text')]))
    same('ranked skills', m['skills_30plus'], m['page1_ranked'])
    same('several countries + not placeable', m['page1_several'] + m['page1_not_placeable'], m['unplaced'])
    # the page's cell, not the manifest's own string: until 11 December 2026 this read m["gates"], which is the
    # manifest's own figure, so the pair was compared with itself and a document quoting a different one passed. The
    # suffix "(counted by the run, not audited)" is part of the cell the builder writes, so it is allowed here.
    gate_cell = page1.get(('Header', 'Quality gates passed'), '')
    # gate_tally owns both the card's text and its parsing: matching a shape here is how the two drifted apart on
    # 17 December 2026, when the card began showing its parts and this read the whole cell as a failed comparison.
    gate_pair = GT.parse_card(gate_cell)
    same("quality gates", (m["gates_passed"], m["gates_run"]), gate_pair if gate_pair else gate_cell)
    if m['gates_failed_blocking']:
        raise SystemExit(f"run_manifest: {m['gates_failed_blocking']} blocking gate(s) failed in run {m['run_date']}, "
                         'so nothing should have been published from it')
    for shown, key in (('United States share of placed postings', 'us_share'),
                       ('Germany share of placed postings', 'de_share'),
                       ('United Kingdom share of placed postings', 'gb_share'),
                       ('top five countries share of placed postings', 'top5_share'),
                       ('work mode stated', 'work_mode_stated'),
                       ('employment type stated', 'employment_stated')):
        listed = page1[('Page 8', shown)].rstrip('%')
        same(shown, f"{m[key]:.1f}%", f"{float(listed):.1f}%")
    same('countries that appear only in postings naming several countries', m['countries_only_multi'],
         _int(page1[('Page 8', 'countries that appear only in postings naming several countries')]))
    same('the work-mode unknown share', round(m['work_mode_unknown'] + m['work_mode_stated'], 1), 100.0)
    same('the employment unknown share', round(m['employment_unknown'] + m['employment_stated'], 1), 100.0)
    if m['clean_rows'] > m['raw_rows']:
        raise SystemExit(f"run_manifest: {m['clean_rows']:,} clean rows is more than {m['raw_rows']:,} raw rows in "
                         'run_daily.csv, so the cleaning figures cannot be right')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # --record-only: write the run's own figures without holding them against docs/, which at the data commit still
    # holds the previous day's set. The cross-check is not skipped, it is moved to where the documents are this run's.
    record_only = '--record-only' in argv
    m = build(cross_check=not record_only)
    text = json.dumps(m, indent=1, sort_keys=True)
    if '--write' in argv:
        RECORD.write_text(text + '\n', encoding='utf-8')
        print(f'run {m["run_date"]}: {m["postings"]:,} postings, {m["courses"]:,} courses, {m["placed"]:,} placed '
              f'({m["placed_pct"]}%), {m["unplaced"]:,} unplaced -> data/history/run_manifest.json')
        if record_only:
            print('run_manifest: --record-only, so the document cross-check did not run here; it runs in the documents '
                  'step, where docs/ is this run\'s, and stops the run by name when a document disagrees')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
