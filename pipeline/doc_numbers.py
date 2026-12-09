"""Compares the figures the hand-written documents quote with the run's manifest, and rewrites them.

`check_assets.py` checks what the builders draw. Nothing compared the four documents that describe the run, so each run
left them further behind: on 9 Dec 2026 `docs/Dashboard-Page-Spec.md` still said "21,626 current postings against 8,007
courses" while the run held 24,261 and 8,024, and `docs/Page1-Build-Steps.md`'s check query carried 20,928 placed
postings against the run's 21,410. The figures are typed by hand in prose, so a comparison is the only thing that can
catch them.

  python pipeline/doc_numbers.py           compare every figure with the manifest; exit 1 on any that is not the run's
  python pipeline/doc_numbers.py --write   rewrite the figure lines from the manifest, printing every change
  python pipeline/doc_numbers.py --show    print the manifest the documents are compared against

The comparison is the point. `--write` exists so the run can keep the documents current rather than fail every day, and
it prints each line it changed, so a change is in the log and in the commit instead of being made silently.

A pattern that matches no line is a failure too: if a figure cannot be found, this cannot vouch for it, and a sentence
that was rewritten must be given a pattern here rather than quietly dropping out of the check.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_manifest as RM

ROOT = Path(__file__).resolve().parents[1]
INT, PCT1, PCT4, TEXT, GATES = 'int', 'pct1', 'pct4', 'text', 'gates'

SPEC = [   # every figure the documents quote, with the sentence it lives in
    dict(doc='docs/Dashboard-Page-Spec.md', name='sample totals',
         pattern=(r'The sample is (?P<postings>[\d,]+) current postings against (?P<courses>[\d,]+) courses; '
                  r'(?P<skills_30plus>[\d,]+) of the (?P<skills_tracked>[\d,]+) tracked skills have 30 or more '
                  r'postings\.'),
         template=('The sample is {postings} current postings against {courses} courses; {skills_30plus} of the '
                   '{skills_tracked} tracked skills have 30 or more postings.'),
         kinds=dict(postings=INT, courses=INT, skills_30plus=INT, skills_tracked=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='run label',
         pattern=r'numbers from the (?P<run_label_long>[^.]+) run\.',
         template='numbers from the {run_label_long} run.',
         kinds=dict(run_label_long=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='coverage totals',
         pattern=(r'(?P<placed>[\d,]+) of (?P<postings>[\d,]+) postings \((?P<placed_pct>[\d.]+)%\) are placed in one '
                  r'country; (?P<unplaced>[\d,]+) \((?P<unplaced_pct>[\d.]+)%\) are not, mostly a location naming '
                  r'several countries \((?P<reason_multiple_countries>[\d,]+)\), text no country could be read from '
                  r'\((?P<reason_unrecognised>[\d,]+)\) and region-only phrases '
                  r'\((?P<reason_region_only>[\d,]+)\)\.'),
         template=('{placed} of {postings} postings ({placed_pct}%) are placed in one country; {unplaced} '
                   '({unplaced_pct}%) are not, mostly a location naming several countries '
                   '({reason_multiple_countries}), text no country could be read from ({reason_unrecognised}) and '
                   'region-only phrases ({reason_region_only}).'),
         kinds=dict(placed=INT, postings=INT, placed_pct=PCT1, unplaced=INT, unplaced_pct=PCT1,
                    reason_multiple_countries=INT, reason_unrecognised=INT, reason_region_only=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='run label',
         pattern=r'The figures below come from the (?P<run_label_day>[^.]+) run\.',
         template='The figures below come from the {run_label_day} run.',
         kinds=dict(run_label_day=TEXT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='map coverage',
         pattern=(r'(?P<placed>[\d,]+) of (?P<postings>[\d,]+) current postings \((?P<placed_pct>[\d.]+)%\) resolve to '
                  r'exactly one country; (?P<unplaced>[\d,]+) \((?P<unplaced_pct>[\d.]+)%\) do not, and the page '
                  r'states that share instead of hiding it\. The largest reasons are a location naming several '
                  r'countries \((?P<reason_multiple_countries>[\d,]+)\), text no country could be read from '
                  r'\((?P<reason_unrecognised>[\d,]+)\) and a region phrase with no country '
                  r'\((?P<reason_region_only>[\d,]+)\)\.'),
         template=('{placed} of {postings} current postings ({placed_pct}%) resolve to exactly one country; '
                   '{unplaced} ({unplaced_pct}%) do not, and the page states that share instead of hiding it. The '
                   'largest reasons are a location naming several countries ({reason_multiple_countries}), text no '
                   'country could be read from ({reason_unrecognised}) and a region phrase with no country '
                   '({reason_region_only}).'),
         kinds=dict(placed=INT, postings=INT, placed_pct=PCT1, unplaced=INT, unplaced_pct=PCT1,
                    reason_multiple_countries=INT, reason_unrecognised=INT, reason_region_only=INT)),
    dict(doc='docs/Model-Slicers.md', name='family total',
         pattern=r'in 15 of 15 families, (?P<postings>[\d,]+) in total',
         template='in 15 of 15 families, {postings} in total',
         kinds=dict(postings=INT)),
    dict(doc='docs/Model-Slicers.md', name='three totals',
         pattern=r'All three sum to (?P<postings>[\d,]+)',
         template='All three sum to {postings}',
         kinds=dict(postings=INT)),
    dict(doc='docs/Model-Slicers.md', name='course denominator',
         pattern=r'the same (?P<courses>[\d,]+) courses in the denominator',
         template='the same {courses} courses in the denominator',
         kinds=dict(courses=INT)),
    dict(doc='docs/Model-Slicers.md', name='posting-country mentions',
         pattern=(r'only `single_jobs` sums to postings \((?P<placed>[\d,]+) of (?P<postings>[\d,]+)\)\. The listed '
                  r'mentions sum to (?P<listed_mentions>[\d,]+), which is not a posting count\.'),
         template=('only `single_jobs` sums to postings ({placed} of {postings}). The listed mentions sum to '
                   '{listed_mentions}, which is not a posting count.'),
         kinds=dict(placed=INT, postings=INT, listed_mentions=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='gate result',
         pattern=r'1\. (?P<gates_passed>\d+) of (?P<gates_run>\d+) quality gates passed in the (?P<run_label_day>[^.]+) run\.',
         template='1. {gates_passed} of {gates_run} quality gates passed in the {run_label_day} run.',
         kinds=dict(gates_passed=INT, gates_run=INT, run_label_day=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='sources and cleaning',
         pattern=(r'2\. (?P<sources_reported>\d+) sources reported \((?P<sources_phrase>[^)]+)\); '
                  r'(?P<clean_rows>[\d,]+) of (?P<raw_rows>[\d,]+) raw rows \((?P<clean_pct>[\d.]+)%\) survived '
                  r'cleaning\.'),
         template=('2. {sources_reported} sources reported ({sources_phrase}); {clean_rows} of {raw_rows} raw rows '
                   '({clean_pct}%) survived cleaning.'),
         kinds=dict(sources_reported=INT, sources_phrase=TEXT, clean_rows=INT, raw_rows=INT, clean_pct=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='history span',
         pattern=(r'3\. The history holds (?P<dates_count>\d+) run dates \((?P<span_from>[^)]+) to '
                  r'(?P<span_to>[^)]+)\), so the trend lines show a shape forming, not a trend\.'),
         template=('3. The history holds {dates_count} run dates ({span_from} to {span_to}), so the trend lines show '
                   'a shape forming, not a trend.'),
         kinds=dict(dates_count=INT, span_from=TEXT, span_to=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='country shares',
         pattern=(r'The United States holds (?P<us_share>[\d.]+)% of placed postings, Germany (?P<de_share>[\d.]+)%, '
                  r'the United Kingdom (?P<gb_share>[\d.]+)%; the top five hold (?P<top5_share>[\d.]+)%\.'),
         template=('The United States holds {us_share}% of placed postings, Germany {de_share}%, the United Kingdom '
                   '{gb_share}%; the top five hold {top5_share}%.'),
         kinds=dict(us_share=PCT1, de_share=PCT1, gb_share=PCT1, top5_share=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='stated shares',
         pattern=(r'(?P<countries_only_multi>\d+) countries appear only inside postings that list several countries; '
                  r'work mode is stated for (?P<work_mode_stated>[\d.]+)% of postings and employment type for '
                  r'(?P<employment_stated>[\d.]+)%\.'),
         template=('{countries_only_multi} countries appear only inside postings that list several countries; work mode '
                   'is stated for {work_mode_stated}% of postings and employment type for {employment_stated}%.'),
         kinds=dict(countries_only_multi=INT, work_mode_stated=PCT1, employment_stated=PCT1)),
    dict(doc='docs/Model-Slicers.md', name='exports it was checked against',
         pattern=r'and the (?P<run_label_short>[^.]+) exports\.',
         template='and the {run_label_short} exports.',
         kinds=dict(run_label_short=TEXT)),
    dict(doc='docs/Model-Slicers.md', name='source family skill rows',
         pattern=(r'source x family x skill, (?P<source_family_skill_rows>[\d,]+) rows in the '
                  r'(?P<run_label_short>[^.]+) export, (?P<source_family_skill_sources>\d+) job sources'),
         template=('source x family x skill, {source_family_skill_rows} rows in the {run_label_short} export, '
                   '{source_family_skill_sources} job sources'),
         kinds=dict(source_family_skill_rows=INT, run_label_short=TEXT, source_family_skill_sources=INT)),
    dict(doc='docs/Model-Slicers.md', name='family and skill pairs',
         pattern=r'for every one of the (?P<family_skill_pairs>[\d,]+) family and skill pairs',
         template='for every one of the {family_skill_pairs} family and skill pairs',
         kinds=dict(family_skill_pairs=INT)),
    dict(doc='docs/Model-Slicers.md', name='source country rows',
         pattern=(r'source x country, (?P<source_country_rows>[\d,]+) rows in the (?P<run_label_short>[^.]+) export, '
                  r'(?P<source_country_sources>\d+) job sources, (?P<source_country_countries>\d+) countries\)\. '
                  r'Its jobs sum to (?P<source_country_jobs>[\d,]+), the same as'),
         template=('source x country, {source_country_rows} rows in the {run_label_short} export, '
                   '{source_country_sources} job sources, {source_country_countries} countries). Its jobs sum to '
                   '{source_country_jobs}, the same as'),
         kinds=dict(source_country_rows=INT, run_label_short=TEXT, source_country_sources=INT,
                    source_country_countries=INT, source_country_jobs=INT)),
    dict(doc='docs/Model-Slicers.md', name='unknown member shares',
         pattern=(r'with no blanks: (?P<employment_unknown>[\d.]+)% and (?P<work_mode_unknown>[\d.]+)% are the shares '
                  r'of that member'),
         template='with no blanks: {employment_unknown}% and {work_mode_unknown}% are the shares of that member',
         kinds=dict(employment_unknown=PCT1, work_mode_unknown=PCT1)),
]

DAX_DOC = 'docs/Page1-Build-Steps.md'
DAX = {   # the check query's comment lines: measure label -> the manifest figure that comment must carry
    'Total Jobs': ('postings', INT),
    'Courses': ('courses', INT),
    'Unassigned Share': ('page1_unassigned_pct', PCT4),
    'Skills Ranked': ('page1_ranked', INT),
    'Uncovered Skills': ('page1_uncovered', INT),
    'Over-Represented': ('page1_over', INT),
    'Placed Jobs': ('placed', INT),
    'Several Countries': ('page1_several', INT),
    'Not Placeable': ('page1_not_placeable', INT),
    'Salary Stated': ('page1_salary', INT),
    'Gates': ('gates', GATES),
}
DAX_LINE = re.compile(r'^(?P<prefix>\s*"(?P<label>[^"]+)",\s+\[[^\]]+\],?\s+-- )(?P<value>.*)$')


def fmt(manifest, key, kind):
    value = manifest[key]
    if kind == INT:
        return f'{int(value):,}'
    if kind == PCT1:
        return f'{float(value):.1f}'
    if kind == PCT4:      # page 1 prints a share as a percent, the DAX comment as the fraction the measure returns
        return f'{float(value) / 100:.4f}'
    if kind == GATES:
        return f'Quality gates passed ({value})'
    return str(value)


def same(got, want, kind):
    if kind == INT:
        return int(got.replace(',', '')) == int(want.replace(',', ''))
    if kind in (PCT1, PCT4):
        return abs(float(got) - float(want)) <= 0.0006     # the document may print fewer digits than the manifest holds
    return got.strip() == want.strip()


def _dax(root, manifest, write, changes):
    path = Path(root) / DAX_DOC
    lines = path.read_text(encoding='utf-8').splitlines(True)
    problems, seen, touched = [], set(), False
    for i, line in enumerate(lines):
        hit = DAX_LINE.match(line.rstrip('\n'))
        if not hit or hit.group('label') not in DAX:
            continue
        label = hit.group('label')
        seen.add(label)
        key, kind = DAX[label]
        want = fmt(manifest, key, kind)
        if same(hit.group('value'), want, kind):
            continue
        if write:
            lines[i] = hit.group('prefix') + want + ('\n' if line.endswith('\n') else '')
            changes.append(f'{DAX_DOC}: {label} {hit.group("value")}  ->  {want}')
            touched = True
        else:
            problems.append(f'{DAX_DOC}: [{label}] says {hit.group("value")}, the run says {want}')
    if touched:
        path.write_text(''.join(lines), encoding='utf-8')
    missing = sorted(set(DAX) - seen)
    if missing:
        problems.append(f'{DAX_DOC}: the check query no longer carries a comment line for {", ".join(missing)}')
    return problems


def check(root=ROOT, write=False):
    """(problems, changes). problems is what makes the run fail; changes is what --write rewrote."""
    root = Path(root)
    manifest = RM.build(root)
    problems, changes = [], []
    for entry in SPEC:
        path = root / entry['doc']
        text = path.read_text(encoding='utf-8')
        rx = re.compile(entry['pattern'])
        hits = list(rx.finditer(text))
        if len(hits) != 1:
            problems.append(f"{entry['doc']}: {len(hits)} lines match the {entry['name']} pattern, expected exactly 1; "
                            'the figure cannot be found, so it cannot be checked')
            continue
        got = hits[0].groupdict()
        want = {k: fmt(manifest, k, entry['kinds'][k]) for k in got}
        bad = {k: (got[k], want[k]) for k in got if not same(got[k], want[k], entry['kinds'][k])}
        if not bad:
            continue
        if write:
            new = entry['template'].format(**want)
            path.write_text(rx.sub(lambda _hit: new, text, count=1), encoding='utf-8')
            changes.append(f"{entry['doc']}: {hits[0].group(0).strip()}  ->  {new.strip()}")
        else:
            problems.append(f"{entry['doc']}: {entry['name']} is not the run's: " + '; '.join(
                f'{k} is {a} in the document, {b} in the manifest' for k, (a, b) in sorted(bad.items())))
    problems += _dax(root, manifest, write, changes)
    return problems, changes


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    manifest = RM.build()
    if '--show' in argv:
        print(json.dumps(manifest, indent=1, sort_keys=True))
    write = '--write' in argv
    problems, changes = check(write=write)
    for line in changes:
        print('changed:', line)
    if write and changes:
        problems, _ = check(write=False)      # re-read from disk: the check that guards the run has to pass now
    for line in problems:
        print('STALE:', line)
    if problems:
        print(f'{len(problems)} figure(s) in the documents are not the run\'s (run {manifest["run_date"]}: '
              f'{manifest["postings"]:,} postings, {manifest["courses"]:,} courses, {manifest["placed"]:,} placed)')
        return 1
    print(f'documents match the run manifest (run {manifest["run_date"]}: {manifest["postings"]:,} postings, '
          f'{manifest["courses"]:,} courses, {manifest["placed"]:,} placed, {manifest["unplaced"]:,} unplaced)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
