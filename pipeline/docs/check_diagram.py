"""Every committed copy of the model diagram must be what pipeline/model/build_model_diagram.py draws today.

The SVG is text, so this regenerates it and compares it byte for byte. The PNG cannot be compared that way: cairosvg's
bytes depend on the rasteriser's version, so the same SVG can give a different file on another machine and a byte check
would fail for a reason that is not drift. Instead the builder stamps the PNG with the sha256 of the SVG it rendered from
(a tEXt chunk, `svg-sha256`), and this check compares that stamp with the hash of the SVG drawn now. A PNG rendered from
an older diagram therefore fails, and a PNG re-rendered from the current SVG passes on any machine.

  python pipeline/docs/check_diagram.py     exit 0 when both files are current, 1 with what is not

A failure means the diagram on disk was drawn from a model that has since changed (a table, a column, a relationship, a
count). Rebuild it: python pipeline/model/build_model_diagram.py
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import hashlib
import struct
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
OUT = ROOT / 'docs' / 'assets' / 'powerbi'
STAMP_KEY = b'svg-sha256'


def stamp(png_path, svg_bytes, key=STAMP_KEY):
    """Insert a tEXt chunk naming the source the PNG was rendered from. Readers ignore it; the checks read it."""
    data = Path(png_path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'{png_path} is not a PNG')
    length = struct.unpack('>I', data[8:12])[0]
    ihdr_end = 8 + 4 + 4 + length + 4                      # signature, then the IHDR chunk, which is always first
    text = key + b'\x00' + hashlib.sha256(svg_bytes).hexdigest().encode()
    chunk = struct.pack('>I', len(text)) + b'tEXt' + text
    chunk += struct.pack('>I', zlib.crc32(b'tEXt' + text) & 0xffffffff)
    Path(png_path).write_bytes(data[:ihdr_end] + chunk + data[ihdr_end:])


def read_stamp(png_path, key=STAMP_KEY):
    """The sha256 recorded in a PNG under `key`, or None when it carries none (rendered before the stamp existed)."""
    data = Path(png_path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    i = 8
    while i + 8 <= len(data):
        length = struct.unpack('>I', data[i:i + 4])[0]
        kind = data[i + 4:i + 8]
        body = data[i + 8:i + 8 + length]
        if kind == b'tEXt' and body.startswith(key + b'\x00'):
            return body[len(key) + 1:].decode('ascii', 'replace')
        i += 12 + length
    return None


def png_size(png_path):
    data = Path(png_path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
        return None
    return struct.unpack('>II', data[16:24])


def check(out_dir=None, render=None):
    """[] when the SVG and the PNG in out_dir are what the builder draws today, else one line per problem."""
    import build_model_diagram as D
    out = Path(out_dir or OUT)
    svg_path, png_path = out / 'model-diagram.svg', out / 'model-diagram.png'
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        fresh_svg, fresh_png = (render or D.render)(tmp)
        want = Path(fresh_svg).read_bytes()
        want_hash = hashlib.sha256(want).hexdigest()
        fresh_size = png_size(fresh_png)
    if not svg_path.exists():
        bad.append(f'{svg_path.name} is missing')
    elif svg_path.read_bytes() != want:
        bad.append(f'{svg_path.name} is not the diagram the model draws now (run python pipeline/model/build_model_diagram.py)')
    if not png_path.exists():
        bad.append(f'{png_path.name} is missing')
    else:
        got = read_stamp(png_path)
        if got is None:
            bad.append(f'{png_path.name} carries no svg-sha256 stamp, so it cannot be shown to match the diagram '
                       '(re-render it: python pipeline/model/build_model_diagram.py)')
        elif got != want_hash:
            bad.append(f'{png_path.name} was rendered from a different diagram than the one drawn now '
                       '(re-render it: python pipeline/model/build_model_diagram.py)')
        size = png_size(png_path)
        if size and fresh_size and size != fresh_size:
            bad.append(f'{png_path.name} is {size[0]}x{size[1]} but the current diagram renders at '
                       f'{fresh_size[0]}x{fresh_size[1]}')
    return bad


def main(argv=None):
    bad = check()
    if bad:
        print('the committed model diagram is not current:')
        for b in bad:
            print('  ' + b)
        return 1
    print('model-diagram.svg and .png match the diagram the model draws now')
    return 0


if __name__ == '__main__':
    sys.exit(main())
