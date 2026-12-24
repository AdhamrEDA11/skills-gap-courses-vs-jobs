"""What each board says it has, and whether the run recorded how much of it we read (pipeline/collect/source_coverage.py).

On 12 December 2026 the headline fell 992 postings and the Muse desk put 728 of it on himalayas. That board is read at a
fixed depth: 390 requests and 7,800 records on 10, 11 and 12 December, the same two numbers three days running, while the
board's API reported totalCount 122,682 in the response the collector already parses. The run called the source ok and the
site counted 6.4% of a board into "postings the employer still lists".

Two properties, both held here rather than as fixed numbers:
  * every source in a run's run_daily.csv has a coverage row for that run;
  * a source that makes the same number of requests and reads the same number of records on two consecutive days is
    bounded by its own page limits, so it may not be recorded as 'full'.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import source_coverage as SC


def run_row(day, source, requests, raw, clean=0):
    return {'run_date': day, 'source': source, 'kind': 'job', 'status': 'ok', 'requests': str(requests),
            'records_raw': str(raw), 'records_clean': str(clean), 'below_floor': '0'}


def cov_row(day, source, reported, read, coverage, share=''):
    return {'run_date': day, 'source': source, 'reported_total': str(reported), 'records_read': str(read),
            'coverage': coverage, 'share': str(share), 'note': ''}


# the classifier: a completed pull is full whatever the board reports; a fixed depth of a bigger board is sampled
assert SC.classify(7800, 122682, False) == ('sampled', 0.0636), SC.classify(7800, 122682, False)
assert SC.classify(4525, 0, True) == ('full', ''), SC.classify(4525, 0, True)
assert SC.classify(1200, 0, False) == ('unknown', ''), SC.classify(1200, 0, False)
assert SC.classify(400, 400, False) == ('full', 1.0), SC.classify(400, 400, False)

# a run with no coverage row is a problem: nobody can say what share of that board we hold
p = SC.problems([run_row('2026-12-12', 'himalayas', 390, 7800)], [])
assert p and 'no coverage row' in p[0], p

# the invariant: identical requests and identical raw on two days is a page limit, and it may not be recorded as full
two = [run_row('2026-12-11', 'himalayas', 390, 7800), run_row('2026-12-12', 'himalayas', 390, 7800)]
p = SC.problems(two, [cov_row('2026-12-11', 'himalayas', 122682, 7800, 'full'),
                      cov_row('2026-12-12', 'himalayas', 122682, 7800, 'full')])
assert len(p) == 2 and all('page limit' in x for x in p), p

# recorded as sampled, the same two days pass: the record says what the pull is
p = SC.problems(two, [cov_row('2026-12-11', 'himalayas', 122682, 7800, 'sampled', 0.0636),
                      cov_row('2026-12-12', 'himalayas', 122682, 7800, 'sampled', 0.0636)])
assert p == [], p

# a board read to its end on both days may repeat a count without being a page limit: the pull ends where the board ends
ended = [run_row('2026-12-11', 'arbeitnow', 29, 4570), run_row('2026-12-12', 'arbeitnow', 27, 4525)]
p = SC.problems(ended, [cov_row('2026-12-11', 'arbeitnow', 0, 4570, 'full'),
                        cov_row('2026-12-12', 'arbeitnow', 0, 4525, 'full')])
assert p == [], p

# a coverage value outside the four is a problem, not a pass
p = SC.problems([run_row('2026-12-12', 'jobicy', 5, 500)], [cov_row('2026-12-12', 'jobicy', 0, 500, 'probably fine')])
assert p and 'not one of the four' in p[0], p

# runs before the record existed are not judged: this is not a backfill
p = SC.problems([run_row('2026-12-11', 'himalayas', 390, 7800), run_row('2026-12-10', 'himalayas', 390, 7800)], [])
assert p == [], p

# and the committed history: every source in the latest run must have its coverage row, written by the run itself.
# A row reconstructed after the run is visible to the documents, which label it, and invisible here: this check exists to
# catch a run that recorded no coverage, so a reconstruction must never turn it green.
runs = list(csv.DictReader(open(ROOT / 'data' / 'history' / 'run_daily.csv', encoding='utf-8')))
cov = SC.recorded()
assert len(cov) <= len(SC.rows()), 'recorded() must never return more rows than the file holds'
if SC.reconstructed():
    print(f'source coverage: {len(SC.reconstructed())} row(s) in the file were reconstructed after their run and are '
          'not counted here')
last = max(r['run_date'] for r in runs)
live = SC.problems([r for r in runs if r['run_date'] == last], cov, since=last)
assert not live, f'the {last} run does not record what its sources report: {live}'

print(f'ok source coverage: {len({r["source"] for r in runs if r["run_date"] == last})} sources in the {last} run each '
      'record what their board reports and what this run read, and a repeated request and record count is only allowed '
      'where the record says the pull was a sample')
