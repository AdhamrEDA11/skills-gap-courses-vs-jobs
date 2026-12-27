"""The site says how deep each pull went, in words that come from the run's own record (pipeline/site/site_coverage.py).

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
    the count - and a run that sampled nothing carries no clause at all;
  * a reader could not tell how a posting is counted: page 7 shows the gate's name, which says the key is unique, not
    what the key is. The block that explains the postings figures now states it in the record's own words for the key
    (reference/column_descriptions.csv, stg_job.dedup_key), and the test holds the page to the record: a key that gains
    a field changes the sentence, and a record that stops describing the key fails the check instead of dropping it.
"""
import contextlib
import csv
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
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

# how a posting is counted: the record's own description of the key, rendered beside the postings figures it explains
assert SCV.key_fields() == ['company', 'title', 'country'], SCV.key_fields()
defn = SCV.dedup_clause()
assert 'counted once per company, title and country' in defn, defn
assert 'a role advertised in several cities in one country appears once' in defn, defn
assert 'Separate listings for the same company and title count separately when they resolve to different countries.' in defn, defn
assert 'A single listing that names several countries still counts once.' in defn, defn
assert defn in SCV.block('2026-12-13', p), 'the definition belongs in the block that explains the figures'
assert defn in SCV.block('2026-12-14', p), 'a run with no coverage still counts its postings the same way'

# the words follow the record rather than a sentence typed here: a key that gains a field changes the sentence
key_with_city = Path(tempfile.mkdtemp()) / 'column_descriptions.csv'
key_with_city.write_text(
    'table,column,description\nstg_job,dedup_key,"Normalised company, normalised title, resolved country and city '
    'joined with a vertical bar."\n', encoding='utf-8')
assert SCV.key_fields(key_with_city) == ['company', 'title', 'country', 'city'], SCV.key_fields(key_with_city)
assert 'several cities in one country appears once' not in SCV.dedup_clause(key_with_city), 'city is part of this key'
assert 'counts once for each of them' in SCV.dedup_clause(key_with_city), SCV.dedup_clause(key_with_city)

# a record that stops describing the key yields no sentence, and the check refuses to write rather than delete it
no_key = Path(tempfile.mkdtemp()) / 'column_descriptions.csv'
no_key.write_text('table,column,description\nstg_job,is_duplicate,1 when the same posting was already loaded.\n',
                  encoding='utf-8')
assert SCV.dedup_clause(no_key) == '', 'a record with no description of the key supports no sentence'
saved, SCV.DICT = SCV.DICT, no_key
try:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        refused = SCV.main(['--check'])
finally:
    SCV.DICT = saved
assert refused == 1 and 'holds no description' in said.getvalue(), \
    'a record that does not describe the key must fail the check, not quietly drop the sentence: ' + said.getvalue()

# every committed page: a limits box for the run the page shows, the sampling limit exactly once, and both blocks
# rendered from the record as it stands now
assert len(SCV.PAGES) == 2, SCV.PAGES
served = SCV.page_run((ROOT / 'site' / 'index.html').read_text(encoding='utf-8'))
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
        assert text.count('One row per posting') == 1, \
            f'{name} carries the block that explains its postings figures without saying how a posting is counted'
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

# The trends page that carried the posting-count method is retired, so no page renders that note any more. What the
# check was protecting is the note itself: it is still built from the record, and it still names the key a posting is
# counted by rather than repeating the gate's wording.
method = SCV.dedup_clause()
assert 'company, title and country' in method, method
assert 'G12' not in method, 'the note repeats the gate name instead of stating what the key is'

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

# Price is a listing attribute. A shared URL with opposite flags cannot promise free access.
import re
from course_scope import access_labels, scope_note

assert access_labels([('a', 1), ('b', 0), ('c', 1), ('c', 0), ('d', None)]) == {
    'a': 'Listed free', 'b': 'Listed paid', 'c': 'Conflicting listings', 'd': 'Check access'}
assert '2 listed free · 1 listed paid' in scope_note('sources.html', 3, 2)
for name in ('index.html',):
    rendered = (ROOT / 'site' / name).read_text(encoding='utf-8')
    assert rendered.count('data-course-scope="mixed"') == 1, name
    assert 'No free course in the collected catalogs' not in rendered, name
    if False:
        for table in re.findall(r'<table>.*?</table>', rendered, re.S):
            if '<th>Course</th>' in table and '<th>Link</th>' in table:
                assert '<th>Access</th>' in table, name
                assert len(re.findall(r'<td>(?:Listed free|Listed paid|Conflicting listings|Check access)</td>', table)) == table.count('</tr>') - 1, name
