"""The run's figures in one place: what the documents quote, and what the checks compare them against.

The four documents that describe the run quote its totals in prose, typed by hand, so each run left them further
behind: on 9 Dec 2026 `docs/Dashboard-Page-Spec.md` still quoted an earlier run's current-postings and course
figures while the run held larger ones, and nothing compared the two. This module is the other side of that comparison. Every
figure is read from a file the run writes (data/history/ and docs/Page1-Numbers.md), so no figure is typed twice.

  python pipeline/run_manifest.py            print the manifest as JSON
  python pipeline/run_manifest.py --write     also write data/history/run_manifest.json, the record of the run

Two routes to the same total are compared here, and a disagreement stops the run: the postings total is
mart_country_reach/mart_country_coverage on one side and the page-1 numbers on the other. A manifest built from two
files that disagree is worse than no manifest, because every document would then be checked against a coin toss.
"""
import csv
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import publish                                        # the same absence list and the same publish switch, so the
                                                      # count the documents quote is the one publish.py will write
RECORD = ROOT / 'data' / 'history' / 'run_manifest.json'
REASONS = ('multiple_countries', 'unrecognised', 'region_only', 'remote_only', 'no_text', 'region_and_country')


def _rows(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def _int(value):
    return int(str(value).replace(',', '').strip())


def _page1(path):
    """{('KPI 1.1', 'Current postings'): '<the run's figure>'} from the table Page1-Numbers.md carries, which the run writes."""
    rows = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line.startswith('|') or line.startswith('|---') or line.startswith('| Area'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if len(cells) >= 3:
            rows[(cells[0], cells[1])] = cells[2]
    return rows


def build(root=ROOT):
    """Every figure the documents quote, from the run's own files. Stops when two files disagree."""
    root = Path(root)
    hist = root / 'data' / 'history'
    page1 = _page1(root / 'docs' / 'Page1-Numbers.md')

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
        'page1_ranked': _int(p1('Insight', 'ranked skills')),
        'page1_uncovered': _int(p1('Insight', 'ranked skills with no course')),
        'page1_over': _int(p1('Higher course representation', 'ranked skills with a bigger share of courses')),
        'page1_unassigned_pct': float(p1('KPI 1.5', 'Unassigned postings').rstrip('%')),
        'page1_several': _int(p1('Map strip', 'SEVERAL COUNTRIES')),
        'page1_not_placeable': _int(p1('Map strip', 'NOT PLACEABLE')),
        'page1_salary': _int(p1('Salary coverage', 'postings with annual USD pay')),
        'gates': p1('Header', 'Quality gates passed'),
        'gates_passed': sum(1 for r in gates if str(r['passed']).strip().lower() in ('true', '1')),
        'gates_run': len(gates),
        'sources_reported': len({r['source'] for r in runs}),
        'sources_ok': len(ok_sources),
        'sources_flagged': len({r['source'] for r in runs} - ok_sources),
        'raw_rows': sum(_int(r['records_raw']) for r in runs),
        'clean_rows': sum(_int(r['records_clean']) for r in runs),
        'dates_count': len(dates),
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
    catalogue = [r for r in _rows(export) if publish.PROVIDER_PUBLISH.get(r.get('source', ''), False)]
    certificates = [r for r in catalogue if publish.has_certificate(r.get('certificate'))]
    m.update({
        'path_rows': len(path),
        'path_families': len({r['role_family'] for r in path}),
        'path_run': run,
        'cert_count': len(certificates),
        'cert_pct': round(100 * len(certificates) / m['courses'], 1),
    })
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
    same('quality gates', f"{m['gates_passed']}/{m['gates_run']}", m['gates'])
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
    m = build()
    text = json.dumps(m, indent=1, sort_keys=True)
    if '--write' in argv:
        RECORD.write_text(text + '\n', encoding='utf-8')
        print(f'run {m["run_date"]}: {m["postings"]:,} postings, {m["courses"]:,} courses, {m["placed"]:,} placed '
              f'({m["placed_pct"]}%), {m["unplaced"]:,} unplaced -> data/history/run_manifest.json')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
