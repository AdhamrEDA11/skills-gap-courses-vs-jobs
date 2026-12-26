"""Render the very same Model view as Pages, using the physical import schema."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json, subprocess
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent)); import headline
import os
OUT = Path(os.environ.get('ASSET_OUT') or (Path(__file__).resolve().parents[2] / 'docs' / 'assets' / 'powerbi' / 'new'))
OUT.mkdir(parents=True, exist_ok=True)
import interactive_model
manifest = json.loads((Path(__file__).resolve().parents[2] / 'data/published/manifest.json').read_text())
# Prefer the signed-off manifest for the projection. Older runs can fall back
# to the export label, which omits the count if the file is absent.
def row_label(name):
    entry = manifest.get('powerbi', {}).get(name)
    return f"{entry['rows']:,} rows" if entry else headline.row_label(name, 'N rows')

H = 3500
html = '<!doctype html><meta charset="utf-8"><style>body{margin:0}</style>'
svg = interactive_model.render(manifest['run_date'])
for table in interactive_model.T:
    name = table['name']
    svg = svg.replace('<title>' + name + ' · ', '<title>' + name + ' · ' + row_label(name) + ' · ')
html += svg
(OUT / 'model-full.html').write_text(html)
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', f'--window-size=4080,{H}',
                f'--screenshot={OUT / "model-full.png"}', f'file://{OUT / "model-full.html"}'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import png_opt                                   # a 256-colour palette holds a flat diagram: 60-68% fewer
png_opt.shrink(OUT / 'model-full.png')                 # bytes. Before the stamp: Pillow would drop the tEXt chunk
import check_diagram as _C                      # the stamp lives with the checks, so writer and reader cannot drift
_C.stamp(OUT / 'model-full.png', html.encode(), key=b'html-sha256')
print('ok', H)
