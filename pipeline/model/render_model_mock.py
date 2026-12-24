"""Mock-up of the model as a desktop 'Model view' would show it: table cards with columns, relationship lines with 1 and * ends.
Drawn from reference/model_contract.json (every table, column and type) and pipeline/warehouse/model_rels.py (every relationship).
It is an illustration, labelled as such on the image. Output: docs/assets/powerbi/new/model-mock.png"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; pass  # the bootstrap above puts every pipeline folder on the path
from model_rels import RELS, UNRELATED
import os
OUT = Path(os.environ.get('ASSET_OUT') or (ROOT / 'docs' / 'assets' / 'powerbi' / 'new'))
OUT.mkdir(parents=True, exist_ok=True)
_MODEL = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())
CT = _MODEL['tables']
import headline
src = (ROOT / 'pipeline' / 'model' / 'render_model_full.py').read_text()
# every card of the full diagram, with the position letter and the row label it carries; skill_daily's label is a call,
# not a literal, so it is captured as an empty label and filled from headline below
meta = {n: (side, lab) for n, side, lab in
        re.findall(r"card\('(\w+)', '(\w)', '\w+', (?:'([^']*)'|headline\.history_label\(\))", src)}
meta.pop('Date', None)      # the calculated Date table is not a loaded table, so the mock-up of the load does not draw it
assert set(meta) == set(CT), sorted(set(meta) ^ set(CT))
assert len(CT) == _MODEL['expected_tables'] and len(RELS) == _MODEL['expected_relationships']
KEYS = {}
for a, ak, b, bk, _ in RELS: KEYS.setdefault(a, {})[ak] = 'PK'; KEYS.setdefault(b, {}).setdefault(bk, 'FK')
CW, HH, RH, GAP, MAXC = 262, 30, 22, 34, 7
def rows(n):
    cols = list(CT[n]['columns'].items()); ks = KEYS.get(n, {})
    first = [c for c in cols if c[0] in ks]; rest = [c for c in cols if c[0] not in ks]
    show = (first + rest)[:max(MAXC, len(first))]; hidden = len(cols) - len(show)
    return show, hidden
cards = {}
for n, (side, info) in meta.items():
    show, hidden = rows(n); nr = len(show) + (1 if hidden else 0)
    label = info or headline.history_label()
    cards[n] = dict(side=side, info=headline.row_label(n, label).split(' · ')[0], show=show, hidden=hidden, h=HH + RH * nr, total=len(CT[n]['columns']))
XL, XC, XR, TOP = 110, 760, 1400, 150
col_y = {}
def stack(side, x):
    y = TOP
    for n, c in cards.items():
        if c['side'] == side: c['x'], c['y'] = x, y; y += c['h'] + GAP
    return y
yc = stack('c', XC)
# side columns: place each card near the average key row of its partners
for side, x in (('l', XL), ('r', XR)):
    items = []
    for n, c in cards.items():
        if c['side'] != side: continue
        ps = [cards[a]['y'] + HH + RH * (1 + [k for k, _ in cards[a]['show']].index(ak)) - RH / 2 for a, ak, b, bk, _ in RELS if b == n and cards[a]['side'] == 'c' and ak in [k for k, _ in cards[a]['show']]]
        items.append(((sum(ps) / len(ps) - c['h'] / 2) if ps else 1e9, n))
    items.sort(); cur = TOP
    for want, n in items:
        c = cards[n]; c['x'] = x; c['y'] = cur if want >= 1e9 else max(cur, want); cur = c['y'] + c['h'] + GAP
    col_y[side] = cur
CB = max(yc, *col_y.values())
def rowy(n, k):
    c = cards[n]; names = [a for a, _ in c['show']]
    return c['y'] + HH + RH * names.index(k) + RH / 2
def tcard(n):
    c = cards[n]; r = ''
    for a, t in c['show']:
        k = KEYS.get(n, {}).get(a, '')
        icon = {'text': 'ab', 'int': '123', 'float': '1.2', 'date': 'cal', 'timestamp': 'ts'}[t]
        tag = f'<em class="{k.lower()}">{k}</em>' if k else ''
        r += f'<div class="r"><i>{icon}</i><span>{a}</span>{tag}</div>'
    if c['hidden']: r += f'<div class="r more"><span>... {c["hidden"]} more columns (of {c["total"]})</span></div>'
    return (f'<div class="t" style="left:{c["x"]}px;top:{c["y"]}px;width:{CW}px;height:{c["h"]}px"><div class="th"><b>{n}</b><s>{c["info"]}</s></div>{r}</div>')
svg = ''
for a, ak, b, bk, _ in RELS:
    ca, cb = cards[a], cards[b]; y1, y2 = rowy(a, ak), rowy(b, bk)
    if ca['side'] == 'c' and cb['side'] == 'c':
        x1 = x2 = XC; svg_path = f'M{x1},{y1} C{x1-90},{y1} {x2-90},{y2} {x2},{y2}'; mx, my = XC - 68, (y1 + y2) / 2; ang = 90 if y2 > y1 else -90
        e1, e2, s1, s2 = x1, x2, -1, -1
    else:
        r = cb['side'] == 'r'; x1 = XC + CW if r else XC; x2 = XR if r else XL + CW; d = (x2 - x1) / 2
        svg_path = f'M{x1},{y1} C{x1+d},{y1} {x2-d},{y2} {x2},{y2}'; mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ang = 0 if r else 180; s1, s2 = (1, -1) if r else (-1, 1)
        import math; ang = math.degrees(math.atan2(y2 - y1, (x2 - x1) * .5 + 1e-9)) if r else math.degrees(math.atan2(-(y2 - y1), -(x2 - x1) * .5 - 1e-9)) + 180
        if not r: ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        e1, e2 = x1, x2
    svg += f'<path d="{svg_path}" fill="none" stroke="#6B6A69" stroke-width="1.6"/>'
    svg += f'<polygon points="-6,-5 6,0 -6,5" fill="#6B6A69" transform="translate({mx},{my}) rotate({ang})"/>'
    for x, y, s, t in ((e1, y1, s1, '1'), (e2, y2, s2, '*')):
        svg += f'<rect x="{x + s*14 - 8}" y="{y - 20}" width="16" height="16" rx="3" fill="#fff" stroke="#8A8886"/><text x="{x + s*14}" y="{y - 8}" text-anchor="middle" font-size="12" font-weight="700" fill="#323130">{t}</text>'
W, H = 1990, int(CB + 190)
html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:InterV;src:url('file:///home/sandbox/fonts/inter.ttf');font-weight:100 900}}
*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:{W}px;height:{H}px;overflow:hidden;font-family:InterV,sans-serif;color:#201F1E;background:#F3F2F1}}
.title{{position:absolute;left:0;top:0;width:{W}px;height:34px;background:#fff;border-bottom:1px solid #E1DFDD;font-size:13px;display:flex;align-items:center;padding:0 16px;color:#323130}}
.title b{{margin-left:auto;margin-right:auto;font-weight:600}}
.rib{{position:absolute;left:0;top:34px;width:{W}px;height:56px;background:#fff;border-bottom:1px solid #E1DFDD;display:flex;align-items:center;padding:0 16px;gap:26px;font-size:13px;color:#323130}}
.rib u{{text-decoration:none;padding:6px 2px}}.rib u.on{{border-bottom:2px solid #118DFF;font-weight:600}}.rib span{{color:#8A8886}}
.rail{{position:absolute;left:0;top:90px;width:56px;bottom:34px;background:#fff;border-right:1px solid #E1DFDD}}
.rail div{{width:56px;height:52px;display:flex;align-items:center;justify-content:center;font-size:11px;color:#605E5C}}.rail div.on{{border-left:3px solid #118DFF;background:#F3F2F1;color:#201F1E;font-weight:600}}
.canvas{{position:absolute;left:56px;top:90px;right:0;bottom:34px;background-color:#FAF9F8;background-image:radial-gradient(#D2D0CE 1px,transparent 1px);background-size:20px 20px}}
.banner{{position:absolute;left:130px;top:104px;background:#FFF4CE;border:1px solid #F2C94C;color:#5C4400;font-size:14px;font-weight:600;padding:8px 16px;border-radius:4px;z-index:5}}
.t{{position:absolute;background:#fff;border:1px solid #8A8886;box-shadow:0 1.6px 3.6px rgba(0,0,0,.13);overflow:hidden}}
.th{{height:{HH}px;background:#F3F2F1;border-bottom:1px solid #C8C6C4;border-top:3px solid #118DFF;padding:0 10px;display:flex;align-items:center;justify-content:space-between}}.th b{{font-size:13px;font-weight:600}}.th s{{text-decoration:none;font-size:10.5px;color:#605E5C}}
.r{{height:{RH}px;display:flex;align-items:center;padding:0 10px;font-size:12px;gap:8px}}.r i{{font-style:normal;width:24px;font-size:9.5px;color:#118DFF;font-weight:700}}.r span{{flex:1}}.r.more span{{color:#8A8886;font-style:italic}}
.r em{{font-style:normal;font-size:9px;font-weight:700;border-radius:3px;padding:1px 5px;background:#E1DFDD;color:#323130}}.r em.pk{{background:#FFF1B8;color:#6B4E00}}
.tabs{{position:absolute;left:0;bottom:0;width:{W}px;height:34px;background:#fff;border-top:1px solid #E1DFDD;font-size:12px;display:flex;align-items:center;padding-left:70px;gap:20px;color:#323130}}.tabs b{{border-bottom:2px solid #118DFF;padding:8px 4px;font-weight:600}}
.note{{position:absolute;left:130px;bottom:50px;font-size:12px;color:#605E5C;line-height:1.5}}
</style></head><body>
<div class="title">Skill-Gap-Model.pbix<b>Skill-Gap-Model  -  MOCK-UP</b></div>
<div class="rib"><u>File</u><u>Home</u><u>Insert</u><u>Modeling</u><u class="on">View</u><u>Help</u><span>|</span><span>Manage relationships</span><span>New measure</span><span>Edit properties</span></div>
<div class="rail"><div>Report</div><div>Table</div><div class="on">Model</div></div><div class="canvas"></div>
<div class="banner">MOCK-UP, not a screenshot: how the model is planned to look, drawn from the {len(CT)} tables and {len(RELS)} relationships in the repository</div>
<svg style="position:absolute;left:0;top:0" width="{W}" height="{H}">{svg}</svg>
{''.join(tcard(n) for n in cards)}
<div class="note">1 = unique key side, * = many side. The arrow in the middle of each line is the filter direction (single, one side to many side). All {len(RELS)} relationships are one-to-many.<br>pipeline_run has no relationship by design. Cards list key columns first, then the others in table order; the contract has the full column lists.</div>
<div class="tabs"><b>All tables</b><span>+</span></div></body></html>'''
(OUT / 'model-mock.html').write_text(html)
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', f'--window-size={W},{H}',
                f'--screenshot={OUT / "model-mock.png"}', f'file://{OUT / "model-mock.html"}'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import png_opt                                   # a 256-colour palette holds a flat diagram: 60-68% fewer
png_opt.shrink(OUT / 'model-mock.png')                 # bytes. Before the stamp: Pillow would drop the tEXt chunk
import check_diagram as _C                      # the stamp lives with the checks, so writer and reader cannot drift
_C.stamp(OUT / 'model-mock.png', html.encode(), key=b'html-sha256')
print('ok', W, H)
