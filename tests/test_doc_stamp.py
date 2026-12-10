"""The documents must be the run's, and a documents step that failed must leave that visible.

On 10 December 2026 the documents step failed, continue-on-error swallowed it, the document checks were gated on that
same step so they were skipped, and docs/ stayed on the 08:25 run beside a 19:12 site while every surface said "10 Dec".
The run stamp is what makes that visible: the documents step writes it as its last act, this check compares it with the
run log at the end of the run, and the site prints it. A stamp the run did not write is a failure, in either direction.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import doc_stamp as DS

RUNS = [('2026-12-10', '2026-12-10T05:25:00Z'), ('2026-12-10', '2026-12-10T16:12:00Z')]


def tree(stamp_ts=None):
    root = Path(tempfile.mkdtemp())
    (root / 'data' / 'history').mkdir(parents=True)
    (root / 'docs').mkdir()
    (root / 'data' / 'history' / 'pipeline_run.csv').write_text(
        'run_date,run_ts,source,requests,records_raw,records_clean,status\n'
        + ''.join(f'{d},{t},greenhouse,1,1,1,ok\n' for d, t in RUNS), encoding='utf-8')
    if stamp_ts is not None:
        (root / 'docs' / 'run_stamp.json').write_text(
            json.dumps(dict(run_date=stamp_ts[:10], run_ts=stamp_ts)) + '\n', encoding='utf-8')
    return root


# the run log names the day's latest run, not the first one that day
assert DS.current(tree())['run_ts'] == '2026-12-10T16:12:00Z', DS.current(tree())

# a stamp the documents step wrote in this run passes, and --write produces it
root = tree()
assert DS.main(['--write'], root=root) == 0
assert json.loads((root / 'docs' / 'run_stamp.json').read_text())['run_ts'] == '2026-12-10T16:12:00Z'
assert DS.main(['--check'], root=root) == 0

# the morning's stamp beside the evening's run is the failure this exists for
assert DS.main(['--check'], root=tree('2026-12-10T05:25:00Z')) == 1

# no stamp at all is a failure, not a pass
assert DS.main(['--check'], root=tree()) == 1

# a stamp from a later run is not this run's either
assert DS.main(['--check'], root=tree('2026-12-11T05:25:00Z')) == 1
print('ok doc stamp: this run passes, an earlier or later one fails, and no stamp fails')
