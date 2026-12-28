"""Every link in the two READMEs resolves, and the check catches the 404 that was on the cover.

README line 1 wrapped the cover image in a release asset, case-study.pdf, that the docs-pdf release never carried, while
line 51 of the same file listed case-study.pdf as a repo file. This proves the check sees both halves of that fault: a
relative path that is not in the checkout, and a release link whose asset the release does not carry.
"""
import io
import json
import sys
import urllib.error
from unittest.mock import patch
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_readme_links as C

RELEASE = 'https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/'
assets = {'docs-pdf': {'00_summary.pdf', 'Page1-Numbers.pdf'}}


def tree(readme, extra=()):
    root = Path(tempfile.mkdtemp())
    (root / 'docs').mkdir()
    (root / 'README.md').write_text(readme, encoding='utf-8')
    (root / 'images').mkdir()
    (root / 'images' / 'cover.png').write_bytes(b'\x89PNG')
    for name in extra:
        (root / name).write_text('x', encoding='utf-8')
    return root


# the good case: a cover linked at a repo file, a release link whose asset exists
root = tree('[![cover](images/cover.png)](docs/case-study.pdf)\n\n**[Read it](' + RELEASE + '00_summary.pdf)**\n',
            extra=('docs/case-study.pdf',))
found = C.links(root)
assert C.missing_files(found, root) == [], C.missing_files(found, root)
assert C.missing_assets(found, assets) == [], C.missing_assets(found, assets)

# the fault that was on the cover: a release asset the release does not carry
root = tree('[![cover](images/cover.png)](' + RELEASE + 'case-study.pdf)\n')
found = C.links(root)
bad = C.missing_assets(found, assets)
assert len(bad) == 1 and 'case-study.pdf' in bad[0] and 'does not carry it' in bad[0], bad

# and a relative link to a file that is not there
root = tree('[read](docs/missing.md)\n')
found = C.links(root)
bad = C.missing_files(found, root)
assert len(bad) == 1 and 'docs/missing.md' in bad[0], bad

# an anchor, a mailto and an external URL are not the repository's to check
root = tree('[a](#section) [b](mailto:x@example.com) [c](https://example.com/page)\n')
found = C.links(root)
assert C.missing_files(found, root) == [], 'an anchor, a mailto and an external URL are not file checks'

# no asset list means the release half is skipped, not failed: a network hiccup is not a broken link
assert C.missing_assets(found, None) == []

# A fixed tag can fall off the first releases page as raw snapshots accumulate.
# Resolve each referenced tag once, even if several links point at it.
def lookup(request, timeout):
    if request.full_url.endswith('/releases/tags/docs-pdf'):
        return io.BytesIO(json.dumps({'tag_name': 'docs-pdf', 'assets': [{'name': '00_summary.pdf'}]}).encode())
    if request.full_url.endswith('/releases/tags/missing'):
        raise urllib.error.HTTPError(request.full_url, 404, 'missing', None, None)
    return io.BytesIO(json.dumps([{'tag_name': 'raw-archive', 'assets': []}] * 50).encode())


targets = [('README.md', 1, RELEASE + '00_summary.pdf'), ('docs/README.md', 2, RELEASE + '00_summary.pdf'),
           ('docs/README.md', 3, RELEASE.replace('docs-pdf', 'missing') + 'guide.pdf')]
with patch.object(C.urllib.request, 'urlopen', side_effect=lookup) as get:
    resolved = C.release_assets('test', targets)
    assert resolved == {'docs-pdf': {'00_summary.pdf'}}, resolved
    assert get.call_count == 2
    problems = C.missing_assets(targets, resolved)
    assert len(problems) == 1 and 'release missing' in problems[0], problems
with patch.object(C.urllib.request, 'urlopen', side_effect=urllib.error.URLError('offline')):
    assert C.release_assets('test', targets) is None


# the real repository: every link resolves
found = C.links(ROOT)
assert C.missing_files(found, ROOT) == [], C.missing_files(found, ROOT)

print(f'the link check resolves {len(found)} link(s) in the two READMEs and catches both halves of the cover 404')
