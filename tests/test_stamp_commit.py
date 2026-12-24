"""The stamp and the released documents must name one commit per run, and it must be the data commit.

Run 49483648208's documents job wrote docs/run_stamp.json naming aefcef5, the head it was dispatched from, while every
released PDF named b5fa189, the commit its data landed as. This proves the check catches that, and stays quiet on the
cases where it cannot know: no run record, a stamp for another run, or a missing stamp.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_stamp_commit as C

stamp = {'run_id': '49483648208', 'run_date': '2026-12-15', 'commit': 'aefcef5' + '0' * 33}
record = {'run_id': '49483648208', 'run_date': '2026-12-15', 'sha': 'b5fa189' + '1' * 33}

# the fault: the run was dispatched from one head and its data landed as another
found = C.problems(stamp, record)
assert len(found) == 1, found
assert 'aefcef5' in found[0] and 'b5fa189' in found[0], 'the message must name both commits'
assert 'data commit is the one that identifies the data' in found[0], found[0]

# the good case: both name the data commit
assert C.problems(dict(stamp, commit=record['sha']), record) == [], 'a stamp naming the data commit is the good case'

# nothing to compare: quiet, never a guess
assert C.problems(stamp, None) == [], 'no run record means no claim'
assert C.problems(None, record) == [], 'no stamp means no claim'
assert C.problems(stamp, {}) == [], 'a record with no sha means no claim'
assert C.problems(stamp, {'run_id': '1', 'sha': record['sha']}) == [], 'another run is the stale-stamp fault, not this one'
assert C.problems(dict(stamp, commit=''), record) == [], 'a stamp with no commit has nothing to disagree with'


# the command line, over real files
def tree(stamp_obj, record_obj):
    import tempfile
    root = Path(tempfile.mkdtemp())
    (root / 'docs').mkdir()
    (root / 'data' / 'exports').mkdir(parents=True)
    if stamp_obj is not None:
        (root / 'docs' / 'run_stamp.json').write_text(json.dumps(stamp_obj), encoding='utf-8')
    if record_obj is not None:
        (root / 'data' / 'exports' / 'published_run.json').write_text(json.dumps(record_obj), encoding='utf-8')
    return root


def run(root):
    return C.main(root=root)


assert run(tree(stamp, record)) == 1, 'the fault must fail the step'
assert run(tree(dict(stamp, commit=record['sha']), record)) == 0, 'agreement must pass'
assert run(tree(stamp, None)) == 0, 'no record must pass quietly'
assert run(tree(None, record)) == 0, 'no stamp must pass quietly'

print('the commit check catches a stamp naming the dispatch head while the data landed as another commit, '
      'and stays quiet where there is nothing to compare')
