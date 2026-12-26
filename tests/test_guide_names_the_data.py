"""Verify guide provenance independently of the daily data release.

A rebuilt guide must still match its own run. A static guide can predate the
live release, but its digest, data timestamp and printed provenance must agree.
"""
import csv
import os
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_guide_rebuild as C

GUIDE = 'DAX-Measures.pdf'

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

import doc_stamp
stamp = C.stamp_of()
assert stamp and stamp['complete'] and stamp['run_date'] == stamp['data_cutoff']
stored = C.stored_day()
assert stored and stamp['data_cutoff'] <= stored
manual = os.getenv('GITHUB_WORKFLOW') == 'docs-pdf'
rebuilding = manual or os.getenv('BUILD_DOCUMENTS') == 'true'
if not rebuilding:
    assert stamp['documents'] == doc_stamp.digest(), 'The static guide changed outside its stamped build'
    with (ROOT / 'data/history/pipeline_run.csv').open(newline='', encoding='utf-8') as f:
        times = {r['run_ts'] for r in csv.DictReader(f) if r['run_date'] == stamp['run_date']}
    assert stamp['run_ts'] in times, 'No historical run matches the guide timestamp'
expected = stored if rebuilding else stamp['run_date']
missing = [p for p in C.GUIDE_PDF if not (ROOT / p).exists()]
if missing:
    raise SystemExit(f'test_guide_names_the_data: {missing[0]} is missing. PDF provenance requires the release asset')
live = C.day_problems(stamp, expected, [C.printed_by(Path(p).name) for p in C.GUIDE_PDF])
assert not live, live
print(f'ok guide provenance for {expected}, latest stored data {stored}')
