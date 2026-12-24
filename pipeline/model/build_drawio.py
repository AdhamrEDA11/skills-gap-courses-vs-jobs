import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Builds the Analysis and Design diagram set, in two formats from one model.

  python pipeline/model/build_drawio.py            write every .drawio, .svg and .png
  python pipeline/model/build_drawio.py --list     list the files it writes
  python pipeline/model/build_drawio.py --check    parse every .drawio and report structural problems

Three files per diagram: the .drawio is the editable source (uncompressed mxGraph XML), the .svg carries the
project palette for the documents, and the .png is the same picture drawn as a draw.io canvas would draw it
(its palette, its grid, its arrowheads) for anyone who wants the quick look. The PNG needs a headless Chrome;
without one the other two are still written.

Every diagram is declared once, as nodes and edges in one coordinate system. Two renderers read that
declaration: one writes an uncompressed mxGraph XML file (mxfile, editable by hand in draw.io), the other
writes the SVG next to it. Because both come from the same model, the picture and the editable file cannot
drift apart: change a coordinate here and both files move.

Colours, type and shapes follow docs/assets/docs.css and docs/assets/gate-flow.svg: navy for structure, one
accent per layer, DejaVu Sans, thin rules. Each canvas is 900 units wide, so it sits in a document at the
width of the text column, where 1 unit is about 0.2 mm.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[2]
import os
OUT = Path(os.environ.get('ASSET_OUT') or (ROOT / 'docs' / 'analysis-design' / 'diagrams'))

NAVY = "#0f2a4a"; BLUE = "#1f6fd1"; TEAL = "#12a38f"; PURPLE = "#7b4fc9"; ORANGE = "#f08a24"
RED = "#c0392b"; GREEN = "#2e9e5b"; AMBER = "#c97a10"
INK = "#17263c"; MUTE = "#5b6b82"; LINE = "#c9d4e5"; HAIR = "#e4eaf3"
BG = "#eef2f8"; SOFT = "#f7f9fd"; WHITE = "#ffffff"; SKY = "#dce9fa"; MINT = "#e3f4f0"
LILAC = "#eee8fa"; PEACH = "#fff2e0"; ROSE = "#fbe9e7"

FONT = "DejaVu Sans"

# The PNG export is drawn as a draw.io canvas would draw it: its own shape palette, a light grid, black
# edges and its default arrowheads, with a plain canvas label for the title. The .drawio and the .svg keep
# the project palette; only the PNG skin changes.
SKIN = {'drawio': False}
DRAWIO_FILL = {'proc': ('#dae8fc', '#6c8ebf'), 'entity': ('#f5f5f5', '#666666'),
               'store': ('#d5e8d4', '#82b366'), 'table': ('#dae8fc', '#6c8ebf'),
               'note': ('#fff2cc', '#d6b656'), 'dec': ('#ffe6cc', '#d79b00'),
               'uc': ('#dae8fc', '#6c8ebf'), 'actor': ('#ffffff', '#000000'),
               'start': ('#000000', '#000000'), 'end': ('#ffffff', '#000000'),
               'life': ('#dae8fc', '#6c8ebf'), 'lane': ('#f5f5f5', '#666666'),
               'box': ('#f5f5f5', '#666666'), 'stop': ('#f8cecc', '#b85450'),
               'phase': ('#dae8fc', '#6c8ebf')}
DRAWIO_INK, DRAWIO_MUTE, DRAWIO_EDGE = '#000000', '#666666', '#000000'


def skin_colours(n):
    if not SKIN['drawio']:
        return (n['fill'] or WHITE), (n['stroke'] or NAVY)
    return DRAWIO_FILL.get(n['kind'], (WHITE, NAVY))


# ----------------------------------------------------------------- the model
class Diagram:
    """One diagram: a title, a canvas, nodes, edges, a legend. Units are canvas units, origin top left."""

    def __init__(self, key, title, subtitle, w, h):
        self.key, self.title, self.subtitle = key, title, subtitle
        self.w, self.h = w, h
        self.nodes, self.edges, self.legend_items = [], [], []

    def node(self, nid, kind, x, y, w, h, label="", sub="", rows=None, fill=None, stroke=None,
             dashed=False, size=None, align="middle", valign="middle", bold=False, mono=False,
             colour=None, lw=1.2, rx=None):
        self.nodes.append(dict(id=nid, kind=kind, x=x, y=y, w=w, h=h, label=label, sub=sub,
                               rows=rows or [], fill=fill, stroke=stroke, dashed=dashed, size=size,
                               align=align, valign=valign, bold=bold, mono=mono, colour=colour,
                               lw=lw, rx=rx))
        return nid

    def edge(self, eid, src, dst, label="", points=None, kind="flow", colour=None, dashed=False,
             arrow="block", start_arrow="none", exit=None, entry=None, lw=1.4, label_at=None,
             label_bg=True, ends=None, floating=False):
        self.edges.append(dict(id=eid, src=src, dst=dst, label=label, points=points or [], kind=kind,
                               colour=colour, dashed=dashed, arrow=arrow, start_arrow=start_arrow,
                               exit=exit, entry=entry, lw=lw, label_at=label_at, label_bg=label_bg,
                               ends=ends, floating=floating))
        return eid

    def legend(self, *items):
        for kind, text in items:
            self.legend_items.append((kind, text))

    def get(self, nid):
        for n in self.nodes:
            if n['id'] == nid:
                return n
        raise KeyError(nid)


def tw(t, size):
    """Rough advance width of a string, in canvas units: good enough to wrap and to place labels."""
    return len(t) * size * 0.552


def wrap(text, size, maxw):
    lines, cur = [], ""
    for word in text.split():
        test = (cur + " " + word).strip()
        if tw(test, size) > maxw and cur:
            lines.append(cur); cur = word
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------- the SVG renderer
def svg_text(x, y, t, size=11, fill=INK, weight="normal", anchor="start", mono=False, ls=None,
             opacity=None):
    attrs = (f'x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
             f'font-weight="{weight}" text-anchor="{anchor}"')
    if mono:
        attrs += f' font-family="{FONT} Mono"'
    if ls:
        attrs += f' letter-spacing="{ls}"'
    if opacity:
        attrs += f' fill-opacity="{opacity}"'
    return f'<text {attrs}>{xml_escape(t)}</text>'


def svg_arrow_head(x, y, dx, dy, colour, size=8.0):
    """Solid triangle pointing along (dx,dy) from a point at the tip (x,y)."""
    n = (dx * dx + dy * dy) ** 0.5 or 1
    ux, uy = dx / n, dy / n
    bx, by = x - ux * size, y - uy * size
    px, py = -uy * size * 0.42, ux * size * 0.42
    return (f'<polygon points="{x:.1f},{y:.1f} {bx+px:.1f},{by+py:.1f} {bx-px:.1f},{by-py:.1f}" '
            f'fill="{colour}"/>')


def svg_crowsfoot(x, y, dx, dy, colour, size=9.0):
    """Crow's foot (many end) at a point, opening away from the line direction."""
    n = (dx * dx + dy * dy) ** 0.5 or 1
    ux, uy = dx / n, dy / n
    bx, by = x - ux * size, y - uy * size
    px, py = -uy * size * 0.62, ux * size * 0.62
    out = [f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{colour}" stroke-width="1.2"/>']
    for sx, sy in ((px, py), (0, 0), (-px, -py)):
        out.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{x+sx:.1f}" y2="{y+sy:.1f}" '
                   f'stroke="{colour}" stroke-width="1.2"/>')
    return "\n".join(out)


def svg_one_bar(x, y, dx, dy, colour, size=7.0):
    """The 'one' end of a crow's foot: one short bar across the line."""
    n = (dx * dx + dy * dy) ** 0.5 or 1
    ux, uy = dx / n, dy / n
    bx, by = x - ux * size, y - uy * size
    px, py = -uy * size * 0.6, ux * size * 0.6
    return (f'<line x1="{bx+px:.1f}" y1="{by+py:.1f}" x2="{bx-px:.1f}" y2="{by-py:.1f}" '
            f'stroke="{colour}" stroke-width="1.4"/>')


def svg_ellipse(x, y, rx, ry, fill, stroke, lw=1.2):
    return (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{lw}"/>')


def svg_node_svg(n):
    """Draw one node; returns the list of SVG elements."""
    k, x, y, w, h = n['kind'], n['x'], n['y'], n['w'], n['h']
    fill, stroke = skin_colours(n)
    out = []
    dash = ' stroke-dasharray="5 4"' if n['dashed'] else ""
    if k in ('proc', 'box', 'entity', 'note', 'lane', 'table', 'phase'):
        rx = n['rx'] if n['rx'] is not None else (10 if k == 'proc' else (6 if k == 'table' else 3))
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="{n["lw"]}"{dash}/>')
    elif k == 'store':
        ry = 7
        out.append(f'<path d="M{x},{y+ry} L{x},{y+h-ry} A{w/2},{ry} 0 0 0 {x+w},{y+h-ry} '
                   f'L{x+w},{y+ry} A{w/2},{ry} 0 0 0 {x},{y+ry} Z" fill="{fill}" stroke="{stroke}" '
                   f'stroke-width="{n["lw"]}"{dash}/>')
        out.append(f'<path d="M{x},{y+ry} A{w/2},{ry} 0 0 0 {x+w},{y+ry}" fill="none" '
                   f'stroke="{stroke}" stroke-width="{n["lw"]}"/>')
    elif k == 'dec':
        out.append(f'<polygon points="{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="{n["lw"]}"/>')
    elif k == 'uc':
        out.append(svg_ellipse(x + w / 2, y + h / 2, w / 2, h / 2, fill, stroke, n['lw']))
    elif k == 'start':
        out.append(f'<circle cx="{x+w/2}" cy="{y+h/2}" r="{min(w,h)/2}" fill="{stroke}" stroke="{stroke}"/>')
    elif k == 'end':
        r = min(w, h) / 2
        out.append(f'<circle cx="{x+w/2}" cy="{y+h/2}" r="{r}" fill="{WHITE}" stroke="{stroke}" stroke-width="1.6"/>')
        out.append(f'<circle cx="{x+w/2}" cy="{y+h/2}" r="{r*0.55}" fill="{stroke}"/>')
    elif k == 'life':
        hh = 44
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="4" fill="{fill}" stroke="{stroke}" '
                   f'stroke-width="{n["lw"]}"/>')
        out.append(f'<line x1="{x+w/2}" y1="{y+hh}" x2="{x+w/2}" y2="{y+h}" stroke="{stroke}" '
                   f'stroke-width="1.1" stroke-dasharray="5 5"/>')
    elif k == 'actor':
        cx = x + w / 2
        out.append(f'<circle cx="{cx}" cy="{y+11}" r="7.5" fill="{WHITE}" stroke="{stroke}" stroke-width="1.6"/>')
        out.append(f'<line x1="{cx}" y1="{y+18.5}" x2="{cx}" y2="{y+38}" stroke="{stroke}" stroke-width="1.6"/>')
        out.append(f'<line x1="{cx-13}" y1="{y+26}" x2="{cx+13}" y2="{y+26}" stroke="{stroke}" stroke-width="1.6"/>')
        out.append(f'<line x1="{cx}" y1="{y+38}" x2="{cx-11}" y2="{y+52}" stroke="{stroke}" stroke-width="1.6"/>')
        out.append(f'<line x1="{cx}" y1="{y+38}" x2="{cx+11}" y2="{y+52}" stroke="{stroke}" stroke-width="1.6"/>')

    # labels
    colour = DRAWIO_INK if SKIN['drawio'] else (n['colour'] or INK)
    size = n['size'] or (12 if k == 'proc' else 11)
    cx = x + w / 2
    if k == 'actor':
        out.append(svg_text(cx, y + h + 13, n['label'], 11.4, NAVY, "bold", "middle"))
        return out
    if k in ('start', 'end'):
        return out
    if k == 'life':
        out.append(svg_text(x + w / 2, y + 18, n['label'], size, colour, "bold", "middle"))
        if n['sub']:
            out.append(svg_text(x + w / 2, y + 32, n['sub'], 8.8, MUTE, "normal", "middle"))
        return out
    if n['rows']:
        pad = 9
        ty = y + pad + size * 0.95
        out.append(svg_text(x + pad, ty, n['label'], size, colour, "bold", "start"))
        if n['sub']:
            ty += 12
            out.append(svg_text(x + pad, ty, n['sub'], 8.8, MUTE, "normal", "start"))
        ty += 7
        out.append(f'<line x1="{x}" y1="{ty}" x2="{x+w}" y2="{ty}" stroke="{n["stroke"] or LINE}" stroke-width="1"/>')
        for badge, text, note in n['rows']:
            ty += 14.5
            if badge:
                bw = 15
                bcol = (('#b85450' if badge == 'PK' else '#6c8ebf') if SKIN['drawio']
                        else (ORANGE if badge == 'PK' else BLUE))
                out.append(f'<rect x="{x+pad}" y="{ty-8.5}" width="{bw}" height="11" rx="2" fill="{bcol}"/>')
                out.append(svg_text(x + pad + bw / 2, ty, badge, 7.2, WHITE, "bold", "middle"))
            out.append(svg_text(x + pad + 20, ty, text, 10, INK, "normal", "start"))
            if note:
                out.append(svg_text(x + w - pad, ty, note, 9, DRAWIO_MUTE if SKIN['drawio'] else MUTE,
                                    "normal", "end"))
        return out

    lines = wrap(n['label'], size, w - 16)
    sublines = wrap(n['sub'], 9.6, w - 16) if n['sub'] else []
    total = (len(lines) - 1) * size * 1.28 + (len(sublines) * 13 if sublines else 0)
    if n['valign'] == 'middle':
        ty = y + (h - total) / 2 + size * 0.86
    else:
        ty = y + 16 + size * 0.4
    for i, ln in enumerate(lines):
        out.append(svg_text(cx, ty + i * size * 1.28, ln, size, colour,
                            "bold" if n['bold'] else "normal", "middle", n['mono']))
    if sublines:
        sy = ty + (len(lines) - 1) * size * 1.28 + 14
        for i, ln in enumerate(sublines):
            out.append(svg_text(cx, sy + i * 12.4, ln, 9.6, DRAWIO_MUTE if SKIN['drawio'] else MUTE,
                                "normal", "middle"))
    return out


def end_label_points(e, pts):
    """Where the '1' and the 'n' of a cardinality go: just inside each end, off the line."""
    if not e['ends']:
        return []
    out = []
    for (a, b, txt) in ((pts[0], pts[1], e['ends'][0]), (pts[-1], pts[-2], e['ends'][1])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = (dx * dx + dy * dy) ** 0.5 or 1
        ux, uy = dx / n, dy / n
        out.append((a[0] + ux * 9 - uy * 6.5, a[1] + uy * 9 + ux * 6.5 + 3.2, txt))
    return out


def svg_edge_svg(d, e):
    src, dst = d.get(e['src']), d.get(e['dst'])
    colour = DRAWIO_EDGE if SKIN['drawio'] else (e['colour'] or MUTE)
    p0 = edge_end(src, e.get('exit'), 'exit')
    p1 = edge_end(dst, e.get('entry'), 'entry')
    pts = [p0] + [tuple(p) for p in e['points']] + [p1]
    out = []
    dash = ' stroke-dasharray="6 5"' if e['dashed'] else ""
    out.append(f'<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) +
               f'" fill="none" stroke="{colour}" stroke-width="{e["lw"]}" stroke-linejoin="round"{dash}/>')
    # arrow at the destination end, aimed along the last segment
    dx, dy = p1[0] - pts[-2][0], p1[1] - pts[-2][1]
    if e['arrow'] == 'block':
        out.append(svg_arrow_head(p1[0], p1[1], dx, dy, colour, 11.0 if SKIN['drawio'] else 8.0))
    elif e['arrow'] == 'open':
        n = (dx * dx + dy * dy) ** 0.5 or 1
        ux, uy = dx / n, dy / n
        px, py = -uy * 7, ux * 7
        out.append(f'<polyline points="{p1[0]-ux*10+px:.1f},{p1[1]-uy*10+py:.1f} {p1[0]:.1f},{p1[1]:.1f} '
                   f'{p1[0]-ux*10-px:.1f},{p1[1]-uy*10-py:.1f}" fill="none" stroke="{colour}" stroke-width="1.4"/>')
    elif e['arrow'] == 'many':
        out.append(svg_crowsfoot(p1[0], p1[1], dx, dy, colour))
    elif e['arrow'] == 'one':
        out.append(svg_one_bar(p1[0], p1[1], dx, dy, colour))
    dx0, dy0 = pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]
    if e['start_arrow'] == 'many':
        out.append(svg_crowsfoot(p0[0], p0[1], dx0, dy0, colour))
    elif e['start_arrow'] == 'one':
        out.append(svg_one_bar(p0[0], p0[1], dx0, dy0, colour))
    for lx, ly, txt in end_label_points(e, pts):
        out.append(svg_text(lx, ly, txt, 9, colour, "bold", "middle"))
    if e['label']:
        lx, ly = e['label_at'] or mid_point(pts)
        size = 9.4
        wd = tw(e['label'], size) + 8
        if e['label_bg']:
            out.append(f'<rect x="{lx-wd/2:.1f}" y="{ly-9.4:.1f}" width="{wd:.1f}" height="13" rx="2.5" '
                       f'fill="{WHITE}" fill-opacity="0.94"/>')
        out.append(svg_text(lx, ly + 0.5, e['label'], size, colour, "normal", "middle"))
    return out


def edge_end(n, anchor, which):
    """The point an edge leaves or enters, from an (fx,fy) fraction of the node box."""
    if anchor is None:
        # default: centre of the side that faces the other end (set by the caller through points)
        anchor = (0.5, 0.5)
    fx, fy = anchor
    return (n['x'] + n['w'] * fx, n['y'] + n['h'] * fy)


def mid_point(pts):
    """Midpoint by arc length, so a label sits on the middle of the run rather than of the vertex list."""
    segs, total = [], 0.0
    for a, b in zip(pts, pts[1:]):
        ln = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        segs.append((a, b, ln)); total += ln
    if total == 0:
        return pts[0]
    half, run = total / 2, 0.0
    for a, b, ln in segs:
        if run + ln >= half and ln > 0:
            t = (half - run) / ln
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        run += ln
    return pts[-1]


def svg_grid(d):
    """The light 10-unit grid of a draw.io canvas, drawn under everything."""
    out = []
    step = 10
    for x in range(0, d.w + 1, step):
        out.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{d.h}" stroke="#eeeeee" stroke-width="1"/>')
    for y in range(0, d.h + 1, step):
        out.append(f'<line x1="0" y1="{y}" x2="{d.w}" y2="{y}" stroke="#eeeeee" stroke-width="1"/>')
    return out


def render_svg(d):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {d.w} {d.h}" width="{d.w}" '
           f'height="{d.h}">',
           f'<rect x="0" y="0" width="{d.w}" height="{d.h}" fill="{WHITE}"/>']
    if SKIN['drawio']:
        out += svg_grid(d)
        out.append(svg_text(16, 24, d.title, 13, DRAWIO_INK, "normal"))
        if d.subtitle:
            out.append(svg_text(16, 40, d.subtitle, 10.2, DRAWIO_MUTE, "normal"))
    else:
        out.append(svg_text(16, 26, d.title, 15.5, NAVY, "bold"))
        if d.subtitle:
            out.append(svg_text(16, 44, d.subtitle, 10.6, MUTE))
    for n in d.nodes:
        out += svg_node_svg(n)
    for e in d.edges:
        out += svg_edge_svg(d, e)
    if d.legend_items:
        out += svg_legend(d)
    out.append('</svg>')
    return "\n".join(out) + "\n"


LEGEND_GLYPH = {
    'proc': 'process', 'entity': 'external entity', 'store': 'data store', 'table': 'table',
    'note': 'note', 'actor': 'actor', 'uc': 'use case', 'dec': 'decision', 'flow': 'data flow',
    'erd': "one-to-many", 'msg': 'message', 'stop': 'stop / failure path', 'lane': 'boundary',
    'start': 'start', 'end': 'end', 'phase': 'stage',
}


def legend_layout(d):
    """Where each legend glyph and label goes: shared by both renderers, so the panel matches too."""
    x0, y0 = 16, d.h - 60
    items = d.legend_items
    cols = 4 if len(items) > 4 else 3
    per = (len(items) + cols - 1) // cols
    cw = (d.w - 52) / cols
    out = []
    for i, (kind, text) in enumerate(items):
        col, row = i // per, i % per
        out.append((kind, text, x0 + 12 + col * cw, y0 + 24 + row * 14))
    return (x0, y0, d.w - 32, 22 + per * 14), out


def svg_legend(d):
    (x0, y0, bw, bh), items = legend_layout(d)
    if SKIN['drawio']:
        out = [f'<rect x="{x0}" y="{y0}" width="{bw}" height="{bh}" rx="4" fill="#f5f5f5" stroke="#666666" '
               f'stroke-width="1"/>']
        out.append(svg_text(x0 + 10, y0 + 14, "LEGEND", 7.6, DRAWIO_MUTE, "bold", ls="1.4"))
        for kind, text, gx, gy in items:
            out += legend_glyph(kind, gx, gy)
            out.append(svg_text(gx + 22, gy + 3.4, text, 9.2, DRAWIO_INK))
        return out
    out = [f'<rect x="{x0}" y="{y0}" width="{bw}" height="{bh}" rx="4" fill="{SOFT}" stroke="{LINE}" stroke-width="1"/>']
    out.append(svg_text(x0 + 10, y0 + 14, "LEGEND", 7.6, MUTE, "bold", ls="1.4"))
    for kind, text, gx, gy in items:
        out += legend_glyph(kind, gx, gy)
        out.append(svg_text(gx + 22, gy + 3.4, text, 9.2, INK))
    return out


DRAWIO_GLYPH = {'BLUE': '#000000', 'NAVY': '#000000', 'TEAL': '#82b366', 'MINT': '#d5e8d4',
                'PURPLE': '#9673a6', 'ORANGE': '#d79b00', 'PEACH': '#fff2cc', 'RED': '#b85450',
                'ROSE': '#f8cecc', 'LINE': '#666666', 'MUTE': '#000000', 'BG': '#f5f5f5'}


DRAWIO_GLYPH_KIND = {
    'proc': {'BLUE': '#6c8ebf', 'WHITE': '#dae8fc'}, 'phase': {'BLUE': '#6c8ebf', 'WHITE': '#dae8fc'},
    'entity': {'NAVY': '#666666', 'WHITE': '#f5f5f5'},
    'store': {'TEAL': '#82b366', 'MINT': '#d5e8d4'},
    'table': {'PURPLE': '#6c8ebf', 'WHITE': '#dae8fc'},
    'uc': {'TEAL': '#6c8ebf', 'MINT': '#dae8fc'},
    'dec': {'ORANGE': '#d79b00', 'PEACH': '#ffe6cc'},
    'note': {'ORANGE': '#d6b656', 'PEACH': '#fff2cc'},
    'stop': {'RED': '#b85450', 'ROSE': '#f8cecc'},
    'lane': {'LINE': '#666666', 'BG': '#f5f5f5'},
}


def legend_glyph(kind, x, y):
    """Legend glyphs in the draw.io palette when the PNG skin is on, otherwise in the project palette."""
    if not SKIN['drawio']:
        return _legend_glyph(kind, x, y)
    saved = {}
    try:
        for name, val in dict(DRAWIO_GLYPH, **DRAWIO_GLYPH_KIND.get(kind, {})).items():
            saved[name] = globals()[name]
            globals()[name] = val
        return _legend_glyph(kind, x, y)
    finally:
        for name, val in saved.items():
            globals()[name] = val


def _legend_glyph(kind, x, y):
    """A 16 x 9 mini glyph at (x,y), matching the shapes the diagram itself uses."""
    if kind in ('proc', 'phase'):
        return [f'<rect x="{x}" y="{y-6}" width="16" height="10" rx="3" fill="{WHITE}" stroke="{BLUE}" stroke-width="1.1"/>']
    if kind == 'entity':
        return [f'<rect x="{x}" y="{y-6}" width="16" height="10" fill="{WHITE}" stroke="{NAVY}" stroke-width="1.1"/>']
    if kind == 'store':
        return [f'<path d="M{x},{y-5} L{x},{y+2} A8,2.5 0 0 0 {x+16},{y+2} L{x+16},{y-5} A8,2.5 0 0 0 {x},{y-5} Z" '
                f'fill="{MINT}" stroke="{TEAL}" stroke-width="1.1"/>']
    if kind == 'table':
        return [f'<rect x="{x}" y="{y-6}" width="16" height="10" fill="{WHITE}" stroke="{PURPLE}" stroke-width="1.1"/>',
                f'<line x1="{x}" y1="{y-3}" x2="{x+16}" y2="{y-3}" stroke="{PURPLE}" stroke-width="0.9"/>']
    if kind == 'note':
        return [f'<rect x="{x}" y="{y-6}" width="16" height="10" rx="2" fill="{PEACH}" stroke="{ORANGE}" '
                f'stroke-width="1.1" stroke-dasharray="3 2"/>']
    if kind == 'uc':
        return [svg_ellipse(x + 8, y - 1, 8, 5, MINT, TEAL, 1.1)]
    if kind == 'actor':
        return [f'<circle cx="{x+8}" cy="{y-5}" r="2.6" fill="{WHITE}" stroke="{NAVY}" stroke-width="1.1"/>',
                f'<line x1="{x+8}" y1="{y-2.4}" x2="{x+8}" y2="{y+2}" stroke="{NAVY}" stroke-width="1.1"/>',
                f'<line x1="{x+3}" y1="{y-0.5}" x2="{x+13}" y2="{y-0.5}" stroke="{NAVY}" stroke-width="1.1"/>',
                f'<line x1="{x+8}" y1="{y+2}" x2="{x+4}" y2="{y+5.5}" stroke="{NAVY}" stroke-width="1.1"/>',
                f'<line x1="{x+8}" y1="{y+2}" x2="{x+12}" y2="{y+5.5}" stroke="{NAVY}" stroke-width="1.1"/>']
    if kind == 'dec':
        return [f'<polygon points="{x+8},{y-6} {x+16},{y-1} {x+8},{y+4} {x},{y-1}" fill="{PEACH}" '
                f'stroke="{ORANGE}" stroke-width="1.1"/>']
    if kind == 'start':
        return [f'<circle cx="{x+8}" cy="{y-1}" r="4" fill="{NAVY}"/>']
    if kind == 'end':
        return [f'<circle cx="{x+8}" cy="{y-1}" r="4.5" fill="{WHITE}" stroke="{NAVY}" stroke-width="1.3"/>',
                f'<circle cx="{x+8}" cy="{y-1}" r="2.2" fill="{NAVY}"/>']
    if kind == 'flow':
        return [f'<line x1="{x}" y1="{y-1}" x2="{x+13}" y2="{y-1}" stroke="{MUTE}" stroke-width="1.3"/>',
                f'<polygon points="{x+16},{y-1} {x+11},{y-4} {x+11},{y+2}" fill="{MUTE}"/>']
    if kind == 'erd':
        return [f'<line x1="{x}" y1="{y-1}" x2="{x+16}" y2="{y-1}" stroke="{PURPLE}" stroke-width="1.2"/>',
                f'<line x1="{x+2}" y1="{y-5}" x2="{x+2}" y2="{y+3}" stroke="{PURPLE}" stroke-width="1.2"/>',
                f'<line x1="{x+10}" y1="{y-1}" x2="{x+16}" y2="{y-5}" stroke="{PURPLE}" stroke-width="1"/>',
                f'<line x1="{x+10}" y1="{y-1}" x2="{x+16}" y2="{y+3}" stroke="{PURPLE}" stroke-width="1"/>']
    if kind == 'msg':
        return [f'<line x1="{x}" y1="{y-1}" x2="{x+13}" y2="{y-1}" stroke="{BLUE}" stroke-width="1.3"/>',
                f'<polygon points="{x+16},{y-1} {x+11},{y-3.6} {x+11},{y+1.6}" fill="{BLUE}"/>']
    if kind == 'reply':
        return [f'<line x1="{x}" y1="{y-1}" x2="{x+13}" y2="{y-1}" stroke="{MUTE}" stroke-width="1.2" stroke-dasharray="4 3"/>',
                f'<polygon points="{x+16},{y-1} {x+11},{y-4} {x+11},{y+2}" fill="{MUTE}"/>']
    if kind == 'seq':
        return [f'<line x1="{x}" y1="{y-1}" x2="{x+13}" y2="{y-1}" stroke="{MUTE}" stroke-width="1.2" stroke-dasharray="4 3"/>',
                f'<polygon points="{x+16},{y-1} {x+11},{y-4} {x+11},{y+2}" fill="{MUTE}"/>']
    if kind == 'stop':
        return [f'<rect x="{x}" y="{y-6}" width="16" height="10" rx="2" fill="{ROSE}" stroke="{RED}" stroke-width="1.1"/>']
    return [f'<rect x="{x}" y="{y-6}" width="16" height="10" rx="2" fill="{BG}" stroke="{LINE}" stroke-width="1"/>']


# ----------------------------------------------------------------- the draw.io renderer
ARROW = {'block': 'block', 'none': 'none', 'open': 'open', 'many': 'ERmany', 'one': 'ERone'}


def dq(v):
    return xml_escape(str(v), {'"': '&quot;'})


def drawio_label(n):
    """The cell's label as HTML: the same lines the SVG draws, in the same order."""
    colour = n['colour'] or INK
    size = n['size'] or (12 if n['kind'] == 'proc' else 11)
    if n['kind'] == 'actor':
        return xml_escape(n['label'])
    if n['rows']:
        head = f'<b>{xml_escape(n["label"])}</b>'
        if n['sub']:
            head += f'<br><span style="color:{MUTE};font-size:8.8px">{xml_escape(n["sub"])}</span>'
        head += '<hr size="1">'
        for badge, text, note in n['rows']:
            line = ''
            if badge:
                bc = '#c0392b' if badge == 'PK' else BLUE
                line += f'<span style="color:{bc};font-weight:700">&#160;{badge}</span>&#160;'
            line += f'<span style="color:{INK}">{xml_escape(text)}</span>'
            if note:
                line += f'<span style="color:{MUTE}">&#160;{xml_escape(note)}</span>'
            head += line + '<br>'
        return head.rstrip('<br>')
    lines = wrap(n['label'], size, n['w'] - 16)
    out = '<br>'.join(xml_escape(x) for x in lines)
    if n['sub']:
        for x in wrap(n['sub'], 9.6, n['w'] - 16):
            out += f'<br><span style="color:{MUTE};font-size:9.6px">{xml_escape(x)}</span>'
    return out


def drawio_style(n):
    fill = n['fill'] or WHITE
    stroke = n['stroke'] or NAVY
    k = n['kind']
    size = n['size'] or (12 if k == 'proc' else 11)
    colour = n['colour'] or INK
    base = (f'html=1;whiteSpace=wrap;fillColor={fill};strokeColor={stroke};strokeWidth={n["lw"]};'
            f'fontFamily={FONT};fontSize={size};fontColor={colour};'
            f'align={n["align"]};verticalAlign={n["valign"]};')
    if n['dashed']:
        base += 'dashed=1;'
    if n['bold']:
        base += 'fontStyle=1;'
    if k == 'proc':
        return 'rounded=1;arcSize=14;' + base
    if k in ('box', 'entity', 'lane', 'phase'):
        return 'rounded=0;' + base
    if k == 'store':
        return 'shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=7;' + base
    if k == 'table':
        return 'rounded=0;spacing=6;' + base
    if k == 'note':
        return 'shape=note;size=10;' + base
    if k == 'dec':
        return 'rhombus;' + base
    if k == 'uc':
        return 'ellipse;' + base
    if k == 'actor':
        return ('shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;'
                f'outlineConnect=0;fillColor={fill};strokeColor={stroke};strokeWidth=1.6;'
                f'fontFamily={FONT};fontSize=11.4;fontColor={NAVY};fontStyle=1;')
    if k == 'life':
        return ('shape=umlLifeline;perimeter=lifelinePerimeter;size=44;container=0;collapsible=0;'
                f'recursiveResize=0;outlineConnect=0;fillColor={fill};strokeColor={stroke};'
                f'fontFamily={FONT};fontSize={size};fontColor={colour};fontStyle=1;whiteSpace=wrap;html=1;')
    if k == 'start':
        return f'ellipse;html=1;fillColor={stroke};strokeColor={stroke};'
    if k == 'end':
        return f'ellipse;html=1;fillColor={WHITE};strokeColor={stroke};strokeWidth=2;'
    return 'rounded=0;' + base


def drawio_edge_style(d, e):
    colour = e['colour'] or MUTE
    s = (f'html=1;rounded=0;endArrow={ARROW[e["arrow"]]};endFill=1;'
         f'startArrow={ARROW[e["start_arrow"]]};startFill=1;'
         f'strokeColor={colour};strokeWidth={e["lw"]};fontFamily={FONT};fontSize=9.4;'
         f'fontColor={colour};labelBackgroundColor={WHITE};')
    if e['dashed']:
        s += 'dashed=1;'
    if e['exit']:
        s += f'exitX={e["exit"][0]};exitY={e["exit"][1]};exitDx=0;exitDy=0;exitPerimeter=0;'
    if e['entry']:
        s += f'entryX={e["entry"][0]};entryY={e["entry"][1]};entryDx=0;entryDy=0;entryPerimeter=0;'
    if not e['label_bg']:
        s = s.replace('labelBackgroundColor=#ffffff;', 'labelBackgroundColor=none;')
    return s


LEGEND_STYLE = {
    'proc': ('rounded=1;arcSize=30;', BLUE, WHITE),
    'entity': ('rounded=0;', NAVY, WHITE),
    'store': ('shape=cylinder3;', TEAL, MINT),
    'table': ('rounded=0;', PURPLE, WHITE),
    'note': ('shape=note;size=4;dashed=1;', ORANGE, PEACH),
    'uc': ('ellipse;', TEAL, MINT),
    'actor': ('shape=umlActor;', NAVY, WHITE),
    'dec': ('rhombus;', ORANGE, PEACH),
    'start': ('ellipse;', NAVY, NAVY),
    'end': ('ellipse;strokeWidth=2;', NAVY, WHITE),
    'stop': ('rounded=1;arcSize=25;', RED, ROSE),
    'lane': ('rounded=0;', LINE, BG),
}


def render_drawio(d):
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    cells.append(
        '<mxCell id="title" value="%s" style="text;html=1;align=left;verticalAlign=top;'
        'fontFamily=%s;fontSize=15.5;fontColor=%s;fontStyle=1;" vertex="1" parent="1">'
        '<mxGeometry x="16" y="8" width="%s" height="26" as="geometry"/></mxCell>'
        % (dq(d.title), FONT, NAVY, d.w - 32))
    if d.subtitle:
        cells.append(
            '<mxCell id="subtitle" value="%s" style="text;html=1;align=left;verticalAlign=top;'
            'fontFamily=%s;fontSize=10.6;fontColor=%s;" vertex="1" parent="1">'
            '<mxGeometry x="16" y="34" width="%s" height="20" as="geometry"/></mxCell>'
            % (dq(d.subtitle), FONT, MUTE, d.w - 32))
    for n in d.nodes:
        cells.append(
            '<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
            '<mxGeometry x="%s" y="%s" width="%s" height="%s" as="geometry"/></mxCell>'
            % (dq(n['id']), dq(drawio_label(n)), dq(drawio_style(n)),
               n['x'], n['y'], n['w'], n['h']))
    for e in d.edges:
        pts = ''.join('<mxPoint x="%s" y="%s"/>' % (round(x, 2), round(y, 2)) for x, y in e['points'])
        geo = '<mxGeometry relative="1" as="geometry">'
        if e.get('floating'):
            p0 = edge_end(d.get(e['src']), e.get('exit'), 'exit')
            p1 = edge_end(d.get(e['dst']), e.get('entry'), 'entry')
            geo += ('<mxPoint x="%s" y="%s" as="sourcePoint"/><mxPoint x="%s" y="%s" as="targetPoint"/>'
                    % (round(p0[0], 2), round(p0[1], 2), round(p1[0], 2), round(p1[1], 2)))
        if pts:
            geo += '<Array as="points">%s</Array>' % pts
        geo += '</mxGeometry>'
        if e.get('floating'):
            cells.append('<mxCell id="%s" value="%s" style="%s" edge="1" parent="1">%s</mxCell>'
                         % (dq(e['id']), dq(e['label']), dq(drawio_edge_style(d, e)), geo))
        else:
            cells.append('<mxCell id="%s" value="%s" style="%s" edge="1" parent="1" source="%s" target="%s">%s</mxCell>'
                         % (dq(e['id']), dq(e['label']), dq(drawio_edge_style(d, e)), dq(e['src']), dq(e['dst']), geo))
    for e in d.edges:
        if not e['ends']:
            continue
        pts = [edge_end(d.get(e['src']), e.get('exit'), 'exit')] + [tuple(p) for p in e['points']] + \
              [edge_end(d.get(e['dst']), e.get('entry'), 'entry')]
        for j, (lx, ly, txt) in enumerate(end_label_points(e, pts)):
            cells.append('<mxCell id="end_%s_%d" value="%s" style="text;html=1;align=center;verticalAlign=middle;'
                         'fontFamily=%s;fontSize=9;fontColor=%s;fontStyle=1;" vertex="1" parent="1">'
                         '<mxGeometry x="%s" y="%s" width="14" height="12" as="geometry"/></mxCell>'
                         % (dq(e['id']), j, dq(txt), FONT, dq(e['colour'] or MUTE), lx - 7, ly - 9))
    if d.legend_items:
        (x0, y0, bw, bh), items = legend_layout(d)
        cells.append('<mxCell id="legend_box" value="" style="rounded=1;arcSize=8;fillColor=%s;strokeColor=%s;" '
                     'vertex="1" parent="1"><mxGeometry x="%s" y="%s" width="%s" height="%s" as="geometry"/></mxCell>'
                     % (SOFT, LINE, x0, y0, bw, bh))
        cells.append('<mxCell id="legend_title" value="LEGEND" style="text;html=1;align=left;verticalAlign=middle;'
                     'fontFamily=%s;fontSize=7.6;fontColor=%s;fontStyle=1;" vertex="1" parent="1">'
                     '<mxGeometry x="%s" y="%s" width="60" height="12" as="geometry"/></mxCell>'
                     % (FONT, MUTE, x0 + 10, y0 + 7))
        for i, (kind, text, gx, gy) in enumerate(items):
            if kind in LEGEND_STYLE:
                shape, stroke, fill = LEGEND_STYLE[kind]
                cells.append('<mxCell id="lg_g%d" value="" style="%shtml=1;fillColor=%s;strokeColor=%s;'
                             'strokeWidth=1.1;" vertex="1" parent="1">'
                             '<mxGeometry x="%s" y="%s" width="16" height="10" as="geometry"/></mxCell>'
                             % (i, shape, fill, stroke, gx, gy - 6))
            else:
                arrow = 'block' if kind in ('flow', 'msg', 'seq', 'reply') else 'ERmany'
                col = PURPLE if kind == 'erd' else (BLUE if kind == 'msg' else MUTE)
                cells.append('<mxCell id="lg_l%d" value="" style="html=1;rounded=0;endArrow=%s;endFill=1;'
                             'strokeColor=%s;strokeWidth=1.3;%s" edge="1" parent="1">'
                             '<mxGeometry relative="1" as="geometry"><mxPoint x="%s" y="%s" as="sourcePoint"/>'
                             '<mxPoint x="%s" y="%s" as="targetPoint"/></mxGeometry></mxCell>'
                             % (i, arrow, col, 'dashed=1;' if kind in ('seq', 'reply') else '', gx, gy - 1, gx + 16, gy - 1))
            cells.append('<mxCell id="lg_t%d" value="%s" style="text;html=1;align=left;verticalAlign=middle;'
                         'fontFamily=%s;fontSize=9.2;fontColor=%s;" vertex="1" parent="1">'
                         '<mxGeometry x="%s" y="%s" width="%s" height="12" as="geometry"/></mxCell>'
                         % (i, dq(text), FONT, INK, gx + 22, gy - 5, 160))
    body = "\n".join(cells)
    return ('<mxfile host="app.diagrams.net" agent="pipeline/model/build_drawio.py" version="24.7.17" type="device">\n'
            '  <diagram id="%s" name="%s">\n'
            '    <mxGraphModel dx="1400" dy="1000" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" '
            'arrows="1" fold="1" page="1" pageScale="1" pageWidth="%s" pageHeight="%s" math="0" shadow="0">\n'
            '      <root>\n%s\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n'
            % (dq(d.key), dq(d.title), d.w, d.h, body))


# ----------------------------------------------------------------- 1. context (DFD level 0)
def context():
    d = Diagram('01-context', 'Context diagram (DFD level 0)',
                'The whole project as one process, the parties outside it, and the data that crosses the boundary.',
                900, 560)
    d.node('jobs', 'entity', 30, 110, 180, 58, 'Job feeds',
           'Remote job boards · Greenhouse · Lever · Ashby career boards', size=11.6, bold=True, colour=NAVY)
    d.node('courses', 'entity', 30, 210, 180, 58, 'Course catalogs',
           'MIT Learn · MITx Online · Microsoft Learn · freeCodeCamp', size=11.6, bold=True, colour=NAVY)
    d.node('sys', 'proc', 320, 150, 260, 140, 'Skills gap: courses vs jobs',
           'collect · clean and load · skills · quality gates · marts · site and documents',
           fill=BG, stroke=BLUE, size=13, bold=True, colour=NAVY, lw=1.8)
    d.node('reader', 'entity', 720, 110, 160, 58, 'Reader', 'a browser on GitHub Pages',
           size=11.6, bold=True, colour=NAVY)
    d.node('maint', 'entity', 720, 215, 160, 58, 'Maintainer', 'Adham: code, docs, data',
           size=11.6, bold=True, colour=NAVY)
    d.node('disp', 'entity', 320, 400, 260, 64, 'Cron and n8n dispatcher',
           'GitHub schedule, or a dispatch event', size=11.6, bold=True, colour=NAVY)
    d.node('note', 'note', 30, 330, 250, 78, 'Some sources refused automated access: a block, a challenge or no API. Nothing here '
           'bypasses a challenge, a login or a key gate.',
           size=9.8, fill=PEACH, stroke=ORANGE, dashed=True)
    d.edge('f1', 'jobs', 'sys', 'postings, JSON', points=[(270, 139), (270, 185)],
           exit=(1, 0.5), entry=(0, 0.25), label_at=(265, 132))
    d.edge('f2', 'courses', 'sys', 'catalogs, JSON', points=[(270, 239), (270, 255)],
           exit=(1, 0.5), entry=(0, 0.75), label_at=(265, 232))
    d.edge('f3', 'sys', 'reader', 'pages, exports', points=[(670, 185), (670, 139)],
           exit=(1, 0.25), entry=(0, 0.5), label_at=(670, 132))
    d.edge('f4', 'sys', 'maint', 'gate report, PDFs', points=[(670, 255), (670, 244)],
           exit=(1, 0.75), entry=(0, 0.5), label_at=(670, 232))
    d.edge('f5', 'maint', 'sys', 'code, docs, CSVs',
           points=[(805, 273), (805, 335), (515, 335), (515, 290)],
           exit=(0.5, 1), entry=(0.75, 1), label_at=(660, 328))
    d.edge('f6', 'disp', 'sys', 'dispatch', points=[(420, 400), (420, 290)],
           exit=(0.38, 0), entry=(0.38, 1), label_at=(420, 355))
    d.edge('f7', 'sys', 'disp', 'run status', points=[(480, 290), (480, 400)],
           exit=(0.62, 1), entry=(0.62, 0), label_at=(480, 320))
    d.legend(('entity', 'external entity'), ('proc', 'the system, as one process'),
             ('flow', 'data that crosses the boundary'), ('note', 'a limit on the sources'))
    return d


# ----------------------------------------------------------------- 2. DFD level 1
def dfd1():
    d = Diagram('02-dfd-level-1', 'Data flow diagram, level 1',
                'The six processes, the stores each one writes, and the flows between them. A store sits beside '
                'the process that writes it; the next process reads it.', 900, 800)
    PX, PW, PH = 210, 200, 64
    procs = [
        ('p1', 70, 'Collect', 'a collector per source, responses stored verbatim'),
        ('p2', 180, 'Clean and load', 'HTML stripped, dates parsed, role family assigned'),
        ('p3', 300, 'Skills', 'the skill dictionary, word-boundary matching'),
        ('p4', 420, 'Quality gates', 'a failed check raises, so the run stops'),
        ('p5', 540, 'Marts', 'shares, gap index, family paths, daily snapshot'),
        ('p6', 660, 'Site and docs', 'the site, the data dictionary, the gate report'),
    ]
    for pid, y, label, sub in procs:
        d.node(pid, 'proc', PX, y, PW, PH, label, sub, fill=BG, stroke=BLUE, size=12.4, bold=True, colour=NAVY)
    d.node('jobs', 'entity', 14, 60, 142, 44, 'Job feeds', '', size=11.4, bold=True, colour=NAVY)
    d.node('cours', 'entity', 14, 112, 142, 44, 'Course catalogs', '', size=11.4, bold=True, colour=NAVY)
    d.node('reader', 'entity', 14, 660, 142, 50, 'Reader', 'GitHub Pages', size=11.4, bold=True, colour=NAVY)
    d.node('raw', 'store', 520, 75, 360, 46, 'raw.db', 'raw and pull_log: verbatim responses, never edited',
           size=11.6, bold=True, fill=MINT, stroke=TEAL)
    d.node('stg', 'store', 520, 175, 360, 70, 'staging and dimensions',
           'stg_job, stg_course, dim_skill, dim_source, dim_employment_type, dim_work_mode', size=11.6, bold=True, fill=MINT, stroke=TEAL)
    d.node('facts', 'store', 520, 300, 360, 56, 'facts and views',
           'fact_job_skill, fact_course_skill, fact_daily_snapshot, fact_family_path, and the v_ views',
           size=11.6, bold=True, fill=MINT, stroke=TEAL)
    d.node('gates', 'store', 14, 420, 142, 50, 'gate_results', 'each check, recorded', size=11.4, bold=True,
           fill=MINT, stroke=TEAL)
    d.node('marts', 'store', 520, 540, 360, 80, 'marts, history and exports',
           'mart_skill_gap, mart_family_*, mart_country_*, mart_job_mix, mart_source_*, data/history/skill_daily.csv, data/exports/',
           size=11.6, bold=True, fill=MINT, stroke=TEAL)
    d.node('stop', 'box', 14, 515, 142, 52, 'STOP', 'no commit, no deploy', size=11.4, bold=True,
           fill=ROSE, stroke=RED)
    d.node('note', 'note', 520, 650, 360, 56, 'Pages publishes site/. The PDFs in docs/pdf/ and the published '
           'CSVs in data/published/ are committed to the repo, not served.', size=9.8, fill=PEACH,
           stroke=ORANGE, dashed=True)
    d.edge('a1', 'jobs', 'p1', 'JSON', exit=(1, 0.5), entry=(0, 0.3), label_at=(183, 74))
    d.edge('a2', 'cours', 'p1', 'JSON', points=[(183, 134), (183, 112)], exit=(1, 0.5), entry=(0, 0.7),
           label_at=(183, 134))
    for sid, a, b in [('s1', 'p1', 'p2'), ('s2', 'p2', 'p3'), ('s3', 'p3', 'p4'),
                      ('s4', 'p4', 'p5'), ('s5', 'p5', 'p6')]:
        d.edge(sid, a, b, '', exit=(0.5, 1), entry=(0.5, 0), colour='#8b98ab', dashed=True)
    d.edge('b1', 'p1', 'raw', 'verbatim rows', exit=(1, 0.4), entry=(0, 0.5), label_at=(465, 88))
    d.edge('b2', 'raw', 'p2', 'raw rows', points=[(450, 121), (450, 212)], exit=(0, 0.6), entry=(1, 0.5),
           label_at=(450, 166))
    d.edge('b3', 'p2', 'stg', 'clean rows', exit=(1, 0.4), entry=(0, 0.4), label_at=(465, 188))
    d.edge('b4', 'stg', 'p3', 'staging rows', points=[(450, 245), (450, 332)], exit=(0, 0.7), entry=(1, 0.5),
           label_at=(450, 288))
    d.edge('b5', 'p3', 'facts', 'skill hits', exit=(1, 0.4), entry=(0, 0.4), label_at=(465, 318))
    d.edge('b6', 'facts', 'p4', 'to check', points=[(450, 340), (450, 452)], exit=(0, 0.7), entry=(1, 0.5),
           label_at=(450, 396))
    d.edge('b7', 'facts', 'marts', 'facts and views, re-read', points=[(700, 356), (700, 540)],
           exit=(0.5, 1), entry=(0.5, 0), label_at=(700, 448))
    d.edge('b8', 'p5', 'marts', 'marts, history', exit=(1, 0.4), entry=(0, 0.3), label_at=(465, 566))
    d.edge('b9', 'marts', 'p6', 'mart rows', points=[(450, 600), (450, 692)], exit=(0, 0.75), entry=(1, 0.5),
           label_at=(450, 646))
    d.edge('c1', 'p4', 'gates', 'results', exit=(0, 0.4), entry=(1, 0.4), colour=TEAL, label_at=(183, 440))
    d.edge('c2', 'p4', 'stop', 'gate fails', points=[(178, 470), (178, 528)], exit=(0, 0.75),
           entry=(1, 0.25), colour=RED, label_at=(178, 500))
    d.edge('c3', 'p6', 'reader', 'pages', exit=(0, 0.5), entry=(1, 0.5), label_at=(183, 686))
    d.legend(('proc', 'process'), ('store', 'data store'), ('entity', 'external entity'),
             ('flow', 'data flow'), ('seq', 'stage order'), ('stop', 'stop path'))
    return d


def erd():
    d = Diagram('03-erd', 'Entity relationship diagram',
                'Every table in sql/schema and sql/marts. Keys only; the rest of the columns are in the data '
                'dictionary. A crow\'s foot is the many end, a bar the one end.', 900, 1020)
    cols = {
        'a': (14, 250), 'b': (310, 270), 'c': (620, 266),
    }
    TABLES = [
        ('a', 80, 'raw', 'verbatim responses', [('PK', 'source, page_key, run_date', ''), ('', 'body', 'JSON'),
                                                ('', 'fetched_at', 'UTC')]),
        ('a', 170, 'pull_log', 'a row per source per run', [('PK', 'id', ''), ('', 'source, run_date', ''),
                                                              ('', 'requests, records, status', '')]),
        ('a', 259, 'dim_source', 'every source and its terms', [('PK', 'source', ''), ('', 'kind, source_name', ''),
                                                           ('', 'license_terms, access', '')]),
        ('a', 349, 'dim_skill', 'the skill dictionary', [('PK', 'skill_id', ''), ('', 'skill, family', ''),
                                               ('', 'is_soft_skill, origin', '')]),
        ('b', 80, 'stg_job', 'a row per posting', [('PK', 'job_key', ''), ('FK', 'source', 'dim_source'),
                                                   ('FK', 'country_iso2', 'dim_country'),
                                                   ('', 'dedup_key, is_duplicate', ''),
                                                   ('', 'employment_type_std, work_mode', 'closed sets'),
                                                   ('', 'source_name, source_url', 'required')]),
        ('b', 215, 'stg_course', 'a row per course', [('PK', 'course_key', ''), ('FK', 'source', 'dim_source'),
                                                      ('', 'source_name, source_url', 'required')]),
        ('b', 304, 'fact_job_skill', 'bridge', [('PK', 'job_key', ''), ('PK', 'skill_id', ''),
                                                ('FK', 'job_key', 'stg_job'), ('FK', 'skill_id', 'dim_skill')]),
        ('b', 408, 'fact_course_skill', 'bridge', [('PK', 'course_key', ''), ('PK', 'skill_id', ''),
                                                   ('FK', 'course_key', 'stg_course'), ('FK', 'skill_id', 'dim_skill')]),
        ('b', 512, 'fact_daily_snapshot', 'a row per day', [('PK', 'run_date', ''), ('PK', 'entity, entity_key', ''),
                                                              ('', 'source', '')]),
        ('b', 602, 'fact_family_path', 'path per family', [('', 'role_family, step', ''), ('', 'course_key', ''),
                                                           ('', 'new_skills, covered_after', '')]),
        ('b', 695, 'job_country', 'bridge: a posting and each country', [('PK', 'job_key, country_iso2', ''),
                                                ('FK', 'job_key', 'stg_job'), ('FK', 'country_iso2', 'dim_country'),
                                                ('', 'relation, n_countries', 'named, place, listed')]),
        ('a', 600, 'dim_country', 'country, continent, region', [('PK', 'country_iso2', ''),
                                                ('', 'country, continent', ''), ('', 'un_region, region_group', '')]),
        ('a', 705, 'dim_employment_type', 'closed set', [('PK', 'employment_type_std', ''), ('', 'label, sort_order', '')]),
        ('a', 800, 'dim_work_mode', 'closed set', [('PK', 'work_mode', ''), ('', 'label, sort_order', '')]),
        ('c', 80, 'v_job_current', 'view over stg_job', [('PK', 'job_key', ''), ('', 'duplicates removed', 'filter')]),
        ('c', 155, 'v_job_skill', 'view over fact_job_skill and dim_skill', [('', 'job_key, skill_id', ''),
                                                                            ('', 'role_family, skill', ''),
                                                                            ('', 'skill_family, is_soft_skill', '')]),
        ('c', 245, 'v_course_skill', 'view over fact_course_skill and dim_skill', [('', 'course_key, skill_id', ''),
                                                                                   ('', 'skill, skill_family', ''),
                                                                                   ('', 'is_soft_skill', '')]),
        ('c', 334, 'mart_skill_gap', 'demand vs supply', [('', 'skill_id, skill, family', ''),
                                                          ('', 'demand_share, supply_share', ''),
                                                          ('', 'gap_index', '')]),
        ('c', 424, 'mart_family_summary', 'postings per family', [('', 'role_family', ''), ('', 'jobs_all_sources, jobs_unfiltered_feed', ''),
                                                                  ('', 'share_of_unfiltered_feed', 'unfiltered')]),
        ('c', 513, 'mart_family_skill_gap', 'family x skill', [('', 'role_family, skill', ''),
                                                               ('', 'demand_share, supply_share', ''),
                                                               ('', 'gap_index, thin_coverage', '')]),
        ('c', 603, 'mart_country_*', 'summary, skill gap, coverage, reach', [('', 'country_iso2, continent', ''),
                                                           ('', 'single_jobs, listed_country_mentions', 'reach'),
                                                           ('', 'excluded share, method', 'coverage')]),
        ('c', 698, 'mart_job_mix, mart_source_*', 'sample composition', [('', 'source, source_kind', ''),
                                                           ('', 'employment_type_std, work_mode', ''),
                                                           ('', 'region_group, role_family', '')]),
        ('c', 793, 'gate_results', 'written by the gates notebook', [('', 'run_date, gate, scope', ''), ('', 'passed, detail', '')]),
        ('c', 868, 'pipeline_run', 'written by the load notebook', [('', 'run_date, source', ''), ('', 'status, records', '')]),
    ]
    geo = {}
    for col, y, name, sub, rows in TABLES:
        x, w = cols[col]
        h = 40 + 14.5 * len(rows)
        d.node(name, 'table', x, y, w, h, name, sub, rows=rows, fill=WHITE, stroke=NAVY, size=10.6, colour=NAVY)
        geo[name] = (x, y, w, h)
    def right(n, fy):
        x, y, w, h = geo[n]
        return (x + w, y + h * fy)
    # dim_source feeds both staging tables, through one fork in the gap
    d.edge('r1', 'dim_source', 'stg_job', points=[(280, 297), (280, 124)], exit=(1, 0.49), entry=(0, 0.39),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r2', 'dim_source', 'stg_course', points=[(280, 297), (280, 252)], exit=(1, 0.49), entry=(0, 0.45),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r3', 'dim_skill', 'fact_job_skill', points=[(296, 387), (296, 334)], exit=(1, 0.49), entry=(0, 0.34),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r4', 'dim_skill', 'fact_course_skill', points=[(288, 404), (288, 438)], exit=(1, 0.72), entry=(0, 0.34),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r5', 'stg_job', 'fact_job_skill', points=[(594, 165), (594, 340)], exit=(1, 0.76), entry=(1, 0.44),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r6', 'stg_course', 'fact_course_skill', points=[(606, 267), (606, 450)], exit=(1, 0.63), entry=(1, 0.5),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r7', 'dim_country', 'job_country', points=[(290, 645), (290, 740)], exit=(1, 0.5), entry=(0, 0.5),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.edge('r8', 'stg_job', 'job_country', points=[(304, 175), (304, 765)], exit=(0, 0.8), entry=(0, 0.8),
           kind='erd', colour=PURPLE, start_arrow='one', arrow='many', ends=('', 'n'))
    d.node('note', 'note', 14, 445, 250, 62, 'Every stg_ and fact_ row keeps source_name and source_url: the run fails otherwise.', size=9.4, fill=PEACH, stroke=ORANGE, dashed=True)
    d.node('note2', 'note', 14, 520, 250, 62, 'Views and marts are rebuilt on every run; their inputs are named '
           'in each row above.', size=9.4, fill=SOFT, stroke=LINE, dashed=True)
    d.legend(('table', 'table, PK and FK marked'), ('erd', 'one to many'), ('note', 'a rule worth remembering'))
    return d


def activity():
    d = Diagram('04-activity', 'Activity diagram: one daily run',
                'What happens from the trigger to the published site and the message that says how it went, '
                'including the same-day guard, the gate decision and the stop path.', 900, 1080)
    d.node('start', 'start', 440, 70, 20, 20)
    d.node('a1', 'proc', 300, 115, 300, 44, 'Trigger: the schedule, a fallback schedule, a manual run or n8n',
           fill=BG, stroke=BLUE, size=11)
    d.node('d1', 'dec', 330, 185, 240, 84, 'Already refreshed today?', fill=PEACH, stroke=ORANGE, size=11.2,
           bold=True)
    d.node('a2', 'box', 640, 200, 240, 54, 'Log skipped and exit cleanly', 'the guard in pipeline/ops/run.py',
           fill=MINT, stroke=TEAL, size=11, bold=True, colour=NAVY)
    d.node('end1', 'end', 750, 288, 20, 20)
    d.node('a3', 'proc', 300, 300, 300, 44, 'Check out the repo, install requirements.txt', fill=BG, stroke=BLUE,
           size=11)
    d.node('a4', 'proc', 300, 370, 300, 60, 'Run the notebooks',
           'collect, clean and load, skills, gates, marts, site', fill=BG, stroke=BLUE, size=11.4, bold=True,
           colour=NAVY)
    d.node('a5', 'proc', 300, 456, 300, 44, 'Run the tests', 'tests/test_pipeline.py', fill=BG, stroke=BLUE, size=11)
    d.node('a6', 'proc', 300, 526, 300, 44, 'Build the document PDFs', 'pipeline/docs/build_docs.py', fill=BG, stroke=BLUE,
           size=11)
    d.node('d2', 'dec', 330, 596, 240, 84, 'Gates and tests pass?', fill=PEACH, stroke=ORANGE, size=11.2, bold=True)
    d.node('stop', 'box', 40, 610, 240, 64, 'STOP', 'a failed gate or test raises: nothing is committed, nothing is deployed',
           size=11.4, bold=True, fill=ROSE, stroke=RED)
    d.node('a7', 'proc', 300, 710, 300, 56, 'Commit site, notebooks, docs, exports and history',
           'only when git diff shows a change', fill=BG, stroke=BLUE, size=11)
    d.node('a8', 'proc', 300, 792, 300, 44, 'Push to main', fill=BG, stroke=BLUE, size=11)
    d.node('a9', 'proc', 300, 862, 300, 44, 'pages.yml builds site/ and deploys it to Pages', fill=MINT,
           stroke=TEAL, size=11)
    d.node('a10', 'proc', 300, 916, 300, 62, 'Notify n8n: one message to the phone',
           'the notify job, whatever the result', fill=BG, stroke=BLUE, size=11.2)
    d.node('end2', 'end', 440, 986, 20, 20)
    d.node('note', 'note', 640, 690, 240, 86, 'FORCE_REFRESH overrides the guard for a deliberate second run on the same day.', size=9.6, fill=PEACH, stroke=ORANGE, dashed=True)
    d.edge('t1', 'start', 'a1', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t2', 'a1', 'd1', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t3', 'd1', 'a2', 'yes', exit=(1, 0.5), entry=(0, 0.5), colour=TEAL, label_at=(605, 219))
    d.edge('t4', 'a2', 'end1', exit=(0.5, 1), entry=(0.5, 0), colour=TEAL)
    d.edge('t5', 'd1', 'a3', 'no', exit=(0.5, 1), entry=(0.5, 0), label_at=(462, 292))
    d.edge('t6', 'a3', 'a4', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t7', 'a4', 'a5', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t8', 'a5', 'a6', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t9', 'a6', 'd2', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t10', 'd2', 'stop', 'no', exit=(0, 0.5), entry=(1, 0.44), colour=RED, label_at=(312, 628))
    d.edge('t11', 'd2', 'a7', 'yes', exit=(0.5, 1), entry=(0.5, 0), colour=TEAL, label_at=(462, 692))
    d.edge('t12', 'a7', 'a8', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t13', 'a8', 'a9', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t14', 'a9', 'a10', exit=(0.5, 1), entry=(0.5, 0))
    d.edge('t15', 'a10', 'end2', exit=(0.5, 1), entry=(0.5, 0))
    d.legend(('start', 'start'), ('proc', 'step'), ('dec', 'decision'), ('stop', 'stop path'),
             ('end', 'end'), ('flow', 'control flow'))
    return d


def sequence():
    d = Diagram('05-sequence', 'Sequence diagram: one automated run, end to end',
                'The scheduler, GitHub Actions, the runner, the warehouse and the deploy, in order. A solid arrow '
                'is a call, a dashed arrow is a reply.', 900, 690)
    names = [('sch', 90, 'Scheduler', 'cron or n8n'), ('act', 270, 'GitHub Actions', 'daily.yml'),
             ('run', 450, 'Runner', 'run.py, notebooks'), ('wh', 630, 'Warehouse', 'SQL Server, history'),
             ('gh', 810, 'Repository', 'main, then Pages')]
    TOP, BOT = 110, 560
    for nid, cx, label, sub in names:
        d.node(nid, 'life', cx - 70, TOP, 140, BOT - TOP, label, sub, fill=BG, stroke=NAVY, size=10.8, colour=NAVY)
    def fy(y):
        return round((y - TOP) / (BOT - TOP), 4)
    msgs = [
        ('m1', 'sch', 'act', 180, 'the schedule, or a dispatch', False, 180, 173),
        ('m2', 'act', 'run', 220, 'checkout, install, run.py', False, 360, 213),
        ('m3', 'run', 'wh', 258, 'write raw, staging, facts, gates, marts', False, 540, 251),
        ('m4', 'act', 'run', 360, 'tests, then the document PDFs', False, 360, 353),
        ('m5', 'act', 'gh', 412, 'commit and push to main', False, 540, 405),
        ('m6', 'act', 'gh', 458, 'call pages.yml: build and deploy', False, 540, 451),
        ('m7', 'gh', 'act', 505, 'page_url', True, 540, 498),
        ('m8', 'act', 'sch', 545, 'the run result, to n8n\'s webhook', False, 180, 538),
    ]
    for mid, a, b, y, label, dashed, lx, ly in msgs:
        d.edge(mid, a, b, label, exit=(0.5, fy(y)), entry=(0.5, fy(y)), colour=BLUE if not dashed else MUTE,
               dashed=dashed, arrow='block', label_at=(lx, ly))
    d.edge('m4b', 'run', 'run', 'a failed gate raises', exit=(0.5, fy(300)), entry=(0.5, fy(322)),
           points=[(500, 300), (500, 322)], colour=ORANGE, arrow='block', label_at=(560, 296), floating=True)
    d.node('note', 'note', 20, 532, 430, 42, 'The same-day guard runs before the notebooks: if today already has rows, the run '
           'exits cleanly and nothing below happens.', size=9.2, fill=PEACH, stroke=ORANGE, dashed=True)
    d.legend(('msg', 'a call'), ('reply', 'a reply'), ('actor', 'a participant'))
    return d


def usecase():
    d = Diagram('06-use-case', 'Use case diagram',
                'What the two people who touch the project can do with it, and what the scheduler does without '
                'anyone at the keyboard.', 900, 640)
    d.node('sys', 'lane', 190, 80, 520, 470, 'Skills gap: courses vs jobs', fill=SOFT, stroke=LINE, size=9,
           colour=MUTE, align='left', valign='top', dashed=True, rx=4)
    d.node('reader', 'actor', 40, 250, 90, 52, 'Reader')
    d.node('maint', 'actor', 760, 250, 90, 52, 'Maintainer')
    d.node('sched', 'actor', 40, 450, 90, 50, 'Scheduler')
    left = [('u1', 120, 'Read the market overview'), ('u2', 185, 'Compare role families'),
            ('u3', 250, 'See skill demand and pay'), ('u4', 315, 'See course supply'),
            ('u5', 380, 'Read the gap analysis')]
    right = [('u6', 120, 'See a coverage path'), ('u7', 185, 'Watch the trend'),
             ('u8', 250, 'Check the data health'), ('u9', 315, 'Review the quality gates'),
             ('u10', 380, 'Edit the skill dictionary, the sources and the code')]
    for uid, y, label in left:
        d.node(uid, 'uc', 215, y, 210, 52, label, fill=MINT, stroke=TEAL, size=10.2, colour=NAVY)
    for uid, y, label in right:
        d.node(uid, 'uc', 475, y, 210, 52, label, fill=LILAC, stroke=PURPLE, size=10.2, colour=NAVY)
    d.node('u11', 'uc', 345, 465, 210, 52, 'Run the daily refresh', fill=PEACH, stroke=ORANGE, size=10.2,
           colour=NAVY)
    for uid, y, label in left:
        d.edge('e_' + uid, 'reader', uid, '', exit=(1, 0.5), entry=(0, 0.5), colour=MUTE, arrow='none', lw=1.1)
    for uid, y, label in right:
        d.edge('e_' + uid, 'maint', uid, '', exit=(0, 0.5), entry=(1, 0.5), colour=MUTE, arrow='none', lw=1.1)
    d.edge('e_sched', 'sched', 'u11', 'the schedule, or n8n', exit=(1, 0.5), entry=(0, 0.5), colour=MUTE,
           arrow='none', lw=1.1, label_at=(240, 470))
    d.legend(('actor', 'actor'), ('uc', 'use case'), ('lane', 'the system'))
    return d


def deployment():
    d = Diagram('07-deployment', 'Deployment diagram',
                'What runs where: GitHub holds the code and the site, a fresh runner does the work, n8n is the '
                'outside trigger, and the reader only sees Pages.', 900, 620)
    d.node('api', 'box', 20, 80, 250, 96, 'Public sources',
           'job APIs and course catalogs over HTTPS; some probed and blocked', fill=BG, stroke=BLUE,
           size=11.4, bold=True, colour=NAVY)
    d.node('n8n', 'box', 630, 80, 250, 96, 'n8n Cloud',
           'the manual run button, and the webhook that receives the run result',
           fill=BG, stroke=BLUE, size=11.4, bold=True, colour=NAVY)
    d.node('gh', 'lane', 20, 210, 540, 310, 'GitHub', fill=SOFT, stroke=LINE, size=9.4, colour=MUTE,
           align='left', valign='top', dashed=True, rx=4)
    d.node('repo', 'box', 40, 250, 240, 110, 'Repository, main branch',
           'pipeline/, notebooks/, sql/, site/, docs/, data/history', fill=WHITE, stroke=NAVY, size=11.2,
           bold=True, colour=NAVY)
    d.node('pages', 'box', 320, 250, 220, 110, 'GitHub Pages', 'serves site/ at the project URL',
           fill=MINT, stroke=TEAL, size=11.2, bold=True, colour=NAVY)
    d.node('runner', 'box', 40, 400, 500, 100, 'Actions runner, ubuntu-latest',
           'python, run.py, the notebooks, the tests, weasyprint', fill=WHITE,
           stroke=NAVY, size=11.2, bold=True, colour=NAVY)
    d.node('reader', 'box', 630, 430, 250, 80, 'Reader', 'a browser on any device', fill=BG, stroke=BLUE,
           size=11.2, bold=True, colour=NAVY)
    d.edge('d1', 'api', 'runner', 'HTTPS GET, JSON', points=[(145, 176), (145, 190), (565, 190), (565, 450)],
           exit=(0.5, 1), entry=(1, 0.5), colour=BLUE, label_at=(360, 184))
    d.edge('d2', 'n8n', 'runner', 'repository_dispatch', points=[(755, 176), (755, 205), (615, 205), (615, 490)],
           exit=(0.5, 1), entry=(1, 0.9), colour=BLUE, label_at=(690, 198))
    d.edge('d3', 'runner', 'repo', 'checkout, then commit and push', exit=(0.38, 0), entry=(0.79, 1),
           label_at=(165, 380))
    d.edge('d4', 'runner', 'pages', 'upload the site artifact', exit=(0.8, 0), entry=(0.55, 1), label_at=(440, 380))
    d.edge('d6', 'runner', 'n8n', 'the run result, by webhook',
           points=[(540, 470), (575, 470), (575, 140), (628, 140)],
           exit=(1, 0.7), entry=(0, 0.62), colour=TEAL, label_at=(430, 148))
    d.edge('d5', 'pages', 'reader', 'HTTPS', points=[(540, 330), (590, 330), (590, 470)],
           exit=(1, 0.72), entry=(0, 0.5), colour=BLUE, label_at=(604, 323))
    d.legend(('box', 'a machine or a service'), ('lane', 'the account that holds it'),
             ('flow', 'a call or a push'))
    return d


DIAGRAMS = [context, dfd1, erd, activity, sequence, usecase, deployment]


CHROME = next((c for c in ('google-chrome', 'chromium', 'chromium-browser') if shutil.which(c)), None)


def write_png(d):
    """Render the draw.io-skin SVG to PNG with headless Chrome: the file a reader opens first."""
    if not CHROME:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / (d.key + '.svg')
        SKIN['drawio'] = True
        try:
            svg.write_text(render_svg(d), encoding='utf-8')
        finally:
            SKIN['drawio'] = False
        png = OUT / (d.key + '.png')
        subprocess.run([CHROME, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
                        '--force-device-scale-factor=2', f'--window-size={d.w},{d.h}',
                        f'--screenshot={png}', str(svg)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pass  # the bootstrap above puts every pipeline folder on the path
        import check_diagram as _C              # the stamp lives with the checks, so writer and reader cannot drift
        # The PNG is drawn in draw.io's own skin, so its bytes are not the SVG's; the stamp names the diagram instead,
        # by the hash of the .svg that is committed beside it, which is what check_assets.py compares against.
        _C.stamp(png, render_svg(d).encode())
        return png


def build(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for fn in DIAGRAMS:
        d = fn()
        if only and d.key not in only:
            continue
        dp, sp = OUT / (d.key + '.drawio'), OUT / (d.key + '.svg')
        dp.write_text(render_drawio(d), encoding='utf-8')
        sp.write_text(render_svg(d), encoding='utf-8')
        png = write_png(d)
        written.append((dp, sp, png))
    return written


def check():
    """Parse every .drawio and prove it is a well-formed mxGraphModel: unique ids, real parents, real ends."""
    import xml.etree.ElementTree as ET
    problems, checked = [], 0
    for fn in DIAGRAMS:
        key = fn().key
        path = OUT / (key + '.drawio')
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as err:
            problems.append(f'{key}: not well-formed XML: {err}')
            continue
        if root.tag != 'mxfile':
            problems.append(f'{key}: root is {root.tag}, not mxfile')
        diagrams = root.findall('diagram')
        if len(diagrams) != 1:
            problems.append(f'{key}: {len(diagrams)} diagram elements, expected 1')
        model = root.find('diagram/mxGraphModel')
        if model is None:
            problems.append(f'{key}: no mxGraphModel')
            continue
        cells = model.findall('root/mxCell')
        ids = [c.get('id') for c in cells]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            problems.append(f'{key}: duplicate ids {dupes}')
        if '0' not in ids or '1' not in ids:
            problems.append(f'{key}: missing the base cells 0 and 1')
        known = set(ids)
        vertices = set()
        for c in cells:
            cid, parent = c.get('id'), c.get('parent')
            if cid != '0' and parent not in known:
                problems.append(f'{key}: cell {cid} has unknown parent {parent}')
            if c.get('vertex') == '1':
                vertices.add(cid)
                g = c.find('mxGeometry')
                if g is None:
                    problems.append(f'{key}: vertex {cid} has no geometry')
                else:
                    for attr in ('x', 'y', 'width', 'height'):
                        try:
                            float(g.get(attr))
                        except (TypeError, ValueError):
                            problems.append(f'{key}: vertex {cid} has no numeric {attr}')
            if c.get('edge') == '1':
                src, dst = c.get('source'), c.get('target')
                if src is not None and src not in vertices:
                    problems.append(f'{key}: edge {cid} starts at unknown vertex {src}')
                if dst is not None and dst not in vertices:
                    problems.append(f'{key}: edge {cid} ends at unknown vertex {dst}')
                if src is None and dst is None and c.find('mxGeometry/mxPoint') is None:
                    problems.append(f'{key}: edge {cid} is floating with no points')
        svg = OUT / (key + '.svg')
        if not svg.exists() or '<svg' not in svg.read_text(encoding='utf-8'):
            problems.append(f'{key}: no SVG next to the .drawio')
        checked += 1
    print(f'{checked} diagrams checked: {sum(len(ET.parse(OUT / (fn().key + ".drawio")).getroot().findall(".//mxCell")) for fn in DIAGRAMS)} cells')
    if problems:
        print('\n'.join(problems))
        return 1
    print('every .drawio is a well-formed mxGraphModel: unique ids, known parents, real ends, an SVG beside it')
    return 0


def main(argv):
    if '--check' in argv:
        sys.exit(check())
    if '--list' in argv:
        for fn in DIAGRAMS:
            print(f'docs/analysis-design/diagrams/{fn().key}.drawio  and  .svg')
        return
    only = [a for a in argv if not a.startswith('-')]
    rel = lambda p: p.relative_to(ROOT) if p.is_relative_to(ROOT) else p   # a check renders into a temp directory
    for dp, sp, png in build(only or None):
        print(f'{rel(dp)}  {dp.stat().st_size // 1024} KB')
        print(f'{rel(sp)}  {sp.stat().st_size // 1024} KB')
        if png:
            print(f'{rel(png)}  {png.stat().st_size // 1024} KB')
        else:
            print('no headless browser found: PNG not written (the .drawio and .svg are)')


if __name__ == '__main__':
    main(sys.argv[1:])
