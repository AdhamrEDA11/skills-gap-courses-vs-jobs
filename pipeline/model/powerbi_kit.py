"""Design kit for the eight Power BI page designs.

Every page is drawn as one 1600 x 900 SVG: a header band with the page tabs, a slicer strip,
the visual cards on a grid, an insight band and a source footer. The kit only draws; each page
function in build_powerbi.py supplies the rows and the values.

Type scale (px at 1600 x 900): page title 22, page subtitle 11.5, card title 11.5 (uppercase,
letterspaced), card note 10.5, axis and table text 10.5-11, KPI value 30, insight 13.5.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import html, math

NAVY = '#0b2340'
NAVY2 = '#14355f'
ACCENT = '#1f6fd1'
TEAL = '#12a38f'
AMBER = '#c97a10'
PURPLE = '#7b4fc9'
RED = '#bf3b2f'
INK = '#14243b'
MUTE = '#5b6b82'
FAINT = '#8b9ab0'
LINE = '#d7e1ee'
SOFT = '#f3f7fc'
WHITE = '#ffffff'
PALE = '#eaf1fa'
LIGHT_SERIES = '#9db4cf'

SERIES = [ACCENT, TEAL, AMBER, PURPLE, '#4a7fb5', LIGHT_SERIES]
W, H = 1600, 900
FONT = 'DejaVu Sans'


def esc(s):
    return html.escape(str(s))


def cw(size):
    """Rough advance width of DejaVu Sans at `size`."""
    return size * 0.553


def fit(text, px, size):
    """Trim text to fit px, with an ellipsis."""
    text = str(text)
    n = max(3, int(px / cw(size)))
    return text if len(text) <= n else text[:n - 1].rstrip(' ,;&/') + '…'


def t(x, y, s, size=11, fill=INK, weight='normal', anchor='start', spacing=0, opacity=1):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{spacing}" '
            f'opacity="{opacity}">{esc(s)}</text>')


def rect(x, y, w, h, fill=WHITE, stroke=None, rx=0, opacity=1, sw=1):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" opacity="{opacity}"{st}/>'


def line(x1, y1, x2, y2, stroke=LINE, sw=1, dash=None, opacity=1):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{sw}"{d} opacity="{opacity}"/>')


def circle(cx, cy, r, fill, stroke=None, sw=1, opacity=1):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" opacity="{opacity}"{st}/>'


def path(d, fill='none', stroke=None, sw=1.6, dash=None, opacity=1):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    da = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<path d="{d}" fill="{fill}"{st}{da} opacity="{opacity}"/>'


# ---- page chrome -----------------------------------------------------------
TABS = ['Overview', 'Role families', 'Skills & pay', 'Course supply', 'Skill gaps', 'Paths', 'Trends', 'Geography']


def header(title, subtitle, page_no):
    s = [rect(0, 0, W, 82, NAVY), rect(0, 0, W, 4, ACCENT)]
    s.append(t(28, 33, 'SKILLS GAP  ·  COURSES VS JOBS', 10.5, '#7fc4f2', 'bold', spacing=1.6))
    s.append(t(28, 56, title, 22, WHITE, 'bold'))
    s.append(t(28, 73, subtitle, 11, '#9dc4ee'))
    # page tabs, right aligned
    labels = [f'{i}  {lab}' for i, lab in enumerate(TABS, 1)]
    widths = [cw(10.5) * len(l) + 22 for l in labels]
    total = sum(widths) + 8 * (len(labels) - 1)
    x = W - 28 - total
    for i, (lab, w) in enumerate(zip(labels, widths), 1):
        active = i == page_no
        if active:
            s.append(rect(x, 40, w, 25, '#2a5b96', rx=12.5))
        s.append(t(x + w / 2, 56.5, lab, 10.5, WHITE if active else '#9dc4ee',
                   'bold' if active else 'normal', 'middle'))
        x += w + 8
    s.append(t(W - 28, 24, 'Design reference', 10, '#5f83ae', 'bold', anchor='end', spacing=1.2))
    return ''.join(s)


def slicers(chips):
    s = [rect(0, 82, W, 44, '#f7fafd'), line(0, 126, W, 126)]
    x = 28
    for lab in chips:
        w = cw(10.5) * len(lab) + 48
        s.append(rect(x, 93, w, 23, WHITE, LINE, rx=11.5))
        s.append(t(x + 13, 108.5, lab, 10.5, NAVY2, 'bold'))
        s.append(path(f'M{x + w - 20} 102 l5 6 l5 -6', stroke=MUTE, sw=1.4))
        x += w + 9
    s.append(t(x + 6, 108.5, 'synced across all eight pages', 10.5, FAINT))
    s.append(rect(W - 176, 93, 148, 23, PALE, rx=11.5))
    s.append(t(W - 102, 108.5, 'reset filters', 10.5, ACCENT, 'bold', 'middle'))
    return ''.join(s)


def footer(sources, vintage=None):
    s = [line(0, 866, W, 866)]
    s.append(t(28, 884, 'SOURCE CREDIT', 9, FAINT, 'bold', spacing=1.4))
    s.append(t(146, 884, '  ·  '.join(sources), 9.5, MUTE))
    if vintage:
        # Drawn into the image itself, not into the caption: these pages are computed from the published set the Power BI
        # model reads, and that set is written after the documents are built, so on a run the images are the last
        # published day while the guide's prose is the run's. On 14 December 2026 the guide's page 1 image said 23,026
        # postings and its page 3 text said 23,039, with nothing on the image to tell a reader which day it was.
        s.append(t(W - 28, 852, f'DESIGN REFERENCE · {vintage}', 9.5, FAINT, anchor='end'))
    s.append(t(W - 28, 884, 'Mentions, not depth. Pay stays in its own currency, never converted.', 9.5, FAINT, anchor='end'))
    return ''.join(s)


def insight(y, label, head, body, accent=ACCENT):
    h = 58
    s = [rect(28, y, W - 56, h, NAVY, rx=8), rect(28, y, 5, h, accent, rx=2.5)]
    s.append(t(46, y + 20, label.upper(), 9.5, '#7fc4f2', 'bold', spacing=1.4))
    s.append(t(46, y + 42, head, 13.5, WHITE, 'bold'))
    s.append(t(700, y + 42, body, 11.5, '#b7cfe9'))
    return ''.join(s)


# ---- card ------------------------------------------------------------------
def card(x, y, w, h, title, note=None, accent=None):
    s = [rect(x, y, w, h, WHITE, LINE, rx=8)]
    if accent:
        s.append(rect(x, y, w, 3.5, accent, rx=2))
    s.append(t(x + 16, y + 24, title.upper(), 11, NAVY, 'bold', spacing=0.8))
    if note:
        s.append(t(x + 16, y + 39, fit(note, w - 32, 10.5), 10.5, FAINT))
    return ''.join(s)


def kpi(x, y, w, h, label, value, note=None, accent=ACCENT, tag=None):
    s = [rect(x, y, w, h, WHITE, LINE, rx=8), rect(x, y, w, 4, accent, rx=2)]
    s.append(t(x + 15, y + 26, label.upper(), 9.5, MUTE, 'bold', spacing=0.7))
    v = str(value)
    vs = 30 if len(v) <= 7 else (25 if len(v) <= 10 else 21)
    s.append(t(x + 15, y + 61, v, vs, NAVY, 'bold'))
    if tag:
        tw = cw(9.5) * len(tag) + 20
        s.append(rect(x + w - tw - 14, y + 13, tw, 19, PALE, rx=9.5))
        s.append(t(x + w - tw / 2 - 14, y + 26.5, tag, 9.5, ACCENT, 'bold', 'middle'))
    if note:
        s.append(t(x + 15, y + h - 11, fit(note, w - 30, 10.5), 10.5, FAINT))
    return ''.join(s)


# ---- charts ---------------------------------------------------------------
def hbar(x, y, w, h, rows, title, note=None, fmt='{v:,}', color=ACCENT, value_pad=62,
         label_w=200, bar_max=None, sub_fmt=None, fs=10.5, gap=7, spread=True):
    """rows: [(label, value[, sub])]"""
    s = [card(x, y, w, h, title, note)]
    top = y + (62 if note else 48)
    bottom = y + h - 14
    n = max(1, len(rows))
    if spread and n > 1:
        bh = min(22, (bottom - top) / n - 5)
        gap = max(3, (bottom - top - n * bh) / (n - 1))
    else:
        bh = min(24, (bottom - top - gap * (n - 1)) / n)
    mx = bar_max or max(r[1] for r in rows) or 1
    avail = w - label_w - value_pad - 26
    for i, r in enumerate(rows):
        lab, v = r[0], r[1]
        by = top + i * (bh + gap)
        s.append(t(x + 16, by + bh * 0.7 + 3, fit(lab, label_w - 24, fs), fs, INK))
        bw = max(2, avail * v / mx)
        s.append(rect(x + label_w, by, bw, bh, color, rx=2))
        s.append(t(x + label_w + bw + 8, by + bh * 0.7 + 3, fmt.format(v=v), 10.5, NAVY, 'bold'))
        if sub_fmt and len(r) > 2:
            s.append(t(x + w - 16, by + bh * 0.7 + 3, sub_fmt.format(v=r[2]), 10, FAINT, anchor='end'))
    return ''.join(s)


def bullet(x, y, w, h, rows, title, note=None, maxv=None, lab_w=170, colors=(ACCENT, TEAL),
           fmt='{v:.1f}%'):
    """Demand bar with a supply marker: rows [(label, demand, supply)]"""
    s = [card(x, y, w, h, title, note)]
    top = y + (64 if note else 50)
    bottom = y + h - 38
    n = len(rows)
    gap = 8
    bh = min(15, (bottom - top - gap * (n - 1)) / n)
    mx = maxv or max(max(r[1], r[2]) for r in rows) * 1.1
    avail = w - lab_w - 86
    for i, (lab, d, sp) in enumerate(rows):
        by = top + i * (bh + gap)
        s.append(t(x + 16, by + bh * 0.8, fit(lab, lab_w - 24, 10.5), 10.5, INK))
        s.append(rect(x + lab_w, by, max(2, avail * d / mx), bh, colors[0], rx=2))
        sx = x + lab_w + avail * sp / mx
        s.append(circle(sx, by + bh / 2, 4.2, WHITE, colors[1], 2.2))
        s.append(t(x + w - 14, by + bh * 0.8, fmt.format(v=d), 10, NAVY, 'bold', 'end'))
    ly = y + h - 14
    s.append(rect(x + lab_w, ly - 7, 12, 7, colors[0], rx=1.5))
    s.append(t(x + lab_w + 17, ly, 'share of postings', 9.5, MUTE))
    s.append(circle(x + lab_w + 124, ly - 3.5, 4, WHITE, colors[1], 2))
    s.append(t(x + lab_w + 133, ly, 'share of courses', 9.5, MUTE))
    return ''.join(s)


def stacked100(x, y, w, h, rows, series, matrix, title, note=None, row_label_w=170):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 52)
    n = max(1, len(rows))
    bh = min(22, (y + h - 40 - top) / n - 7)
    avail = w - row_label_w - 30
    for i, lab in enumerate(rows):
        by = top + i * (bh + 7)
        s.append(t(x + 16, by + bh * 0.72, lab, 10.5, INK))
        left = x + row_label_w
        for j, val in enumerate(matrix[i]):
            seg = avail * val / 100
            if seg <= 0.4:
                continue
            s.append(rect(left, by, seg, bh, SERIES[j % len(SERIES)], rx=1.5))
            if seg > 36:
                dark = SERIES[j % len(SERIES)] in (LIGHT_SERIES,)
                s.append(t(left + seg / 2, by + bh * 0.72, f'{val:.0f}%', 9.5,
                           NAVY if dark else WHITE, 'bold', 'middle'))
            left += seg
    lx = x + row_label_w
    ly = y + h - 12
    for j, name in enumerate(series):
        s.append(rect(lx, ly - 8, 10, 8, SERIES[j % len(SERIES)], rx=1.5))
        s.append(t(lx + 14, ly, name, 9.5, MUTE))
        lx += 20 + cw(9.5) * len(name) + 12
    return ''.join(s)


def vbar(x, y, w, h, rows, title, note=None, color=ACCENT, fmt='{v:,}', unit='', fs=9.5, label_every=1, label_ends=True):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 52)
    base = y + h - 34
    n = len(rows)
    mx = max(r[1] for r in rows) or 1
    slot = (w - 36) / n
    bw = min(48, slot * 0.6)
    for i, (lab, v) in enumerate(rows):
        bh = max(2, (base - top) * v / mx)
        bx = x + 18 + i * slot + (slot - bw) / 2
        s.append(rect(bx, base - bh, bw, bh, color, rx=3))
        # A label on every bar collides once the series is longer than about eight: eleven labels of five and six digits
        # printed on top of each other. label_every thins them, and the ends are always labelled because they are the two
        # a reader compares.
        _ends = label_ends and (i == 0 or i == n - 1)
        _mid = i % label_every == 0 and (not label_ends or (i > 1 and n - 1 - i > 1))
        if _ends or _mid:
            s.append(t(bx + bw / 2, base - bh - 7, fmt.format(v=v) + unit, 10, NAVY, 'bold', 'middle'))
        s.append(t(bx + bw / 2, base + 15, fit(lab, slot - 4, fs), fs, MUTE, anchor='middle'))
    s.append(line(x + 16, base, x + w - 16, base, LINE, 1.2))
    return ''.join(s)


def linechart(x, y, w, h, xlabels, series, title, note=None, ymax=None, pct=False,
              ticks=None, right_note=None):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 54) + 14
    base = y + h - 40
    left = x + 54
    right = x + w - 26
    allv = [v for _n, vs in series for v in vs]
    mx = ymax or max(allv) * 1.12
    for g in range(4):
        gy = top + (base - top) * g / 3
        s.append(line(left, gy, right, gy, LINE, 0.9))
        gv = mx * (1 - g / 3)
        s.append(t(left - 8, gy + 3.5, f'{gv:.0f}%' if pct else f'{gv:,.0f}', 9.5, FAINT, anchor='end'))
    n = len(xlabels)
    step = (right - left) / max(1, n - 1)
    for i, lab in enumerate(xlabels):
        ax = left + i * step
        s.append(t(ax, base + 17, lab, 10, MUTE, anchor='middle' if i else 'start'))
    for k, (name, vs) in enumerate(series):
        pts = [(left + i * step, base - (base - top) * v / mx) for i, v in enumerate(vs)]
        d = 'M' + ' L'.join(f'{px:.1f},{py:.1f}' for px, py in pts)
        s.append(path(d, stroke=SERIES[k % len(SERIES)], sw=2.6))
        for px, py in pts:
            s.append(circle(px, py, 3.6, WHITE, SERIES[k % len(SERIES)], 2))
    lx = left + 6
    for k, (name, _v) in enumerate(series):
        s.append(line(lx, top + 11, lx + 13, top + 11, SERIES[k % len(SERIES)], 2.6))
        s.append(t(lx + 18, top + 15, name, 9.5, MUTE))
        lx += 18 + cw(9.5) * len(name) + 16
    if right_note:
        s.append(t(x + w - 18, y + 24, right_note, 9.5, FAINT, anchor='end'))
    return ''.join(s)


def scatter(x, y, w, h, pts, title, note=None, xlab='', ylab='', xmax=None, ymax=None,
            vline=None, hline=None, xfmt='{:.0f}%'):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 54)
    base = y + h - 48
    left = x + 60
    right = x + w - 24
    mx = xmax or max(p[1] for p in pts) * 1.15
    my = ymax or max(p[2] for p in pts) * 1.18
    for g in range(4):
        gy = top + (base - top) * g / 3
        s.append(line(left, gy, right, gy, LINE, 0.9))
        s.append(t(left - 8, gy + 3.5, f'{my * (1 - g / 3):.0f}%', 9.5, FAINT, anchor='end'))
    for g in range(5):
        gx = left + (right - left) * g / 4
        s.append(line(gx, top, gx, base, LINE, 0.6, opacity=0.7))
        s.append(t(gx, base + 16, xfmt.format(mx * g / 4), 9.5, FAINT, anchor='middle'))
    if vline is not None:
        vx = left + (right - left) * vline / mx
        s.append(line(vx, top, vx, base, MUTE, 1.1, dash='5 4'))
        s.append(t(vx + 4, top + 10, '1% of courses', 9, FAINT))
    if hline is not None:
        hy = base - (base - top) * hline / my
        s.append(line(left, hy, right, hy, MUTE, 1.1, dash='5 4'))
        s.append(t(right - 4, hy - 6, '5% of postings', 9, FAINT, anchor='end'))
    s.append(line(left, base, right, base, MUTE, 1.2))
    s.append(line(left, top, left, base, MUTE, 1.2))
    s.append(t((left + right) / 2, base + 34, xlab, 10, MUTE, anchor='middle'))
    s.append(f'<text x="{left - 40}" y="{(top + base) / 2}" font-family="{FONT}" font-size="10" '
             f'fill="{MUTE}" text-anchor="middle" transform="rotate(-90 {left - 40} {(top + base) / 2})">{esc(ylab)}</text>')
    for lab, xv, yv, color, size in pts:
        px = left + (right - left) * xv / mx
        py = base - (base - top) * yv / my
        s.append(circle(px, py, size, color, WHITE, 1.4, 0.9))
        if lab:
            s.append(t(px + size + 4, py + 3.5, lab, 9.5, INK, opacity=0.95))
    return ''.join(s)


def heatmap(x, y, w, h, rows, cols, values, title, note=None, fmt='{v:.0f}'):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 54) + 46
    left = x + 128
    right = x + w - 16
    bottom = y + h - 12
    nr, nc = len(rows), len(cols)
    cwidth = (right - left) / nc
    ch = (bottom - top) / nr
    mx = max(max(r) for r in values) or 1
    for i, lab in enumerate(rows):
        s.append(t(left - 10, top + ch * i + ch * 0.62, lab, 10, INK, anchor='end'))
        for j, v in enumerate(values[i]):
            frac = v / mx
            s.append(rect(left + cwidth * j + 1, top + ch * i + 1, cwidth - 2, ch - 2,
                          ACCENT, rx=2, opacity=0.05 + 0.87 * frac))
            if cwidth > 42 and ch > 15:
                s.append(t(left + cwidth * j + cwidth / 2, top + ch * i + ch * 0.62, fmt.format(v=v),
                           9.5, WHITE if frac > 0.55 else NAVY, 'bold', 'middle'))
    for j, lab in enumerate(cols):
        lx = left + cwidth * j + cwidth / 2
        s.append(f'<text x="{lx:.1f}" y="{top - 9}" font-family="{FONT}" font-size="9.5" '
                 f'fill="{MUTE}" text-anchor="start" transform="rotate(-32 {lx:.1f} {top - 9})">{esc(lab)}</text>')
    return ''.join(s)


def donut(x, y, w, h, parts, title, note=None, center_top='', center_bottom='', thickness=26):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 54)
    cx = x + 30 + 66
    cy = top + (h - (top - y) - 24) / 2
    r = min(64, (h - (top - y) - 40) / 2)
    total = sum(p[1] for p in parts) or 1
    if len([p for p in parts if p[1] > 0]) == 1:
        s.append(circle(cx, cy, r, 'none', parts[0][2], thickness))
    else:
        ang = -90
        for name, v, col in parts:
            if v <= 0:
                continue
            sweep = 360 * v / total
            a0, a1 = math.radians(ang), math.radians(ang + sweep - 0.6)
            large = 1 if sweep > 180 else 0
            x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
            x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
            ri = r - thickness
            x0i, y0i = cx + ri * math.cos(a1), cy + ri * math.sin(a1)
            x1i, y1i = cx + ri * math.cos(a0), cy + ri * math.sin(a0)
            d = (f'M{x0:.1f},{y0:.1f} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f} '
                 f'L{x0i:.1f},{y0i:.1f} A{ri},{ri} 0 {large} 0 {x1i:.1f},{y1i:.1f} Z')
            s.append(path(d, fill=col))
            ang += sweep
    if center_top:
        s.append(t(cx, cy + 4, center_top, 23, NAVY, 'bold', 'middle'))
    if center_bottom:
        s.append(t(cx, cy + 22, center_bottom, 9.5, FAINT, anchor='middle'))
    ly = cy - (len(parts) * 24) / 2 + 8
    for name, v, col in parts:
        s.append(rect(cx + r + 28, ly - 8, 9, 9, col, rx=2))
        s.append(t(cx + r + 42, ly, name, 10, INK))
        s.append(t(x + w - 16, ly, f'{v:,}', 10.5, NAVY, 'bold', 'end'))
        ly += 24
    return ''.join(s)


def table(x, y, w, h, headers, rows, title, note=None, widths=None, aligns=None, fs=10.5,
          row_h=None, head_h=24, gap_top=0):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 52) + gap_top
    widths = widths or [1] * len(headers)
    tot = sum(widths)
    inner = w - 32
    xs = [x + 16]
    for wd in widths[:-1]:
        xs.append(xs[-1] + inner * wd / tot)
    cols_w = [inner * wd / tot for wd in widths]
    aligns = aligns or ['start'] * len(headers)
    s.append(rect(x + 16, top, inner, head_h, PALE, rx=3))
    for j, hd in enumerate(headers):
        hx = xs[j] + 6 if aligns[j] == 'start' else xs[j] + cols_w[j] - 6
        s.append(t(hx, top + 16, hd.upper(), 9.5, NAVY2, 'bold', aligns[j], spacing=0.6))
    avail = y + h - 10 - (top + head_h)
    n = len(rows)
    rh = row_h or min(28, avail / max(1, n))
    for i, row in enumerate(rows):
        ry = top + head_h + i * rh
        if ry + rh > y + h - 4:
            break
        if i % 2 == 0:
            s.append(rect(x + 16, ry, inner, rh, SOFT))
        for j, cell in enumerate(row):
            col, weight = (NAVY, 'bold') if j == 0 else (INK, 'normal')
            px = cols_w[j] - 10
            cx0 = xs[j] + 6 if aligns[j] == 'start' else xs[j] + cols_w[j] - 6
            s.append(t(cx0, ry + rh * 0.64, fit(cell, px, fs), fs, col, weight, aligns[j]))
    return ''.join(s)


def dumbbell(x, y, w, h, rows, title, note=None, lab_w=210, fmt='{v:+.0f} pts',
             legend=('unfiltered feed', 'Himalayas feed')):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 52)
    n = len(rows)
    gap = 9
    bh = min(16, (y + h - 52 - top - gap * (n - 1)) / n)
    mx = max(max(r[1], r[2]) for r in rows) * 1.12
    avail = w - lab_w - 80
    for i, (lab, a, b) in enumerate(rows):
        by = top + i * (bh + gap) + bh / 2
        s.append(t(x + 16, by + 4, fit(lab, lab_w - 22, 10.5), 10.5, INK))
        ax = x + lab_w + avail * a / mx
        bx = x + lab_w + avail * b / mx
        s.append(line(ax, by, bx, by, LINE, 2.4))
        s.append(circle(ax, by, 4.6, ACCENT, WHITE, 1.2))
        s.append(circle(bx, by, 4.6, AMBER, WHITE, 1.2))
        s.append(t(x + w - 14, by + 4, fmt.format(v=b - a), 9.5,
                   AMBER if abs(b - a) > 2 else FAINT, 'bold', 'end'))
    ly = y + h - 12
    s.append(circle(x + lab_w, ly - 3.5, 4.6, ACCENT, WHITE, 1.2))
    s.append(t(x + lab_w + 10, ly, legend[0], 9.5, MUTE))
    s.append(circle(x + lab_w + 16 + cw(9.5) * len(legend[0]), ly - 3.5, 4.6, AMBER, WHITE, 1.2))
    s.append(t(x + lab_w + 26 + cw(9.5) * len(legend[0]), ly, legend[1], 9.5, MUTE))
    return ''.join(s)


def rangebar(x, y, w, h, rows, title, note=None, fmt='{v:,.0f}', lab_w=190, unit=''):
    s = [card(x, y, w, h, title, note)]
    top = y + (66 if note else 52)
    n = len(rows)
    gap = 8
    bh = min(9, (y + h - 40 - top - gap * (n - 1)) / n)
    mx = max(r[3] for r in rows) * 1.05
    avail = w - lab_w - 92
    for i, (lab, lo, mid, hi) in enumerate(rows):
        by = top + i * (bh + gap) + bh / 2
        s.append(t(x + 16, by + 4, fit(lab, lab_w - 22, 10.5), 10.5, INK))
        s.append(rect(x + lab_w + avail * lo / mx, by - bh / 2, max(3, avail * (hi - lo) / mx), bh,
                      ACCENT, rx=bh / 2, opacity=0.35))
        s.append(rect(x + lab_w + avail * mid / mx - 2, by - bh / 2 - 2, 4, bh + 4, NAVY, rx=2))
        s.append(t(x + w - 14, by + 4, fmt.format(v=mid) + unit, 10, NAVY, 'bold', 'end'))
    s.append(t(x + lab_w, y + h - 12, 'bar = middle 50% of stated pay  ·  tick = median', 9.5, FAINT))
    return ''.join(s)


def listcard(x, y, w, h, title, items, note=None, accent=ACCENT, fs=10.5, pitch=22):
    s = [card(x, y, w, h, title, note)]
    cy = y + (68 if note else 52)
    for it in items:
        s.append(rect(x + 16, cy - 8, 4, 4, accent, rx=1))
        s.append(t(x + 28, cy + 4, fit(it, w - 46, fs), fs, INK))
        cy += pitch
    return ''.join(s)


def chips(x, y, w, h, title, groups, note=None):
    """groups: [(label, [items], color)] laid out one group per row."""
    s = [card(x, y, w, h, title, note)]
    cy = y + (66 if note else 50) + 14
    for lab, items, col in groups:
        s.append(t(x + 16, cy + 4, lab.upper(), 9, MUTE, 'bold', spacing=0.7))
        cx = x + 16 + cw(9) * len(lab) + 18
        for it in items:
            tw = cw(9.5) * len(it) + 20
            if cx + tw > x + w - 16:
                cx = x + 16 + cw(9) * len(lab) + 18
                cy += 26
            s.append(rect(cx, cy - 13, tw, 19, col, rx=9.5, opacity=0.13))
            s.append(t(cx + tw / 2, cy + 0.5, it, 9.5, col, 'bold', 'middle'))
            cx += tw + 6
        cy += 30
    return ''.join(s)
