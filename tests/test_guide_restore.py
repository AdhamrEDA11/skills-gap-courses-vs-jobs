"""A restore that only works on tracked paths is not a restore.

check_guide_rebuild rebuilds the guide to compare it with the committed copy, then puts the tree back. It used to put it
back with `git checkout -- <paths>`, which fails as a whole the moment one path is untracked - and docs/pdf is not
committed. So on every run the rebuilt guide stayed in the tree and the check left a different tree than it found.
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_guide_rebuild as C

root = Path(tempfile.mkdtemp())
(root / 'docs' / 'pdf').mkdir(parents=True)
(root / 'docs' / 'a.md').write_text('the committed copy', encoding='utf-8')

saved = C.snapshot(['docs/a.md', 'docs/pdf/b.pdf'], root)
assert saved['docs/a.md'] == b'the committed copy' and saved['docs/pdf/b.pdf'] is None, saved

# the rebuild rewrites the tracked file and creates the untracked one
(root / 'docs' / 'a.md').write_text('the rebuilt copy', encoding='utf-8')
(root / 'docs' / 'pdf' / 'b.pdf').write_bytes(b'%PDF rebuilt')
C.restore(saved, root)
assert (root / 'docs' / 'a.md').read_text(encoding='utf-8') == 'the committed copy', 'the tracked file was not restored'
assert not (root / 'docs' / 'pdf' / 'b.pdf').exists(), 'a file the rebuild created was left in the tree'

# a path that was there before is written back, not deleted: the PDFs exist before the guide rebuild in the workflow
(root / 'docs' / 'pdf' / 'b.pdf').write_bytes(b'%PDF built by the earlier step')
saved = C.snapshot(['docs/pdf/b.pdf'], root)
(root / 'docs' / 'pdf' / 'b.pdf').write_bytes(b'%PDF rebuilt by the guide check')
C.restore(saved, root)
assert (root / 'docs' / 'pdf' / 'b.pdf').read_bytes() == b'%PDF built by the earlier step', 'an existing file was lost'

print('ok guide restore: a tracked file and an untracked one both go back, and a file the rebuild created is removed')
