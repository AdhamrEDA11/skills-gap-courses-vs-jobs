"""Where the document PDFs live, now that they are not committed.

Every document PDF used to be committed in docs/pdf: 32 files, 11 MB, rebuilt in full on each documents build, which put
a fresh copy of all 11 MB into the repository's history every day. The repository reached 183 MB that way, up 104 MB in
six days, and no gate measured it.

The PDFs are published instead, as assets on one permanent release. The tag is fixed (`docs-pdf`) and the asset name is
the file name, so the download URL for a document is the same string today and a year from now: a link printed in a
document keeps working. Re-uploading replaces the asset in place (`gh release upload --clobber`); it does not create a new
URL, and it does not create a new tag. A rolling "latest release" would not do: that URL moves with every release.

  https://github.com/<owner>/<repo>/releases/download/docs-pdf/<file>.pdf
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import os

TAG = 'docs-pdf'
REPO = os.environ.get('GITHUB_REPOSITORY', 'AdhamrEDA11/skills-gap-courses-vs-jobs')


def base(repo=None):
    return f'https://github.com/{repo or REPO}/releases/download/{TAG}/'


def url(name, repo=None):
    """The permanent address of one published PDF, by file name."""
    return base(repo) + name


def built(folder='docs/pdf'):
    """{file name: bytes} for the PDFs this run built, which is what the release is supposed to carry."""
    import pathlib
    return {p.name: p.stat().st_size for p in pathlib.Path(folder).glob('*.pdf')}


def verify(folder='docs/pdf', opener=None, prefer='Skills-Gap-Project-Docs.pdf'):
    """Fetch one published asset and require it to answer 200 with the size of the file just built.

    A link that is well formed is not a link that resolves: after this change every document link is a network
    dependency, so the run has to fetch one and compare. Returns (name, url, status, size) on success and raises
    SystemExit with an ::error:: line naming the asset on any failure, which fails the job before the pages deploy."""
    import sys
    import urllib.request
    opener = opener or urllib.request.urlopen
    files = built(folder)
    if not files:
        sys.exit(f'::error::no PDF was built in {folder}, so there is nothing to publish and every document link would '
                 'point at nothing')
    name = prefer if prefer in files else sorted(files)[0]
    url_for = url(name)
    try:
        with opener(urllib.request.Request(url_for, method='GET'), timeout=60) as r:
            status = getattr(r, 'status', 200)
            size = int(r.headers.get('Content-Length') or -1)
    except Exception as e:
        sys.exit(f'::error::the published asset {name} could not be fetched from {url_for}: {type(e).__name__}: {e}. '
                 'The pages link this URL, so the run stops here rather than deploy a link that does not resolve')
    if status != 200 or size != files[name]:
        sys.exit(f'::error::the published asset {name} answers {status} with {size} bytes, the built file is '
                 f'{files[name]}. The pages link this URL, so the run stops here rather than deploy a dead link')
    return name, url_for, status, size


if __name__ == '__main__':
    import sys
    if '--verify' in sys.argv:
        folder = sys.argv[sys.argv.index('--verify') + 1] if sys.argv.index('--verify') + 1 < len(sys.argv) else 'docs/pdf'
        name, url_, status, size = verify(folder)
        print(f'verified {url_}: {status}, {size} bytes, matching the built file')
    else:
        print(TAG, base())
