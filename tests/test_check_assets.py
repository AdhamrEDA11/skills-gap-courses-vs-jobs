"""check_assets.py must catch a committed picture that its builder no longer produces.

# every picture the check judges must be drawn by the run, or it can drift unnoticed: on 11 December 2026 nine committed
# files were not what their builders write now (model-full, model-page1, model-mock, pipeline-canvas, 06-use-case) because
# no workflow called those builders. The documents step calls them; this pins that it keeps doing so.
WF = Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'daily.yml'
wf = WF.read_text()
# The folder each builder lives in. 'docs' is gone with build_page1_numbers.py, retired on 24 December 2026: an entry
# here for a builder that no longer exists reads like a picture the run still draws.
GROUP = {b: g for g, bs in {'model': ('render_model_full.py','build_pipeline_canvas.py','build_drawio.py'), 'site': ()}.items() for b in bs}
for builder in ('render_model_full.py', 'build_pipeline_canvas.py',
                'build_drawio.py'):
    assert f'python pipeline/{GROUP.get(builder, "")}/{builder}' in wf, f'nothing in the workflow draws {builder}, so the picture it makes can drift'
Run: python tests/test_check_assets.py
No Chrome and no real picture: a stand-in builder writes an HTML file and a stamped PNG, so every failure mode can be
produced on purpose and the test stays fast."""
import base64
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
import check_assets as CA

PNG_1X1 = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=')

BUILDER = '''import base64, os, sys
from pathlib import Path
PIPE = r"{pipe}"
out = Path(os.environ['ASSET_OUT']); out.mkdir(parents=True, exist_ok=True)
html = "<html><body>one picture</body></html>"
(out / 'thing.html').write_text(html)
(out / 'thing.png').write_bytes(base64.b64decode("{png}"))
sys.path.insert(0, PIPE)
import check_diagram as C
C.stamp(out / 'thing.png', html.encode(), key=b'html-sha256')
'''


def root_with_builder():
    d = Path(tempfile.mkdtemp())
    (d / 'fake_builder.py').write_text(
        BUILDER.format(pipe=str(ROOT / 'pipeline' / 'docs'), png=base64.b64encode(PNG_1X1).decode()), encoding='utf-8')
    return d


def registry():
    return [('fake', 'fake_builder.py', 'out', ['thing.html', 'thing.png'])]


def committed():
    """A root whose committed copy is exactly what the builder writes today."""
    d = root_with_builder()
    (d / 'out').mkdir()
    r = subprocess.run([sys.executable, str(d / 'fake_builder.py')], cwd=str(d),
                       env=dict(os.environ, ASSET_OUT=str(d / 'out')), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return d


def test_a_current_picture_passes():
    assert CA.check(registry(), committed()) == []


def test_an_edited_text_file_fails():
    d = committed()
    p = d / 'out' / 'thing.html'
    p.write_text(p.read_text() + '<!-- edited -->')
    bad = CA.check(registry(), d)
    assert any('thing.html is not what the builder writes now' in b for b in bad), bad


def test_a_png_stamped_from_another_html_fails():
    d = committed()
    import check_diagram as C
    C.stamp(d / 'out' / 'thing.png', b'<html><body>an older picture</body></html>', key=b'html-sha256')
    bad = CA.check(registry(), d)
    assert any('rendered from a different html' in b for b in bad), bad


def test_a_png_without_a_stamp_fails():
    d = committed()
    (d / 'out' / 'thing.png').write_bytes(PNG_1X1)
    bad = CA.check(registry(), d)
    assert any('carries no html-sha256 stamp' in b for b in bad), bad


def test_a_missing_file_fails():
    d = committed()
    (d / 'out' / 'thing.png').unlink()
    bad = CA.check(registry(), d)
    assert any('thing.png is missing' in b for b in bad), bad


def test_a_builder_that_fails_is_reported_not_ignored():
    d = committed()
    (d / 'fake_builder.py').write_text('raise SystemExit("no chrome here")\n')
    bad = CA.check(registry(), d)
    assert any('fake_builder.py failed' in b and 'no chrome here' in b for b in bad), bad


def test_every_registered_builder_is_one_of_the_committed_pictures():
    """The registry names real files: a renamed builder would otherwise drop out of the check silently."""
    for name, script, out_dir, must in CA.ASSETS:
        assert (ROOT / script).exists(), script
        assert (ROOT / out_dir).is_dir(), out_dir
        for f in must:
            if name == 'page1-numbers' and not (ROOT / 'data/exports/stg_course.csv').exists():
                # This table is generated from the private exports only in a release build.
                # On a bare checkout, verify that both builders still generate it.
                assert (script, out_dir, f) == ('pipeline/docs/build_page1_numbers.py', 'docs', 'Page1-Numbers.md')
                assert '/docs/Page1-Numbers.md' in (ROOT / '.gitignore').read_text().splitlines()
                for workflow in ('daily.yml', 'docs.yml'):
                    assert 'python ' + script in (ROOT / '.github/workflows' / workflow).read_text()
                continue
            assert (ROOT / out_dir / f).exists(), f'{out_dir}/{f}'


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
