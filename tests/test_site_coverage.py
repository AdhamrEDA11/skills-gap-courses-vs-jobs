"""The site says how deep each pull went, in words that come from the run's own record (pipeline/site_coverage.py).

On 12 December 2026 the served page carried a limits paragraph that said the sources are remote-first and Europe-based
and that this is not the whole labour market, and nothing about himalayas being read 7,800 records deep out of a board
that reported 122,682: an employer reading 22,936 would reasonably believe that is what those boards list. The pages
now carry the sentence and the per-source table, rendered from data/history/source_coverage.csv for the run the page
shows.

The auditor then read the served pages and found two gaps, both held here:

  * the sentence sat only in the block on index.html, p1.html and sources.html, so a reader landing on page 5 or page 8
    met derived figures with no sign of the sampling. Every page's "Read with these limits" box now carries it, from
    the same record, and no page states it twice: the three pages with the block state it there, the box on the rest.
  * the clause said the board "reports" 122,682. The record's own note says the board gave that total when we read it
    and a different one hours later, so the sentence says when the total was read.

What is held here:
  * the sentence states the depth, the board's own total and the share, from the record and nothing else;
  * it says the total was what the board reported when we read it, not what the board reports;
  * a run with no record says so and states no share, rather than inventing one;
  * a row reconstructed after its run is labelled on the page;
  * every committed page carries a limits box, states the sampling limit there, and both blocks are what the record
    renders now, so a copy edit that drifts from the data fails;
  * the three pages whose first figure is a postings count carry the clause beside that figure, inside the body, above
    the count - and a run that sampled nothing carries no clause at all.
"""
import csv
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
assert 'himalayas</b> was read at a fixed depth: 7,800 of the 122,682 postings it reported when we read it (6.4%)' in text, text
assert 'postings it reports' not in text, 'the record does not support "reports": the board gave a different total hours later'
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

# the limits box: every page carries it, and a page with no coverage block of its own gets the sampling sentence in it
box = SCV.limits('2026-12-13', p)
assert 'limits:begin run=2026-12-13' in box and box.rstrip().endswith('<!-- limits:end -->'), box
assert 'Read with these limits.' in box, box
assert 'One source is a sample, not a total' in box, box
assert 'read at a fixed depth: 7,800 of the 122,682 postings it reported when we read it (6.4%)' in box, box
assert 'a recency window on the board, not the board' in box, box

# the three pages that carry the block say it there, so their box must not say it a second time
plain = SCV.limits('2026-12-13', p, with_sampling=False)
assert 'Read with these limits.' in plain and 'read at a fixed depth' not in plain, plain

# a run with no record states no share in the box either
no_box = SCV.limits('2026-12-14', p)
assert 'recorded no coverage' in no_box and '%' not in no_box, no_box

# the clause that sits beside a postings count: the same record, the same numbers, and nothing at all when the run
# sampled nothing (a page must not claim a limit it does not have)
clause = SCV.sample_clause('2026-12-13', p)
assert 'One source is a sample, not a total' in clause, clause
assert 'himalayas</b> was read at a fixed depth: 7,800 of the 122,682 postings it reported when we read it (6.4%)' in clause, clause
assert 'The limits are at the foot of this page' in clause, clause
assert SCV.sample_clause('2026-12-14', p) == '', 'a run that recorded nothing gets no clause beside a count'

# every committed page: a limits box for the run the page shows, the sampling limit exactly once, and both blocks
# rendered from the record as it stands now
assert len(SCV.PAGES) == 10, SCV.PAGES
served = SCV.page_run((ROOT / 'site' / 'p1.html').read_text(encoding='utf-8'))
served_rows = SCV.run_rows(served)
sampled = bool(SCV.windows(served_rows))
for name in SCV.PAGES:
    page = ROOT / 'site' / name
    text = page.read_text(encoding='utf-8')
    run = SCV.page_run(text)
    assert run, f'{name} does not say which run its data is from'
    box_at = SCV.LIMITS_MARKER.search(text)
    assert box_at, f'{name} carries no limits box: a reader meets its figures with no limits beside them'
    assert box_at.group(1) == run, f'{name} carries a limits box for the {box_at.group(1)} run and shows {run}'
    box_text = text[box_at.end():text.find(SCV.LIMITS_END, box_at.end())]
    assert 'Read with these limits.' in box_text, f'{name}: the limits box is not the limits paragraph'
    cov = SCV.MARKER.search(text)
    if name in SCV.ANCHORS:
        assert cov, f'{name} carries no source-coverage block: the disclosure is missing from a served page'
        assert cov.group(1) == run, f'{name} describes the {cov.group(1)} run and shows the {run} run'
        assert 'read at a fixed depth' not in box_text, f'{name}: the sampling limit is stated twice on one page'
    else:
        assert not cov, f'{name} carries a coverage block it has no anchor for'
        if sampled:
            assert 'read at a fixed depth' in box_text, f'{name} carries no sampling limit beside its figures'
    # the limits box states it on every page without a coverage block, and the three pages whose first figure is a
    # postings count state it beside that figure as well
    expected = (2 if name in SCV.HEADLINE_PAGES else 1) if sampled else 0
    seen = text.count('read at a fixed depth')
    assert seen == expected, f'{name} states the sampling limit {seen} time(s), expected {expected}'
    assert 'postings it reports' not in text, f'{name} still says what the board "reports"'
    new, how = SCV.render_page(name, text, run)
    assert new == text, f'{name} does not say what the record holds now ({how} would change it)'

# the three pages whose first figure is a postings count: the clause sits inside the page body, after the page title
# and before that figure, so a reader who never scrolls meets it with the count
for name in SCV.HEADLINE_PAGES:
    text = (ROOT / 'site' / name).read_text(encoding='utf-8')
    at = SCV.HEADLINE_MARKER.search(text)
    assert at, f'{name} shows a postings count with no sample clause beside it'
    assert at.group(1) == SCV.page_run(text), f'{name}: the clause names a different run from the page'
    body = text[at.end():text.find(SCV.HEADLINE_END, at.end())]
    assert 'One source is a sample, not a total' in body and 'The limits are at the foot of this page' in body, body
    if sampled:
        assert 'reported when we read it' in body, body
    main = text.find('<main><h1>')
    figures = [i for i in (text.find('class="card"', main), text.find('class="box"', main)) if i > 0]
    assert main < at.start() < min(figures or [len(text)]), f'{name}: the clause is not beside the first figure'
for name in set(SCV.PAGES) - set(SCV.HEADLINE_PAGES):
    assert not SCV.HEADLINE_MARKER.search((ROOT / 'site' / name).read_text(encoding='utf-8')), \
        f'{name} carries a sample clause it has no postings count to explain'

# and the record the pages read: the row that carries the claim is himalayas on the run the site serves
himalayas = [r for r in served_rows if r['source'] == 'himalayas']
if himalayas:
    h = himalayas[0]
    assert int(h['records_read']) < int(h['reported_total']), h
    assert h['coverage'] == 'sampled', h
print(f'ok site coverage: {len(SCV.PAGES)} pages on the {served} run, {len(served_rows)} source(s) in the record, '
      f'himalayas {himalayas[0]["records_read"]} of {himalayas[0]["reported_total"]}' if himalayas
      else f'ok site coverage: {len(SCV.PAGES)} pages on the {served} run, which recorded no coverage')
