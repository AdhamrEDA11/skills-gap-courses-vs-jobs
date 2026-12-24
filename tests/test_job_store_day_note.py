"""A re-run that leaves the store holding an earlier collection says so where a reader can see it.

The store keeps the first load of a day: a forced re-run pulls the day again, commits it, and the store does not move. On
17 December 2026 that left 25,399 postings in the store against 25,481 in the committed day, and the only place it was
said was the run log. pipeline/collect/job_store_load.py now writes both counts, and pipeline/warehouse/run_manifest.py carries them into
data/history/run_manifest.json for that run - and for no other run, so a normal day's record is unchanged.

Run: python tests/test_job_store_day_note.py
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import job_store_load as L  # noqa: E402
import run_manifest as RM  # noqa: E402

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    shown = str(detail)
    print(f'PASS | {name}' + (f' | {shown}' if shown.startswith('carried') else ''))


tmp = Path(tempfile.mkdtemp())
note_path = tmp / 'job_store_day.json'

note = L.note_store_and_pull('2026-12-17', 25399, 25481, path=note_path)
check('the loader writes both counts', note_path.exists(), 'no file')
written = json.loads(note_path.read_text(encoding='utf-8'))
check('the store count is the store\'s', written['store_rows'] == 25399, written)
check('the pulled count is this run\'s', written['pulled_rows'] == 25481, written)
check('the difference is pulled minus stored', written['difference'] == 82, written)

carried = RM.job_store_note(tmp, '2026-12-17', path=note_path)
check('the manifest carries the pair for that run',
      carried == {'store_rows': 25399, 'pulled_rows': 25481, 'difference': 82,
                  'note': 'the store keeps the first load of a day, so this run\'s pull of the same day was not loaded'},
      f'carried {carried}')

check('another run does not inherit it', RM.job_store_note(tmp, '2026-12-16', path=note_path) is None,
      'a different day read the note')

L.note_store_and_pull('2026-12-17', 25481, 25481, path=note_path)
check('two counts that agree are not carried', RM.job_store_note(tmp, '2026-12-17', path=note_path) is None,
      'an agreeing day was carried as a disagreement')

missing = RM.job_store_note(tmp, '2026-12-17', path=tmp / 'nope.json')
check('no note at all carries nothing', missing is None, f'carried {missing}')

# the manifest's own record, when a note is there: build() is too heavy to run here, so this pins the key it would add
src = (ROOT / 'pipeline' / 'warehouse/run_manifest.py').read_text(encoding='utf-8')
check('build() puts it under one key, only when there is one', "m['job_store'] = store_note" in src, 'the key is gone')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall job-store note checks passed')
