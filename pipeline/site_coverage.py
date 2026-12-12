#!/usr/bin/env python3
"""What each board reports, and how much of it this run read, as the site states it.

Until 12 December 2026 the pages did not say it. himalayas is read at a fixed depth, 7,800 records, out of a board
whose own API reports 122,682 postings, and every page counted that 6.4% slice into "postings the employer still
lists" without a word about it: an employer reading the headline would reasonably think 22,936 is what those boards
list. The same gap was on the sources page, on the trends page and in the 74-page master.

The record is data/history/source_coverage.csv, one row per source per run, written by the collector
(pipeline/source_coverage.py): what the board reports, what the run read, and one of full, sampled, partial or unknown.
This module turns those rows into the sentence and the table the pages carry, for the run each page shows. Nothing
here is typed: a run that recorded no coverage gets a block that says so instead of a number.

The block sits between the markers below and reads one committed file, so it can be re-rendered without the warehouse:

  python pipeline/site_coverage.py --write    re-render the block inside the committed pages (adds it if absent)
  python pipeline/site_coverage.py --check    exit 1 when a page's block disagrees with the data it describes
  python pipeline/site_coverage.py            print the block for the newest run in the record

.github/workflows/site.yml runs --write and commits, so a copy or wording fix publishes the same day instead of waiting
for the next daily refresh.
"""
import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import source_coverage as SC

FILE = SC.FILE
SITE = ROOT / 'site'
PAGES = ('index.html', 'p1.html', 'sources.html')
BEGIN = '<!-- source-coverage:begin run={run} -->'
BEGIN_ONE = '<!-- source-coverage:begin run={run} table=no -->'   # the sentence without the table: the home page
END = '<!-- source-coverage:end -->'
MARKER = re.compile(r'<!-- source-coverage:begin run=(\d{4}-\d{2}-\d{2})( table=no)? -->')
PAGE_RUN = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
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


def sentence(rows):
    """The disclosure, in the same words the documents use: the depth, the board's own total, and the share."""
    windows = [r for r in rows if (r.get('coverage') or '') in KIND]
    lead = ('<b>What this run actually read.</b> The figures on every page come from these pulls, and they are not '
            'the whole market. ')
    if not windows:
        return lead + 'Every source was read to its end this run, or reports no total and paged to one.'
    parts = []
    for r in windows:
        parts.append(f"<b>{E(r['source'])}</b> was {KIND[r['coverage']]}: {num(r['records_read'])} of the "
                     f"{num(r['reported_total'])} postings it reports ({pct(r)})")
    return (lead + '; '.join(parts) + '. That source is a recency window on the board, not the board: a share of '
            'this sample is not a share of it.')


def table(rows):
    head = '<tr><th>Source</th><th>Records read</th><th>The board reports</th><th>Coverage</th><th>Share</th></tr>'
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


def block(run, path=FILE, table_rows=True):
    """The whole block for one run, markers included: the sentence alone, or the sentence and the per-source table."""
    rows = run_rows(run, path)
    out = [(BEGIN if table_rows else BEGIN_ONE).format(run=run)]
    if not rows:
        out.append('<div class="note"><b>What this run actually read.</b> The '
                   f'{run} run recorded no coverage, so this page states no share of any board: the depth each pull '
                   'reached is unknown, and a figure invented here would be worse than this sentence. The record '
                   '(data/history/source_coverage.csv) is written by the collector, and the first run to write it '
                   'fills this block.</div>')
    else:
        out.append(f'<div class="note">{sentence(rows)}</div>')
        if table_rows:
            out.append('<div class="box"><h3>What each board reports, and what this run read</h3>'
                       f'{table(rows)}{caption(run, rows)}</div>')
    out.append(END)
    return '\n'.join(out)


def summary(run, path=FILE):
    """One sentence for a page that already shows its own table: the deepest window, or nothing to add."""
    rows = run_rows(run, path)
    windows = [r for r in rows if (r.get('coverage') or '') in KIND]
    if not windows:
        return ''
    first = windows[0]
    return (f"{E(first['source'])} was {KIND[first['coverage']]}: {num(first['records_read'])} of the "
            f"{num(first['reported_total'])} postings it reports ({pct(first)}), a recency window rather than a board "
            'total. What each board reports, and what this run read, is in the table on page 1 and the sources page.')


def page_run(text):
    """The run a page says its data is from, or None when it cannot be read."""
    match = PAGE_RUN.search(text)
    return match.group(1) if match else None


def render_page(name, text, run, path=FILE):
    """(new text, how) for one page: re-rendered in place, or inserted in front of the page's anchor."""
    marker = MARKER.search(text)
    if marker:
        end = text.find(END, marker.end())
        if end < 0:
            return None, 'the block has an opening marker and no closing one'
        return (text[:marker.start()] + block(run, path, table_rows=not marker.group(2))
                + text[end + len(END):], 're-rendered')
    anchor = ANCHORS.get(name)
    if not anchor or anchor not in text:
        return None, f'no source-coverage block and no anchor ({anchor!r}) to put one in front of'
    at = text.find(anchor)
    return text[:at] + block(run, path) + '\n' + text[at:], 'inserted'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true', help='re-render the block inside the committed pages')
    ap.add_argument('--check', action='store_true', help='exit 1 when a page disagrees with the record')
    ap.add_argument('--site', default=str(SITE))
    ap.add_argument('--coverage', default=str(FILE))
    a = ap.parse_args(argv)
    site = Path(a.site)
    cov = Path(a.coverage)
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
