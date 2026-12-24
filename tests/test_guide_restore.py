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


# The check has to be runnable, not only importable. On 24 December 2026 the page-one numbers document and its builder
# were retired, and check_guide_rebuild kept calling pipeline/docs/build_page1_numbers.py and reading guide_sources.NUMBERS
# after that name went with it. Nothing ran the check - no workflow names it - so nothing noticed that running it by hand
# died on the first line of main() before it compared a single file.
import re

named = set(re.findall(r'pipeline/[a-z0-9_/]+\.py', (ROOT / 'pipeline' / 'docs' / 'check_guide_rebuild.py')
                       .read_text(encoding='utf-8')))
missing = sorted(p for p in named if not (ROOT / p).exists())
assert not missing, ('check_guide_rebuild names scripts that are not in the repository, so it cannot run: '
                     + ', '.join(missing))

import guide_sources as G

for name in re.findall(r'guides\.([A-Z_]+)', (ROOT / 'pipeline' / 'docs' / 'check_guide_rebuild.py')
                       .read_text(encoding='utf-8')):
    assert hasattr(G, name), (
        f'check_guide_rebuild reads guide_sources.{name}, which guide_sources does not define, so the check raises '
        'AttributeError before it compares anything')

print('ok guide check is runnable: every script it names is in the repository, and every guide_sources name it reads '
      'is defined')
