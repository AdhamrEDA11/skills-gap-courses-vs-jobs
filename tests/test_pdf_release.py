"""The document PDFs live on one permanent release, and nothing links a PDF that is no longer in the tree.

docs/pdf was 32 files and 11 MB, rebuilt on every documents build and committed in full, which put a fresh copy of all
11 MB into the repository's history every day until it reached 183 MB. The PDFs are now published as release assets on a
fixed tag, and this test holds the three things that make that safe:

  * every .pdf link in the markdown points at the release, so no reader is sent to a file that is gone;
  * no PDF is tracked in the tree, so the churn cannot come back by accident;
  * the URL scheme is the pinned tag, not a "latest" that moves, so a link printed today still resolves in a year.

Run: python tests/test_pdf_release.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import pdf_release


def markdown():
    return [p for p in ROOT.rglob('*.md') if '.git' not in p.parts and 'node_modules' not in p.parts]


def _fake(status=200, length=None, boom=None):
    class R:
        def __init__(self):
            self.status = status
            self.headers = {'Content-Length': str(length) if length is not None else ''}
        def __enter__(self): return self
        def __exit__(self, *a): return False
    def opener(req, timeout=None):
        if boom:
            raise boom
        return R()
    return opener


def _tree_with_pdf(size=1234):
    import tempfile
    d = Path(tempfile.mkdtemp())
    (d / 'Skills-Gap-Project-Docs.pdf').write_bytes(b'x' * size)
    return d


def test_verify_passes_when_the_asset_answers_with_the_built_size():
    d = _tree_with_pdf(1234)
    name, url_, status, size = pdf_release.verify(d, opener=_fake(200, 1234))
    assert name == 'Skills-Gap-Project-Docs.pdf' and status == 200 and size == 1234, (name, status, size)
    assert url_ == pdf_release.url('Skills-Gap-Project-Docs.pdf'), url_


def test_verify_fails_when_the_asset_answers_with_the_wrong_size():
    d = _tree_with_pdf(1234)
    try:
        pdf_release.verify(d, opener=_fake(200, 99))
    except SystemExit as e:
        msg = str(e)
        assert '1234' in msg and '99' in msg and 'Skills-Gap-Project-Docs.pdf' in msg, msg
    else:
        raise AssertionError('an asset of the wrong size passed verification')


def test_verify_fails_when_the_asset_cannot_be_fetched():
    import urllib.error
    d = _tree_with_pdf()
    try:
        pdf_release.verify(d, opener=_fake(boom=urllib.error.HTTPError('u', 404, 'Not Found', {}, None)))
    except SystemExit as e:
        msg = str(e)
        assert '404' in msg and 'could not be fetched' in msg and pdf_release.TAG in msg, msg
    else:
        raise AssertionError('an unreachable asset passed verification')


def test_verify_fails_when_nothing_was_built():
    import tempfile
    try:
        pdf_release.verify(Path(tempfile.mkdtemp()), opener=_fake(200, 1))
    except SystemExit as e:
        assert 'nothing to publish' in str(e), str(e)
    else:
        raise AssertionError('an empty build directory passed verification')


def links(root, base=None):
    """(linked, released, held, bad) for every .pdf link in the markdown of a tree.

    A link is good when it points at the release, or at a PDF the tree itself holds. The second case is real: docs/case-study.pdf
    is a hand-written 7-page edition, not a build output, so it is committed and the README cover points at it. A link that
    points at a PDF which is nowhere (a build output that is not committed, a release asset the release never carried) is
    bad, and that is the fault this test exists for."""
    root = Path(root)
    base = base or pdf_release.base()
    linked = released = 0
    held, bad = [], []
    for path in [p for p in root.rglob('*.md') if '.git' not in p.parts and 'node_modules' not in p.parts]:
        text = path.read_text(encoding='utf-8', errors='ignore')
        for target in re.findall(r'\]\(([^)\s]+\.pdf)\)', text):
            linked += 1
            if target.startswith(base):
                released += 1
                continue
            if not target.startswith(('http://', 'https://')) and (root / target).is_file():
                held.append(target)
                continue
            bad.append(f'{path.relative_to(root)}: {target}')
    return linked, released, held, bad


def test_a_link_to_a_pdf_the_tree_does_not_hold_is_caught():
    """The rule still has teeth: the held-file exemption must not excuse a link to a file that is not there."""
    import tempfile
    d = Path(tempfile.mkdtemp())
    (d / 'docs').mkdir()
    (d / 'docs' / 'held.pdf').write_bytes(b'x')
    (d / 'a.md').write_text(f'[held](docs/held.pdf) [release]({pdf_release.base()}00_summary.pdf) '
                            '[gone](docs/build-output.pdf)', encoding='utf-8')
    linked, released, held, bad = links(d)
    assert (linked, released, held) == (3, 1, ['docs/held.pdf']), (linked, released, held)
    assert bad == ['a.md: docs/build-output.pdf'], bad
    print('ok a link to a PDF the tree does not hold is still caught, and a held file is not')


def main():
    base = pdf_release.base()
    assert pdf_release.TAG and 'latest' not in pdf_release.TAG.lower(), (
        f'the release tag is {pdf_release.TAG!r}: a tag that moves with the newest release changes every download URL '
        'and breaks links printed in documents')
    assert pdf_release.url('00_summary.pdf') == base + '00_summary.pdf', pdf_release.url('00_summary.pdf')

    tracked = subprocess.run(['git', '-C', str(ROOT), 'ls-files', 'docs/pdf/*.pdf'], capture_output=True, text=True)
    assert not tracked.stdout.strip(), (
        'a PDF is tracked in the tree again, which is the churn this change removes:\n' + tracked.stdout)
    # aggregates.json stays tracked: it records what each PDF was built from, and check_pdfs reads it
    assert (ROOT / 'docs' / 'pdf' / 'aggregates.json').exists(), (
        'docs/pdf/aggregates.json is gone: it is the record of what each document was built from, and it is not a PDF')

    linked, released, held, bad = links(ROOT, base)
    assert linked, 'no PDF link was found at all, so this test proves nothing'
    assert released, 'no link points at the release, so the release half of this check proves nothing'
    assert not bad, 'a link points at a PDF the tree no longer holds:\n  ' + '\n  '.join(bad)

    test_a_link_to_a_pdf_the_tree_does_not_hold_is_caught()

    # the workflows publish the PDFs; neither of them commits them
    daily = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
    docs = (ROOT / '.github' / 'workflows' / 'docs.yml').read_text(encoding='utf-8')
    for name, text in (('daily.yml', daily), ('docs.yml', docs)):
        assert 'gh release upload' in text, f'{name} does not publish the PDFs anywhere'
        assert 'git add docs/pdf' not in text, f'{name} still commits the PDFs'
        assert 'pipeline/ops/pdf_release.py --verify' in text, (
            f'{name} publishes the PDFs and never fetches one back: a link that is well formed is not a link that '
            'resolves, and after this change every document link is a network dependency')
    assert "git add docs ':!docs/pdf'" in daily, (
        'the refresh stages docs/ without excluding docs/pdf, so the next run would commit the PDFs again')

    # Nothing reaches the public release until the day it describes is committed. Until 12 December 2026 the upload ran
    # before the commits, so run 48946881419 replaced the public assets with PDFs whose first page said "Data through
    # 2026-12-12" for a day the repository never received.
    order = [m.start() for m in re.finditer(r'      - name: ', daily)]
    names = re.findall(r'      - name: (.*)', daily)
    release = names.index('Publish the document PDFs as release assets')
    for earlier in ('Tests (the data)', 'Tests (the documents are what the builders draw now)',
                    'Commit the day\'s history first, with retries',
                    'Commit the site and notebooks every day, docs when they were rebuilt (after the data)'):
        assert names.index(earlier) < release, (
            f'the release step runs before "{earlier}", so a run that fails there has already replaced the public PDFs')
    step = daily[order[release]:order[release + 1] if release + 1 < len(order) else len(daily)]
    for need in ("steps.tests.outcome == 'success'", "steps.docs_tests.outcome == 'success'",
                 "git show HEAD:docs/run_stamp.json", 'if [ "$RUN_ID" != "$GITHUB_RUN_ID" ]'):
        assert need in step, f'the release step does not gate on {need!r}, so it can publish what the repository lacks'
    assert 'gh release edit' in step, 'the release body is not rewritten beside the assets, so the two drift'

    print(f'ok: {linked} PDF links point at the permanent {pdf_release.TAG} release, no PDF is tracked, both workflows '
          'publish rather than commit, and the release is written last, from the committed stamp')


def run_all():
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok', name)
    main()


if __name__ == '__main__':
    run_all()
