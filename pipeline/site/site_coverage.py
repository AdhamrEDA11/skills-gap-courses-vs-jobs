import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""What each board reports, and how much of it this run read, as the site states it.

Until 12 December 2026 the pages did not say it. himalayas is read at a fixed depth, 7,800 records, out of a board
whose own API reports 122,682 postings, and every page counted that 6.4% slice into "postings the employer still
lists" without a word about it: an employer reading the headline would reasonably think 22,936 is what those boards
list. The same gap was on the sources page, on the trends page and in the 74-page master.

The record is data/history/source_coverage.csv, one row per source per run, written by the collector
(pipeline/collect/source_coverage.py): what the board reports, what the run read, and one of full, sampled, partial or unknown.
This module turns those rows into the sentence and the table the pages carry, for the run each page shows. Nothing
here is typed: a run that recorded no coverage gets a block that says so instead of a number.

The block sits between the markers below and reads one committed file, so it can be re-rendered without the warehouse:

  python pipeline/site/site_coverage.py --write    re-render the block inside the committed pages (adds it if absent)
  python pipeline/site/site_coverage.py --check    exit 1 when a page's block disagrees with the data it describes
  python pipeline/site/site_coverage.py            print the block for the newest run in the record

.github/workflows/site.yml runs --write and commits, so a copy or wording fix publishes the same day instead of waiting
for the next daily refresh.

Two things changed on 12 December 2026, both from the auditor reading the served pages:

  * the sentence sat only in the block on index.html, p1.html and sources.html, so a reader landing on page 5 or page 8
    met derived figures with no sign that one board is a 6.4% recency slice. The "Read with these limits" box every
    page carries now holds it, rendered from the same record: the pages that also carry the block state it once, in the
    block, and the rest state it in the box.
  * a reader who never scrolled to the foot of page 2, 5 or 8 saw a postings count as the market, so those three pages
    now carry the same fact, from the same record, directly under the page title.
  * the clause said the board "reports" 122,682. The record's own note says that total was the board's answer when we
    read it and the board gave a different total hours later, so the sentence says when the total was read.

A third gap closed on 12 December 2026: nothing on the site said how a posting is counted, so the headline number could
not be read. Page 7 showed the gate's name, "G12 dedup_key is set, unique among current postings, and every duplicate
points at a kept posting", which says the key is unique, not what the key is. The block now states the definition beside
the postings figures, in the words of the record that defines the column (reference/column_descriptions.csv,
stg_job.dedup_key): company, title and country, so a role advertised in several cities in one country is one posting and
separate listings resolved to different countries count separately. One listing naming several countries stays one.
The fields are read from that description, not typed here, so a key that
gains a field changes the sentence and tests/test_site_coverage.py fails if the two drift.
"""
import argparse
import csv
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import source_coverage as SC
import family_finding

FILE = SC.FILE
DICT = ROOT / 'reference' / 'column_descriptions.csv'   # the record that defines the key a posting is counted by
KEY = ('stg_job', 'dedup_key')
SITE = ROOT / 'site'
PAGES = ('index.html', 'p1.html', 'p2.html', 'p3.html', 'p4.html', 'p5.html', 'p6.html', 'p7.html', 'p8.html',
         'sources.html')
BEGIN = '<!-- source-coverage:begin run={run} -->'
BEGIN_ONE = '<!-- source-coverage:begin run={run} table=no -->'   # the sentence without the table: the home page
END = '<!-- source-coverage:end -->'
MARKER = re.compile(r'<!-- source-coverage:begin run=(\d{4}-\d{2}-\d{2})( table=no)? -->')
PAGE_RUN = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
HEADLINE_PAGES = ('p2.html', 'p5.html', 'p8.html')   # the pages whose first figure is a postings count
HEADLINE_BEGIN = '<!-- sample-clause:begin run={run} -->'
HEADLINE_END = '<!-- sample-clause:end -->'
HEADLINE_MARKER = re.compile(r'<!-- sample-clause:begin run=(\d{4}-\d{2}-\d{2}) -->')
LIMITS_BEGIN = '<!-- limits:begin run={run} -->'
LIMITS_END = '<!-- limits:end -->'
LIMITS_MARKER = re.compile(r'<!-- limits:begin run=(\d{4}-\d{2}-\d{2}) -->')
# the paragraph every page already rendered, before the sampling line went into it
LIMITS_HTML = re.compile(r'<div class="note"><b>Read with these limits\.</b>.*?</div>', re.S)
FOOTER = "<div class='src'>"
# No figure goes in this line, or in the sentence above it: this string is re-rendered into every page from the constant
# alone, without the warehouse, so a number written here could never be recomputed on the day a reader meets it. What it
# states is a property of the catalogues rather than of one day's counts, and page 6 states how far each family gets with
# that day's own figures (pipeline/site/family_finding.py, from the run's fact_family_path).
COVERAGE_LINE = ('<b>Path coverage depends on which course details can be published.</b> '
                 + family_finding.CLAIM + ' Page 6 states how far each family gets.')
LIMITS_BASE = ('<b>Read with these limits.</b> Job sources are remote-first or Europe-based boards (Himalayas: remote worldwide; Arbeitnow: Germany and EU; Jobicy, Remote OK, Remotive: remote) plus the career boards of a curated list of employers, mostly technology companies (Greenhouse, Lever, Ashby), so this is <b>not</b> the whole labour market. Skills are counted by word match (a mention, not depth or proficiency). Course counts include free and paid entries from MIT, Microsoft Learn and freeCodeCamp, which are strong in technical fields and thin in sales, HR, healthcare and similar fields. No value is estimated or converted. ' + COVERAGE_LINE)
TAIL = ' That source is a recency window on the board, not the board: a share of this sample is not a share of it.'
# where the block goes on a page that does not carry it yet: page 1 puts it in front of the blocked-sources box, which
# follows the limits note; the sources page puts it in front of its blocked list
ANCHORS = {'index.html': '<div class="blocked">', 'p1.html': '<div class="blocked">',
           'sources.html': '<p class="note"><b>What the board check does and does not do.</b>'}
KIND = {'sampled': 'read at a fixed depth', 'partial': 'stopped before its end'}
E = html.escape


def num(value):
    """7,800 from '7800', '' from nothing: a figure the record does not hold is never printed as a zero."""
    text = str(value or '').strip()
    return f'{int(float(text)):,}' if text else ''


def pct(row):
    share = (row.get('share') or '').strip()
    return f'{100 * float(share):.1f}%' if share else '&mdash;'


def run_rows(run, path=FILE):
    """This run's coverage rows, deepest pull first."""
    rows = [r for r in SC.rows(path) if r.get('run_date') == run]
    return sorted(rows, key=lambda r: (-int(float(r.get('records_read') or 0)), r.get('source') or ''))


def reconstructed(row):
    return (row.get('note') or '').startswith(SC.RECONSTRUCTED)


def windows(rows):
    """The pulls that did not reach the end of their board: a fixed depth, or one that stopped early."""
    return [r for r in rows if (r.get('coverage') or '') in KIND]


def depth(r):
    """One board's depth in the words the record supports: the total is the one the board gave when we read it.

    The record's own note for the reconstructed day says the board reported a different total hours later, so the
    sentence says when the total was read instead of claiming it is what the board reports now.
    """
    total, share = (r.get('reported_total') or ''), (r.get('share') or '')
    if not (str(total).strip() and str(share).strip()):
        # a pull that did not capture the board's total: name the depth, say the total is missing, and never print a
        # share it cannot compute (an empty total rendered as "of the  postings ... (—)" before this)
        return (f"<b>{E(r['source'])}</b> was {KIND[r['coverage']]}: {num(r['records_read'])} records, with the "
                'board\'s total not captured this run, so no share of it can be stated')
    return (f"<b>{E(r['source'])}</b> was {KIND[r['coverage']]}: {num(r['records_read'])} of the "
            f"{num(r['reported_total'])} postings it reported when we read it ({pct(r)})")


def sentence(rows):
    """The disclosure, in the same words the documents use: the depth, the board's own total, and the share."""
    lead = ('<b>What this run actually read.</b> The figures on every page come from these pulls, and they are not '
            'the whole market. ')
    found = windows(rows)
    if not found:
        unknown = [r['source'] for r in rows if (r.get('coverage') or '') not in ('full', 'sampled', 'partial')]
        if unknown:
            return (lead + f"{len(unknown)} source{'s' if len(unknown) != 1 else ''} ({', '.join(E(u) for u in unknown)}) "
                    'recorded neither the total the board reports nor an end to the pull, so no share can be stated for '
                    'them.')
        return lead + 'Every source was read to its end this run.'
    return lead + '; '.join(depth(r) for r in found) + '.' + TAIL


def limits(run, path=FILE, with_sampling=True):
    """The "Read with these limits" box every page carries, marked so it re-renders without the warehouse.

    with_sampling puts the sampling sentence in the box itself, for a page that carries no coverage block of its own:
    a reader on page 5 or page 8 meets derived figures and, beside them, the one limit that changes how they read. The
    three pages that carry the block say it there instead, so no page says it twice and none says it zero times.
    """
    rows = run_rows(run, path)
    text = LIMITS_BASE
    if with_sampling:
        found = windows(rows)
        if found:
            text += ' <b>One source is a sample, not a total.</b> ' + '; '.join(depth(r) for r in found) + '.' + TAIL
        elif not rows:
            text += (' The run these pages show recorded no coverage, so how deep each pull went is unknown, and a '
                     'share stated here would not be in the record.')
    return f'{LIMITS_BEGIN.format(run=run)}\n<div class="note">{text}</div>\n{LIMITS_END}'


def sample_clause(run, path=FILE):
    """One line beside the page's first figures, for a page whose headline is a postings count.

    A reader who never scrolls to the foot of page 2, 5 or 8 sees a postings count presented as the market, while the
    box that says one board is a sample sits at the end of the page. This puts the same fact, from the same record,
    directly under the page title. Returns '' when the run sampled nothing: a page states no limit it does not have.
    """
    found = windows(run_rows(run, path))
    if not found:
        return ''
    return (HEADLINE_BEGIN.format(run=run) + '\n<p class="note">'
            + '<b>One source is a sample, not a total.</b> ' + '; '.join(depth(r) for r in found)
            + ', and the postings counted on this page include that slice. The limits are at the foot of this page.</p>\n'
            + HEADLINE_END)


def table(rows):
    head = '<tr><th>Source</th><th>Records read</th><th>The board reported</th><th>Coverage</th><th>Share</th></tr>'
    body = ''.join(
        f"<tr><td>{E(r['source'])}</td><td>{num(r['records_read']) or '&mdash;'}</td>"
        f"<td>{num(r.get('reported_total')) or '&mdash;'}</td><td>{E(r.get('coverage') or 'unknown')}</td>"
        f"<td>{pct(r)}</td></tr>" for r in rows)
    return f'<table>{head}{body}</table>'


def caption(run, rows):
    text = (f'Coverage as the collector recorded it for the {run} run: <b>full</b> is every page the endpoint offers, '
            '<b>sampled</b> a fixed depth of a board that reports a bigger total, <b>partial</b> a pull that stopped '
            'early, <b>unknown</b> no total stated and no proven end. Records read is what the collector pulled before '
            'cleaning; the postings on the other pages are what survived cleaning.')
    rec = sorted({r['source'] for r in rows if reconstructed(r)})
    if rec:
        text += (f" <b>Reconstructed after the run.</b> The {run} run did not write this record, so it was put "
                 'together from what the run did leave: records read from its own log (data/history/run_daily.csv), '
                 "himalayas' total from what the board's own API reported that day, and every other board's total "
                 'unknown because the run did not record it, which is why those rows say unknown rather than full. '
                 'The next run records all of it itself.')
    return f'<p class="note">{text}</p>'


def key_definition(path=None):
    """The record's own description of the column every duplicate figure turns on, or '' when it describes none."""
    with open(path or DICT, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if (r.get('table'), r.get('column')) == KEY:
                return (r.get('description') or '').strip()
    return ''


def key_fields(path=None):
    """The fields the record says the key is built from, in its order: 'company', 'title', 'country'.

    The description opens by naming them, "Normalised company, normalised title and resolved country joined with a
    vertical bar", so this is the record's own list. Nothing here lists the fields itself: a key that gains one
    changes the sentence, and the test fails when the page and the record disagree.
    """
    head = key_definition(path).split(' joined with')[0]
    fields = []
    for part in head.replace(' and ', ', ').split(','):
        words = [w for w in part.split() if w.lower() not in ('normalised', 'normalized', 'resolved')]
        if words:
            fields.append(' '.join(words).lower())
    return fields


def dedup_clause(path=None):
    """What one row is, in reader-facing words, for the block that explains the postings figures.

    A reader cannot interpret a postings count without it, and the gate's own name on page 7 describes the key's
    uniqueness rather than the key. The wording follows the record: the fields it names, and the two consequences that
    hold while city is not one of them and country is. A record that does not describe the key yields no sentence, and
    main() then refuses to write, so a missing record is a fault rather than a silent deletion.
    """
    fields = key_fields(path)
    if not fields:
        return ''
    listed = fields[0] if len(fields) == 1 else ', '.join(fields[:-1]) + ' and ' + fields[-1]
    text = f'<b>One row per posting.</b> Each posting is counted once per {listed}. '
    if 'city' in fields:
        text += 'A role advertised in several cities counts once for each of them.'
    else:
        text += ('City is not part of that key, so a role advertised in several cities in one country appears once.')
    if {'company', 'title', 'country'} <= set(fields):
        text += (' Separate listings for the same company and title count separately when they resolve to different '
                 'countries. A single listing that names several countries still counts once.')
    return text


# This heading anchors the method beside the trends page's own posting totals.
POSTING_TOTALS = '<h3>Postings in scope (the job denominator) by run date</h3>'
POSTING_METHOD = re.compile(r'<p class="note" id="posting-count-method">.*?</p>', re.S)


def posting_count_note():
    text = dedup_clause()
    return f'<p class="note" id="posting-count-method">{text}</p>' if text else ''


def block(run, path=FILE, table_rows=True):
    """The whole block for one run, markers included: the sentence alone, or the sentence and the per-source table."""
    rows = run_rows(run, path)
    out = [(BEGIN if table_rows else BEGIN_ONE).format(run=run)]
    if not rows:
        note = ('<b>What this run actually read.</b> The '
                f'{run} run recorded no coverage, so this page states no share of any board: the depth each pull '
                'reached is unknown, and a figure invented here would be worse than this sentence. The record '
                '(data/history/source_coverage.csv) is written by the collector, and the first run to write it '
                'fills this block.')
    else:
        note = sentence(rows)
    dedup = dedup_clause()   # how a posting is counted, beside the figures it explains, from the record's own key
    if dedup:
        note += ' ' + dedup
    out.append(f'<div class="note">{note}</div>')
    if rows and table_rows:
        out.append('<div class="box"><h3>What each board reports, and what this run read</h3>'
                   f'{table(rows)}{caption(run, rows)}</div>')
    out.append(END)
    return '\n'.join(out)


def summary(run, path=FILE):
    """One sentence for a page that already shows its own table: the deepest window, or nothing to add."""
    rows = run_rows(run, path)
    found = windows(rows)
    if not found:
        return ''
    first = found[0]
    return (depth(first) + ', a recency window rather than a board total. What each board reported when the run read '
            'it, and what this run read, is in the table on page 1 and the sources page.')


def page_run(text):
    """The run a page says its data is from, or None when it cannot be read."""
    match = PAGE_RUN.search(text)
    return match.group(1) if match else None


SOURCE_CAPTION_OLD = ('Rows loaded counts what each source returned. A posting that appears in two sources is '
                      'counted once on the analysis pages and expired postings are dropped, so the totals there '
                      'are lower than the sum of this column.')
SOURCE_CAPTION = ('Rows loaded counts rows kept in the warehouse after cleaning. Records read in the coverage table '
                  'counts what each source returned before cleaning. The postings totals on the analysis pages also '
                  'exclude duplicates and expired postings.')
PATH_RULE_OLD = ('Course titles must support the credited skill, with a documented exact MIT topic as the sole '
                 'exception. Description mentions do not qualify.')
PATH_RULE_MARKED = re.compile(r'<!-- path-evidence:begin -->.*?<!-- path-evidence:end -->', re.S)


def path_rule_note(run, path=None):
    from path_evidence import MIT_DATA_SCIENCE_KEYS

    text = 'Course titles must support the credited skill. Description mentions do not qualify.'
    path = Path(path or ROOT / 'data/history/fact_family_path.csv')
    if path.is_file():
        with path.open(encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                if (row['run_date'] != run or row['course_key'] not in MIT_DATA_SCIENCE_KEYS
                        or 'Data Science' not in row['new_skills'].split(', ')):
                    continue
                text += (f' Exact-topic exception: {html.escape(row["title"])} adds Data Science in '
                         f'{html.escape(row["role_family"])} (step {int(row["step"])}), because MIT explicitly '
                         'lists Data Science as a course topic.')
    return f'<!-- path-evidence:begin -->{text}<!-- path-evidence:end -->'


def render_page(name, text, run, path=FILE):
    """(new text, how) for one page: both blocks re-rendered where they sit, or inserted where the page lacks one."""
    new, how = text, []
    if name == 'sources.html' and SOURCE_CAPTION_OLD in new:
        new = new.replace(SOURCE_CAPTION_OLD, SOURCE_CAPTION, 1)
        how.append('rows-loaded caption updated')
    if name == 'p6.html':
        note = path_rule_note(run)
        if PATH_RULE_MARKED.search(new):
            new = PATH_RULE_MARKED.sub(lambda _: note, new, count=1)
        elif PATH_RULE_OLD in new:
            new = new.replace(PATH_RULE_OLD, note, 1)
        how.append('path evidence note rendered')
    marker = MARKER.search(new)
    if marker:
        end = new.find(END, marker.end())
        if end < 0:
            return None, 'the coverage block has an opening marker and no closing one'
        new = new[:marker.start()] + block(run, path, table_rows=not marker.group(2)) + new[end + len(END):]
        how.append('coverage block re-rendered')
    elif name in ANCHORS:
        anchor = ANCHORS[name]
        if anchor not in new:
            return None, f'no source-coverage block and no anchor ({anchor!r}) to put one in front of'
        at = new.find(anchor)
        new = new[:at] + block(run, path) + '\n' + new[at:]
        how.append('coverage block inserted')
    if name == 'p7.html':
        note = posting_count_note()
        if POSTING_METHOD.search(new):
            new = POSTING_METHOD.sub(lambda _: note, new, count=1)
        elif POSTING_TOTALS in new:
            at = new.find('</table>', new.index(POSTING_TOTALS))
            if at < 0:
                return None, 'the posting totals table is not closed'
            at += len('</table>')
            new = new[:at] + note + new[at:]
        else:
            return None, 'no posting totals heading to put the counting method beside'
        how.append('posting-count method rendered')
    # the three pages whose first figure is a postings count say it beside that figure as well
    if name in HEADLINE_PAGES:
        clause = sample_clause(run, path)
        found = HEADLINE_MARKER.search(new)
        if found:
            end = new.find(HEADLINE_END, found.end())
            if end < 0:
                return None, 'the sample clause has an opening marker and no closing one'
            new = new[:found.start()] + (clause if clause else '') + new[end + len(HEADLINE_END):]
            how.append('sample clause re-rendered' if clause else 'sample clause removed')
        elif clause:
            # the page title, not the site title in the header: this one sits inside <main>
            at = new.find('<main><h1>')
            if at < 0:
                return None, 'no <main> page title to put the sample clause under'
            at = new.find('</h1>', at)
            if at < 0:
                return None, 'the page title is not closed'
            at += len('</h1>')
            new = new[:at] + clause + new[at:]
            how.append('sample clause added')
    # the limits box: on a page that carries no coverage block, the sampling sentence belongs in this box
    with_sampling = '<!-- source-coverage:begin' not in new
    box = limits(run, path, with_sampling)
    found = LIMITS_MARKER.search(new)
    if found:
        end = new.find(LIMITS_END, found.end())
        if end < 0:
            return None, 'the limits box has an opening marker and no closing one'
        new = new[:found.start()] + box + new[end + len(LIMITS_END):]
        how.append('limits box re-rendered')
    else:
        plain = LIMITS_HTML.search(new)
        if plain:
            new = new[:plain.start()] + box + new[plain.end():]
            how.append('limits box wrapped')
        elif FOOTER in new:
            at = new.find(FOOTER)
            new = new[:at] + box + '\n' + new[at:]
            how.append('limits box added')
        else:
            return None, 'no limits box and no footer to put one in front of'
    return new, ' and '.join(how)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true', help='re-render the block inside the committed pages')
    ap.add_argument('--check', action='store_true', help='exit 1 when a page disagrees with the record')
    ap.add_argument('--site', default=str(SITE))
    ap.add_argument('--coverage', default=str(FILE))
    a = ap.parse_args(argv)
    site = Path(a.site)
    cov = Path(a.coverage)
    if (a.write or a.check) and not key_definition():
        print(f'PROBLEM: {DICT.name} holds no description of {KEY[0]}.{KEY[1]}, so the pages cannot say how a posting '
              'is counted; nothing is written and the block is left as it stands')
        return 1
    if not (a.write or a.check):
        runs = sorted({r['run_date'] for r in SC.rows(cov)})
        if not runs:
            print(f'{cov.name} holds no rows yet: no run has recorded what its sources report')
            return 0
        print(block(runs[-1], cov))
        return 0
    stale, changed, broke = [], [], []
    for name in PAGES:
        path = site / name
        if not path.exists():
            broke.append(f'{name}: missing from {site}')
            continue
        text = path.read_text(encoding='utf-8')
        run = page_run(text)
        if run is None:
            broke.append(f'{name}: no "Data collected YYYY-MM-DD" line, so nobody can say which run its figures are')
            continue
        new, how = render_page(name, text, run, cov)
        if new is None:
            broke.append(f'{name}: {how}')
            continue
        if new == text:
            print(f'{name}: block matches the {run} record')
            continue
        if a.write:
            path.write_text(new, encoding='utf-8')
            changed.append(f'{name}: {how} for the {run} run')
            print(f'{name}: {how} for the {run} run')
        else:
            stale.append(f'{name}: the block does not match the {run} record ({how} would change it)')
    for line in broke:
        print(f'PROBLEM: {line}')
    for line in stale:
        print(f'STALE: {line}')
    if broke or (a.check and stale):
        return 1
    if a.check and changed:
        print(f'{len(changed)} page(s) would change; run --write to re-render them')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
