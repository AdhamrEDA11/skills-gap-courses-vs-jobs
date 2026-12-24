"""Writes a model diagram PNG in fewer bytes without changing what it shows.

Headless Chrome writes a 24-bit PNG, and the three model diagrams are 1.9 MB of every daily commit: docs/assets is the
second heaviest folder the run rewrites. They are flat-colour diagrams with one gradient bar, so a 256-colour palette
holds them and the file comes out 60-68% smaller at the same pixel size (measured on the 9 Dec 2026 drawings: 1.07 MB
to 342 KB, 518 to 200, 316 to 109).

The stamp has to be written after this: `check_diagram.stamp` splices a tEXt chunk into the PNG bytes, and re-saving with
Pillow drops it. So the order in every renderer is screenshot, shrink, stamp.

Pillow is optional on purpose. The workflow installs it in a step that is allowed to fail, and this module then leaves the
PNG exactly as Chrome drew it rather than failing the run over bytes: the diagrams are the reason the documents read
well, so a run without Pillow still has to produce them.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from pathlib import Path


def shrink(path, colors=256):
    """Rewrite `path` as a 256-colour PNG of the same pixel size. Returns the bytes saved, or 0 when Pillow is absent."""
    try:
        from PIL import Image
    except ImportError:
        print(f'png_opt: Pillow is not installed, {Path(path).name} stays as drawn')
        return 0
    p = Path(path)
    original = p.read_bytes()
    before = len(original)
    with Image.open(p) as im:
        size, mode = im.size, im.mode
        im.convert('RGB').quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                                   dither=Image.Dither.FLOYDSTEINBERG).save(p, format='PNG', optimize=True)
    with Image.open(p) as out:
        if out.size != size:
            raise SystemExit(f'png_opt: {p.name} came out {out.size}, not {size}: the checks compare dimensions, so a '
                             'resized drawing would fail them instead of saving bytes')
    if p.stat().st_size >= before:        # a picture already small in 24 bits keeps its original bytes
        p.write_bytes(original)
        print(f'png_opt: {p.name} is already {before / 1024:.0f} KB in 24 bits, left as drawn')
        return 0
    saved = before - p.stat().st_size
    print(f'png_opt: {p.name} {before / 1024:.0f} KB -> {p.stat().st_size / 1024:.0f} KB '
          f'({mode} {size[0]}x{size[1]}, {100 * saved / before:.0f}% smaller)')
    return saved
