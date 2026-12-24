"""A pull that captured no total must not cost the documents their sentence, or invent one.

On 12 December 2026 the himalayas row carried the board's total and the guide could state the depth and the share. If a
run's pull fails to capture that total the row is 'unknown' with no total and no share, and the documents still have to
describe it truthfully: the depth the run read, and the fact that the share cannot be stated. What they must never do is
fail the whole documents step (which would leave the stamp on an earlier run) or print a share built from a total the
board never gave, which is what an empty total rendered as "of the 0 postings" before this.
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import build_docs as B
import doc_numbers as DN
import site_coverage as S

CAPTURED = {'records_read': 7800, 'reported_total': 122682, 'coverage': 'sampled', 'share': 0.0636}
MISSING = {'records_read': 7800, 'reported_total': None, 'coverage': 'unknown', 'share': None}


def manifest(row):
    return {'source_coverage': {'himalayas': row}}


# doc_numbers owns the sentence in both states, and states no share it cannot compute
with_total = DN.fmt(manifest(CAPTURED), 'himalayas_depth', DN.TEXT)
assert with_total == 'the most recent 7,800 of the 122,682 records the board reports (6.4%)', with_total
without = DN.fmt(manifest(MISSING), 'himalayas_depth', DN.TEXT)
assert without == "the most recent 7,800 records, with the board's total not captured this run", without
assert '%' not in without and '0 postings' not in without, without
# a run that recorded no depth at all still fails, because then there is nothing true to say
try:
    DN.fmt({'source_coverage': {'himalayas': {'records_read': None}}}, 'himalayas_depth', DN.TEXT)
except SystemExit as exc:
    assert 'records_read' in str(exc), exc
else:
    raise AssertionError('a record with no depth must stop the documents rather than print an empty one')


def section(rows):
    root = Path(tempfile.mkdtemp())
    (root / 'data' / 'history').mkdir(parents=True)
    (root / 'data' / 'history' / 'source_coverage.csv').write_text(
        'run_date,source,reported_total,records_read,coverage,share,note\n' + rows, encoding='utf-8')
    return B.coverage_section(root)


captured = section('2026-12-13,himalayas,122682,7800,sampled,0.0636,\n2026-12-13,arbeitnow,,4525,full,,\n')
assert '7,800 of the 122,682 postings it reported when we read it (6.4%)' in captured, captured
missing = section('2026-12-13,himalayas,,7800,unknown,,\n2026-12-13,arbeitnow,,4525,full,,\n')
assert 'recorded neither the total the board reports nor an end to the pull' in missing, missing
assert '0 postings' not in missing and '0 records' not in missing, missing
full = section('2026-12-13,himalayas,,7800,full,,\n')
assert 'Every source was read to its end this run.' in full, full

# and the site's sentence, which is built by the same rule, says the same three things. It reads the record as the CSV
# holds it, so these rows are strings, the way source_coverage.rows() returns them.
def site_row(read, total, coverage, share):
    return [{'source': 'himalayas', 'records_read': str(read), 'reported_total': str(total or ''),
             'coverage': coverage, 'share': str(share or '')}]


assert '7,800 of the 122,682 postings it reported when we read it (6.4%)' in S.sentence(site_row(7800, 122682, 'sampled', 0.0636))
assert 'recorded neither the total the board reports nor an end to the pull' in S.sentence(
    site_row(7800, None, 'unknown', None))
assert '0 postings' not in S.sentence(site_row(7800, None, 'unknown', None))
assert 'Every source was read to its end this run.' in S.sentence(site_row(7800, None, 'full', None))

print('ok coverage sentence: a captured total, a missing total and a completed pull each read truthfully in the '
      'documents and on the site, and a record with no depth at all stops the documents instead of printing nothing')
