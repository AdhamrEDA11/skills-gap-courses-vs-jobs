"""The site says how deep each pull went, in words that come from the run's own record (pipeline/site_coverage.py).

On 12 December 2026 the served page carried a limits paragraph that said the sources are remote-first and Europe-based
and that this is not the whole labour market, and nothing about himalayas being read 7,800 records deep out of a board
that reports 122,682: an employer reading 22,936 would reasonably believe that is what those boards list. The pages now
carry the sentence and the per-source table, rendered from data/history/source_coverage.csv for the run the page shows.

What is held here:
  * the sentence states the depth, the board's own total and the share, from the record and nothing else;
  * a run with no record says so and states no share, rather than inventing one;
  * a row reconstructed after its run is labelled on the page;
  * every committed page's block is what the record renders now, so a copy edit that drifts from the data fails.
"""
import csv
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import site_coverage as SCV
import source_coverage as SC

FIELDS = ['run_date', 'source', 'reported_total', 'records_read', 'coverage', 'share', 'note']


def fixture(rows):
    path = Path(tempfile.mkdtemp()) / 'source_coverage.csv'
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, '') for c in FIELDS})
    return path


def row(day, source, read, reported='', coverage='unknown', share='', note=''):
    return {'run_date': day, 'source': source, 'records_read': read, 'reported_total': reported,
            'coverage': coverage, 'share': share, 'note': note}


# the sentence: the depth, the board's own total and the share, and the words that stop a reader reading it as a census
p = fixture([row('2026-12-13', 'himalayas', 7800, 122682, 'sampled', 0.0636),
             row('2026-12-13', 'arbeitnow', 4525, '', 'full')])
text = SCV.block('2026-12-13', p)
assert 'himalayas</b> was read at a fixed depth: 7,800 of the 122,682 postings it reports (6.4%)' in text, text
assert 'a recency window on the board, not the board' in text, text
assert 'run=2026-12-13' in text and text.rstrip().endswith('<!-- source-coverage:end -->'), text
assert '<td>arbeitnow</td><td>4,525</td>' in text, 'every source in the record is in the table'
assert 'Reconstructed after the run' not in text, 'a record the run wrote is not labelled reconstructed'

# a run that recorded nothing states no share: an invented figure is worse than the sentence that says so
none = SCV.block('2026-12-14', p)
assert 'recorded no coverage' in none and '%' not in none, none

# a row written after its run is labelled, and says which part of it came from where
rec = fixture([row('2026-12-13', 'himalayas', 7800, 122682, 'sampled', 0.0636, SC.RECONSTRUCTED + ' written later')])
assert 'Reconstructed after the run' in SCV.block('2026-12-13', rec), 'a reconstructed row must be labelled on the page'
assert 'unknown rather than full' in SCV.block('2026-12-13', rec)

# the home page carries the sentence and not the table; the pages that carry the table say so in the marker
one = SCV.block('2026-12-13', p, table_rows=False)
assert 'table=no' in one and '<table>' not in one and 'fixed depth' in one, one

# every committed page is what the record renders now: a copy edit that drifts from the numbers fails here, and so does
# a page whose block describes a different run from the one it says its data is from
for name in SCV.PAGES:
    page = ROOT / 'site' / name
    text = page.read_text(encoding='utf-8')
    run = SCV.page_run(text)
    assert run, f'{name} does not say which run its data is from'
    marker = SCV.MARKER.search(text)
    assert marker, f'{name} carries no source-coverage block: the disclosure is missing from a served page'
    assert marker.group(1) == run, f'{name} describes the {marker.group(1)} run and shows the {run} run'
    new, how = SCV.render_page(name, text, run)
    assert new == text, f'{name} does not say what the record holds now ({how} would change it)'

# and the record the pages read: the row that carries the claim is himalayas on the run the site serves
served = SCV.page_run((ROOT / 'site' / 'p1.html').read_text(encoding='utf-8'))
rows = SCV.run_rows(served)
himalayas = [r for r in rows if r['source'] == 'himalayas']
if himalayas:
    h = himalayas[0]
    assert int(h['records_read']) < int(h['reported_total']), h
    assert h['coverage'] == 'sampled', h
print(f'ok site coverage: {len(rows)} source(s) on the {served} pages, '
      f'himalayas {himalayas[0]["records_read"]} of {himalayas[0]["reported_total"]}' if himalayas
      else f'ok site coverage: the {served} pages state that run recorded no coverage')
