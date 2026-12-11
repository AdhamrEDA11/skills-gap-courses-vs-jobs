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
# a partial write is the step that died partway: it names the run and says so, and the check fails on it
root = tree()
assert DS.main(['--write', '--partial'], root=root) == 0
have = json.loads((root / 'docs' / 'run_stamp.json').read_text())
assert have['complete'] is False and have['run_ts'] == '2026-12-10T16:12:00Z', have
assert DS.main(['--check'], root=root) == 1

# and the finished write clears it
assert DS.main(['--write'], root=root) == 0
assert DS.main(['--check'], root=root) == 0

# the page says which of the two it is
root = tree()
(root / 'site').mkdir()
(root / 'site' / 'p1.html').write_text('<span id="docstamp">documents were not rebuilt in this run</span>')
assert DS.main(['--write', '--partial'], root=root) == 0
assert 'step did not complete' in (root / 'site' / 'p1.html').read_text()
assert DS.main(['--write'], root=root) == 0
assert 'step did not complete' not in (root / 'site' / 'p1.html').read_text()

# the stamp names the run, but the documents beside it are what it must vouch for: on 11 December 2026 the stamp was
# committed while docs/ was left out (the tests gate the docs/ add), so the job went green on a set two runs old
root = tree()
(root / 'docs' / 'Page1-Numbers.md').write_text('276/333\n', encoding='utf-8')
assert DS.main(['--write'], root=root) == 0
assert DS.main(['--check'], root=root) == 0
(root / 'docs' / 'Page1-Numbers.md').write_text('148/157\n', encoding='utf-8')
assert DS.main(['--check'], root=root) == 1, 'a document changed after the stamp must fail the check'
# a document that arrives after the stamp is the same fault as one that changed
root = tree()
assert DS.main(['--write'], root=root) == 0
(root / 'docs' / 'late.md').write_text('a document this run did not build\n', encoding='utf-8')
assert DS.main(['--check'], root=root) == 1
# the site commit restamps from the committed stamp when the documents are not committed: run 119 shipped a page naming
# its own 18:22 rebuild beside a committed stamp of 17:02, and a reader comparing them gets two different runs
root = tree(('2026-12-10', '2026-12-10T16:12:00Z')[1])
(root / 'site').mkdir()
(root / 'site' / 'p1.html').write_text("<div class='src'>Data collected 2026-12-10. <span id='docstamp'>Documents "
                                        "rebuilt from run 2026-12-10 2026-12-10T18:22:00Z.</span> Every row.</div>",
                                        encoding='utf-8')
assert DS.stamp_site_from_committed(root) == 0
page = (root / 'site' / 'p1.html').read_text(encoding='utf-8')
assert '2026-12-10T16:12:00Z' in page, page
assert '18:22:00Z' not in page, 'the page still names the rebuild this commit did not carry'
assert 'did not commit them' in page, page
assert 'dashboard snapshot in dashboard/ is this run' in page, page

print('ok doc stamp: this run passes, an earlier or later one fails, no stamp fails, a partial rebuild is named '
      'as one, and a document set that did not land beside the stamp fails by name')
