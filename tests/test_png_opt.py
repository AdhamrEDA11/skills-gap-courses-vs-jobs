"""png_opt writes a diagram in fewer bytes without changing what it shows (pipeline/docs/png_opt.py).

The three model PNGs are 1.9 MB of every daily commit and docs/assets is the second heaviest folder the run rewrites. The
shrink must keep the pixel size (check_assets compares dimensions) and must happen before the stamp (Pillow drops the tEXt
chunk), so both are asserted here. Pillow is optional on the runner, so a run without it is a skip, not a failure.
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import png_opt

try:
    from PIL import Image
except ImportError:                     # the runner may not have Pillow: the diagrams are then left as drawn
    print('ok: Pillow is not installed, so png_opt leaves the PNG alone (this is the runner fallback)')
    raise SystemExit(0)

d = Path(tempfile.mkdtemp())
png = d / 'diagram.png'
# a real diagram, not a synthetic one: the palette only pays on a drawing Chrome wrote in 24 bits
shutil.copy(ROOT / 'docs' / 'assets' / 'powerbi' / 'new' / 'model-page1.png', png)
# The committed copy is the renderer's output, which shrinks it before committing: it is already a palette PNG, so
# shrinking it again saves nothing and the assertion below would fail on a correct file. Put it back in the shape
# headless Chrome writes it (24-bit) first, which is the input this test is about.
with Image.open(png) as im:
    size = im.size
    im.convert('RGB').save(png, format='PNG')
with Image.open(png) as im:
    mode = im.mode
before = png.stat().st_size
saved = png_opt.shrink(png)
assert saved > 0 and png.stat().st_size < before, (saved, before, png.stat().st_size)
with Image.open(png) as out:
    assert out.size == size, (out.size, size)
    assert out.mode == 'P', out.mode
assert mode == 'RGB', mode

# an image that is already small keeps its own bytes: the shrink must never make a file bigger
tiny = d / 'tiny.png'
Image.new('RGB', (8, 8), 'white').save(tiny, format='PNG')
was = tiny.stat().st_size
assert png_opt.shrink(tiny) == 0 and tiny.stat().st_size == was, 'a flat 8x8 PNG must be left alone'

import check_diagram as CD                        # the stamp is written after the shrink and must survive it
CD.stamp(png, b'<html>a drawing</html>', key=b'html-sha256')
assert CD.read_stamp(png, key=b'html-sha256') is not None, 'the stamp did not survive the shrink'

print(f'ok: {before / 1024:.0f} KB -> {png.stat().st_size / 1024:.0f} KB at the same pixel size, and the stamp survives')
