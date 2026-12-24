"""The diagram freshness check must catch a committed diagram that no longer matches the model.
Run: python tests/test_check_diagram.py"""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_diagram as C


def fresh():
    """A directory holding the diagram as the builder draws it today."""
    import build_model_diagram as D
    d = Path(tempfile.mkdtemp())
    D.render(d)
    return d


def test_a_fresh_render_passes():
    assert C.check(fresh()) == []


def test_an_edited_svg_fails():
    d = fresh()
    p = d / 'model-diagram.svg'
    p.write_text(p.read_text() + ' ')
    bad = C.check(d)
    assert any('model-diagram.svg is not the diagram the model draws now' in b for b in bad), bad


def test_a_png_rendered_from_another_diagram_fails():
    """The stamp is what makes this checkable: the PNG is a raster file whose bytes differ by rasteriser version, so a
    byte comparison would fail for the wrong reason, and the recorded SVG hash names the diagram it came from."""
    d = fresh()
    C.stamp(d / 'model-diagram.png', b'<svg>an older diagram</svg>')
    bad = C.check(d)
    assert any('rendered from a different diagram' in b for b in bad), bad


def test_a_png_without_a_stamp_fails():
    d = fresh()
    import cairosvg
    svg = d / 'model-diagram.svg'
    cairosvg.svg2png(url=str(svg), write_to=str(d / 'model-diagram.png'), output_width=100)
    bad = C.check(d)
    assert any('carries no svg-sha256 stamp' in b for b in bad), bad


def test_a_missing_png_fails():
    d = fresh()
    (d / 'model-diagram.png').unlink()
    bad = C.check(d)
    assert any('model-diagram.png is missing' in b for b in bad), bad


def test_the_stamp_round_trips_and_leaves_the_png_readable():
    d = fresh()
    png = d / 'model-diagram.png'
    before = C.png_size(png)
    C.stamp(png, b'<svg/>')
    assert C.read_stamp(png) == __import__('hashlib').sha256(b'<svg/>').hexdigest()
    assert C.png_size(png) == before, 'the stamp changed the image header'
    assert png.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v(); print('ok', k)
