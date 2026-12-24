"""The guide must describe the day this tree's data is at, not only agree with its own PDFs.

On 22 December 2026 the documents job went red because run 50967067612 built its documents and could not commit them:
tests/test_site_footer.py execs a slice of notebook 06 and the stale-copy guard had been added inside that slice. The
repository then held a guide built for 2026-12-21 beside data through 2026-12-22 - and the stale-guide check passed,
because it only asked whether the committed markdown and PDFs were the pair the builders write from this tree, and they
were. A guide a day behind the data it sits beside is exactly the fault that check could not see.

This drives the check's day logic with the shapes the repository has actually held, so the 22nd's state fails here
rather than on a green check.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_guide_rebuild as C

GUIDE = 'Power-BI-Dashboard.pdf'

# docs/run_stamp.json as committed at babb4d8, the commit the 22nd's data landed under, and the guide PDFs built for
# the 21st. Both said 2026-12-21; the repository's data said 2026-12-22.
BEFORE = {'run_id': '50746942704', 'commit': '0a87d6abb7f7bc1231e5853828874e2db59425a1', 'data_cutoff': '2026-12-21'}
AFTER = {'run_id': '50967067612', 'commit': '95d10521cc58134f4b4abf61d3ea380538b7d49a', 'data_cutoff': '2026-12-22'}

problems = C.day_problems(BEFORE, '2026-12-22', [(GUIDE, '2026-12-21', '50746942704', '0a87d6a')])
assert problems, 'the 22 December state passed: a guide for the 21st beside data through the 22nd must fail'
assert any('2026-12-21' in p and '2026-12-22' in p for p in problems), problems
assert any('behind the data' in p for p in problems), problems

# The same guide beside the data it was built for is not a fault: the check must not fire on a day that agrees.
assert C.day_problems(BEFORE, '2026-12-21', [(GUIDE, '2026-12-21', '50746942704', '0a87d6a')]) == []
assert C.day_problems(AFTER, '2026-12-22', [(GUIDE, '2026-12-22', '50967067612', '95d1052')]) == []

# A stamp that names no day cannot speak for the guide at all.
assert C.day_problems({'run_id': '1', 'commit': 'a' * 40}, '2026-12-22', [])
assert C.day_problems(None, '2026-12-22', []), 'a missing stamp passed'

# A PDF that prints no provenance line is not a pass: the day it describes cannot be read.
problems = C.day_problems(AFTER, '2026-12-22', [(GUIDE, None, None, None)])
assert problems and 'does not print the line' in problems[0], problems

# The run and the commit the PDFs print are part of the same claim, so each disagreement is named.
problems = C.day_problems(AFTER, '2026-12-22', [(GUIDE, '2026-12-22', '50746942704', '0a87d6a')])
assert any('names run 50746942704' in p for p in problems), problems
assert any('names commit 0a87d6a' in p for p in problems), problems

# And the repository as it stands must pass, read the way the check reads it: a test that only proved the logic would
# pass on a tree whose own guide was behind its own data.
missing = [p for p in C.GUIDE_PDF if not (ROOT / p).exists()]
if missing:
    raise SystemExit(f'test_guide_names_the_data: {missing[0]} is missing, so the day this tree\'s guide prints cannot '
                     'be read here and this test cannot answer; the documents run is where it answers')
stamp = C.stamp_of()
assert stamp, 'docs/run_stamp.json is missing from this tree'
stored = C.stored_day()
assert stored, 'data/history/pipeline_run.csv has no day to compare against'
live = C.day_problems(stamp, stored, [C.printed_by(Path(p).name) for p in C.GUIDE_PDF])
assert not live, 'this tree\'s guide does not describe this tree\'s data:\n  ' + '\n  '.join(live)
assert stamp['data_cutoff'] == stored, (stamp['data_cutoff'], stored)

print(f'ok guide day: the 22 December state fails, the agreeing states pass, and this tree\'s guide, stamp and data '
      f'all name {stored}')
