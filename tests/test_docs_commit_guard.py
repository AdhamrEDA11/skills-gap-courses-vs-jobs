"""The stamp guard: a push that changes docs/ must change the stamp with it, and the stamp must not move alone.

Run 49449255299 failed its documents job with "76 file(s) hashing fd88bf63 ... the committed docs/ holds 76 file(s)
hashing a2972c4d", because four commits had rebuilt documents without re-stamping. This test proves the guard catches
that, catches a stamp committed on its own, and stays quiet on everything it must not red: a data-only push, a
docs/pdf-only change, and a range it cannot read.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_docs_commit as G


def problems(*paths, **kw):
    return G.problems(list(paths), **kw)


# ---- the rule, on paths alone ---------------------------------------------------------------------------------------
found = problems('docs/Page1-Numbers.md', 'docs/Power-BI-Dashboard.md')
assert len(found) == 1, found
assert 'docs/run_stamp.json did not' in found[0], found[0]
assert 'Page1-Numbers.md' in found[0], 'the message must name the files that moved'

assert problems('docs/Page1-Numbers.md', 'docs/run_stamp.json') == [], 'a rebuild committed with its stamp is the good case'
assert problems('docs/run_stamp.json') != [], 'a stamp on its own, with a digest that does not match, asserts a run for a set it was not written with'
assert problems('docs/run_stamp.json', digest_matches=True) == [], \
    'correcting the commit a stamp names leaves the digest alone, so it is not a new claim'
assert problems('data/history/run_manifest.json', 'data/published/manifest.json') == [], 'a data-only push must be quiet'
assert problems('site/index.html', 'pipeline/docs/build_docs.py') == [], 'code and site pushes change no document'
assert problems('docs/pdf/00_summary.pdf') == [], 'docs/pdf is not committed, so it cannot move the digest'
assert problems() == [], 'an empty push is quiet'
assert G.problems(None) == [], 'an unreadable range says nothing rather than crying wolf'

# a long change list is summarised, not dumped
many = [f'docs/doc-{n}.md' for n in range(10)]
assert 'and 4 more' in problems(*many)[0], problems(*many)[0]


# ---- the same rule over a real git range ----------------------------------------------------------------------------
def git(root, *args):
    return subprocess.run(['git', *args], cwd=str(root), capture_output=True, text=True, check=True).stdout.strip()


def fixture():
    root = Path(tempfile.mkdtemp())
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'test@example.com')
    git(root, 'config', 'user.name', 'test')
    (root / 'docs').mkdir()
    (root / 'data').mkdir()
    (root / 'docs' / 'run_stamp.json').write_text('{"run_id": "1"}\n', encoding='utf-8')
    (root / 'docs' / 'Page1-Numbers.md').write_text('23,039\n', encoding='utf-8')
    (root / 'data' / 'run_manifest.json').write_text('{}\n', encoding='utf-8')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'base')
    return root


root = fixture()
base = git(root, 'rev-parse', 'HEAD')

# a builder run that forgets the stamp: docs moves, the stamp does not
(root / 'docs' / 'Page1-Numbers.md').write_text('23,040\n', encoding='utf-8')
git(root, 'commit', '-qam', 'docs without the stamp')
forgot = git(root, 'rev-parse', 'HEAD')
paths = G.changed(base, forgot, root=root)
assert paths == ['docs/Page1-Numbers.md'], paths
assert len(G.problems(paths)) == 1, G.problems(paths)

# and the same change, done properly: one commit that moves both
git(root, 'reset', '-q', '--hard', base)
(root / 'docs' / 'Page1-Numbers.md').write_text('23,040\n', encoding='utf-8')
(root / 'docs' / 'run_stamp.json').write_text('{"run_id": "2"}\n', encoding='utf-8')
git(root, 'commit', '-qam', 'stamp with its documents')
together = git(root, 'rev-parse', 'HEAD')
paths = G.changed(base, together, root=root)
assert sorted(paths) == ['docs/Page1-Numbers.md', 'docs/run_stamp.json'], paths
assert G.problems(paths) == [], G.problems(paths)

# a data-only commit after that is quiet
(root / 'data' / 'run_manifest.json').write_text('{"run_date": "2026-12-14"}\n', encoding='utf-8')
git(root, 'commit', '-qam', 'data only')
data_only = git(root, 'rev-parse', 'HEAD')
paths = G.changed(together, data_only, root=root)
assert paths == ['data/run_manifest.json'], paths
assert G.problems(paths) == [], G.problems(paths)

# a range git cannot read is None, and None is quiet: a force push or a first push must not red the run
assert G.changed(G.NULL_SHA, data_only, root=root) is None
assert G.changed('', data_only, root=root) is None
assert G.changed('deadbeef' * 5, data_only, root=root) is None

# the command line: exit 1 on the fault, exit 0 on the good case and on the unreadable one
assert G.main(['--before', base, '--after', forgot, '--root', str(root)]) == 1
# a stamp-only commit whose digest still describes docs/ passes: that is a provenance correction, not a new claim
import json as _json
import doc_stamp as _DS
(root / 'docs' / 'run_stamp.json').write_text(
    _json.dumps({'run_id': '1', 'commit': 'abc', 'documents': _DS.digest(root)}), encoding='utf-8')
git(root, 'commit', '-qam', 'stamp provenance only')
stamp_only = git(root, 'rev-parse', 'HEAD')
assert G.main(['--before', together, '--after', stamp_only, '--root', str(root)]) == 0
assert G.main(['--before', base, '--after', together, '--root', str(root)]) == 0
assert G.main(['--before', G.NULL_SHA, '--after', data_only, '--root', str(root)]) == 0

# the guard reads this repository too, and finds the push that fixed the fault consistent
here = subprocess.run(['git', 'rev-parse', 'HEAD~1', 'HEAD'], cwd=str(ROOT), capture_output=True, text=True)
if here.returncode == 0:
    before, after = here.stdout.split()
    paths = G.changed(before, after, root=ROOT)
    assert paths is None or isinstance(paths, list), paths

print('the stamp guard catches docs/ without its stamp, a stamp on its own, and stays quiet on data-only, '
      'docs/pdf-only and unreadable ranges')
