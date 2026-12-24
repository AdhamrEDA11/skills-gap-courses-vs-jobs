"""The documents must be the run's, and a documents step that failed must leave that visible.

On 10 December 2026 the documents step failed, continue-on-error swallowed it, the document checks were gated on that
same step so they were skipped, and docs/ stayed on the 08:25 run beside a 19:12 site while every surface said "10 Dec".
The run stamp is what makes that visible: the documents step writes it as its last act, this check compares it with the
run log at the end of the run, and the site prints it. A stamp the run did not write is a failure, in either direction.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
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

# A same-day republish. The run log's row for the day belongs to the morning's collect, because a run that republishes a
# day already collected does not rewrite it; this run rebuilt the documents itself, so its stamp carries its own run id
# and the check must pass. run_ts could never match here, and on 18 December 2026 run 50267604714 redded on exactly that
# after building its documents and passing their tests.
os.environ['GITHUB_RUN_ID'] = '9002'
root = tree()
assert DS.main(['--write'], root=root) == 0
assert json.loads((root / 'docs' / 'run_stamp.json').read_text())['run_id'] == '9002'
# the log then gains a later row from a collect this run did not make, which is the production shape: the stamp's
# timestamp is now behind the log's, and the documents are still this run's.
with open(root / 'data' / 'history' / 'pipeline_run.csv', 'a', encoding='utf-8') as fh:
    fh.write('2026-12-10,2026-12-10T19:40:00Z,greenhouse,1,1,1,ok\n')
assert DS.current(root)['run_ts'] == '2026-12-10T19:40:00Z'
assert DS.main(['--check'], root=root) == 0, 'a republish that rebuilt its own documents must pass'
# the same tree read by a run that did not build them is the failure the check exists for
os.environ['GITHUB_RUN_ID'] = '9003'
assert DS.main(['--check'], root=root) == 1, 'documents built by another run must fail'
del os.environ['GITHUB_RUN_ID']

# The cover line and the stamp must name the same commit: the one the data landed as, not the dispatch head. On 19
# December 2026 all 31 released PDFs said "commit 8b82d4a" - run 50475507195's dispatch head - while docs/run_stamp.json
# named a04952d, the commit that run's data landed as. provenance() read GITHUB_SHA; the stamp is written with HEAD.
root = tree()
for cmd in (['init', '-q'], ['config', 'user.email', 't@example.com'], ['config', 'user.name', 't']):
    subprocess.run(['git', *cmd], cwd=root, capture_output=True, check=True)
(root / 'data' / 'history' / 'pipeline_run.csv').write_text(
    (root / 'data' / 'history' / 'pipeline_run.csv').read_text() + '2026-12-10,2026-12-10T16:12:00Z,greenhouse,1,1,1,ok\n',
    encoding='utf-8')
subprocess.run(['git', 'add', '-A'], cwd=root, capture_output=True, check=True)
subprocess.run(['git', 'commit', '-qm', 'the day\'s data'], cwd=root, capture_output=True, check=True)
landed = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
os.environ['GITHUB_SHA'] = 'f' * 40           # the dispatch head, which is not where the data landed
os.environ['GITHUB_RUN_ID'] = '9004'
prov = DS.provenance(root)
assert prov['commit'] == landed, (f'the documents name {prov["commit"]!r}, but the data landed as {landed[:7]}: the '
                                  'cover line and the stamp must not describe one fact two ways')
assert DS.main(['--write'], root=root) == 0
stamped = json.loads((root / 'docs' / 'run_stamp.json').read_text())
assert stamped['commit'] == landed, (f'the stamp names {stamped["commit"]!r} and the documents {prov["commit"]!r}; '
                                     'the two must be the same commit')
del os.environ['GITHUB_SHA']
del os.environ['GITHUB_RUN_ID']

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
root = tree('2026-12-09T05:25:00Z')
(root / 'site').mkdir()
page = root / 'site' / 'p1.html'
page.write_text("<div class='src'>Data collected 2026-12-10. <span id='docstamp'>Documents rebuilt from run "
                "2026-12-10 2026-12-10T18:22:00Z.</span> Every row.</div>", encoding='utf-8')

# the documents step FAILED: nothing was rebuilt, and the page has to say that rather than claim a rebuild that never
# happened. Run 48960305171 died at "Are the documents this run's?" and the footer still said "this run rebuilt them".
os.environ['DOCS_OUTCOME'] = 'failure'
os.environ['DOCS_TESTS_OUTCOME'] = 'skipped'
assert DS.stamp_site_from_committed(root) == 0
text = page.read_text(encoding='utf-8')
assert 'are from run 2026-12-09, an earlier run' in text, text
assert "documents step failed" in text and 'rebuilt nothing' in text, text
assert 'this run rebuilt them' not in text, text
assert '18:22:00Z' not in text, 'the page still names the rebuild this commit did not carry'
assert '2026-12-09 2026-12-09T' not in text and '2026-12-10 2026-12-10T' not in text, \
    'the footer printed the day and the timestamp twice'
assert 'dashboard snapshot in dashboard/ is this run' in text, text

# the documents step succeeded and the commit still does not carry them: the page names the rebuild and the gap
os.environ['DOCS_OUTCOME'] = 'success'
os.environ['DOCS_TESTS_OUTCOME'] = 'failure'
assert DS.stamp_site_from_committed(root) == 0
text = page.read_text(encoding='utf-8')
assert 'this run rebuilt them' in text and 'were not committed' in text, text
assert 'rebuilt nothing' not in text, text
assert 'are from run 2026-12-09, an earlier run' in text, text

# and a run that did commit its documents says so
os.environ['DOCS_OUTCOME'] = 'success'
os.environ['DOCS_TESTS_OUTCOME'] = 'success'
assert DS.stamp_site_from_committed(root) == 0
text = page.read_text(encoding='utf-8')
assert 'were rebuilt and committed by run 2026-12-09' in text, text
assert 'earlier run' not in text, text
for key in ('DOCS_OUTCOME', 'DOCS_TESTS_OUTCOME'):
    os.environ.pop(key, None)

# A rebuild after the stamp changes a tracked file. On 16 December 2026 the site commit wrote the stamp, then rebuilt the
# documents so the PDFs printed the data commit, and that rebuild changed three dashboard SVGs, because the published set
# had been written between the two builds. The documents job failed the day by name for it. The digest is refreshed after
# the last build, and the run the stamp names must not move.
root = tree()
assert DS.main(['--write'], root=root) == 0
before = json.loads((root / 'docs' / 'run_stamp.json').read_text())
(root / 'docs' / 'p1.svg').write_text('<svg/>', encoding='utf-8')          # the rebuild, after the stamp
assert DS.main(['--check'], root=root) == 1, 'a document changed after the stamp passed the check'
assert DS.main(['--digest-only'], root=root) == 0
after = json.loads((root / 'docs' / 'run_stamp.json').read_text())
assert after['documents'] != before['documents'], 'the digest did not move, so it still describes the earlier set'
for key in ('run_id', 'commit', 'built_at', 'run_date', 'run_ts', 'complete'):
    assert after[key] == before[key], (key, before[key], after[key])
assert DS.main(['--check'], root=root) == 0, 'the refreshed stamp does not describe the bytes beside it'
print('ok a rebuild after the stamp is caught, and refreshing the digest makes the stamp describe the bytes beside it '
      'without renaming the run')

print('ok doc stamp: this run passes, an earlier or later one fails, no stamp fails, a partial rebuild is named '
      'as one, and a document set that did not land beside the stamp fails by name')
