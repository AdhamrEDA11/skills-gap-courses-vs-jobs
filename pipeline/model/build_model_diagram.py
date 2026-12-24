import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Draw the Power BI data model as one SVG, then rasterise to PNG.

  python pipeline/model/build_model_diagram.py      write docs/assets/powerbi/model-diagram.svg and .png

The columns come from reference/model_contract.json, the same file pipeline/warehouse/model_guard.py checks the published exports
against, so a column cannot drift from the model. The relationships follow pipeline/warehouse/model_rels.py. The picture draws the
core tables; docs/DAX-Measures.md section 2 holds the full list of published tables.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / 'docs' / 'assets' / 'powerbi'

NAVY = '#0f2a4a'; BLUE = '#1f6fd1'; TEAL = '#12a38f'; MUTE = '#5b6b82'
AMBER = '#c97a10'; INK = '#16263c'; LINE = '#c9d4e5'; SOFT = '#f4f7fb'
WHITE = '#ffffff'; GREY = '#8b9ab0'
FONT = 'DejaVu Sans'
ROW = 21.0
BOXW = 330.0
HEAD = 54.0
PADB = 10.0

ROLE = {'dim': (NAVY, 'DIMENSION'), 'fact': (BLUE, 'FACT'), 'mart': (TEAL, 'MART'),
        'ops': (MUTE, 'OPERATIONS')}


def esc(s):
    return html.escape(str(s))


def text(x, y, s, size=11.5, fill=INK, weight='normal', anchor='start', spacing=0, opacity=1):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{spacing}" opacity="{opacity}">'
            f'{esc(s)}</text>')


def rect(x, y, w, h, fill=WHITE, stroke=None, rx=0, sw=1.2, dash=None):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"{st}{d}/>'


def line(x1, y1, x2, y2, stroke=AMBER, sw=1.7, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linecap="round"{d}/>')


def poly(pts, stroke=AMBER, sw=1.7):
    p = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
    return f'<polyline points="{p}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>'


def path(d, fill='none', stroke=None, sw=1.2):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    return f'<path d="{d}" fill="{fill}"{st}/>'


CONTRACT = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())

# Column lists come from reference/model_contract.json, the same file pipeline/warehouse/model_guard.py checks the exports
# against, so the picture cannot drift from the model. The Date table is built in DAX and the two job-level tables are
# not published, so those three keep their list here.
HAND_COLS = {
    'Date': ['Date', 'Year', 'Quarter', 'Month', 'Month Name', 'Month Year', 'Day Name', 'Day of Week', 'Is Weekend'],
    'stg_job': ['job_key', 'source', 'source_id', 'title', 'company', 'posted_at', 'expires_at', 'seniority',
                'employment_type', 'location', 'region_group', 'salary_min', 'salary_max', 'currency',
                'salary_period', 'category', 'tags', 'description', 'role_family', 'family_rule', 'data_role',
                'is_data_job', 'in_unfiltered_feed', 'is_duplicate', 'is_active', 'source_name', 'source_url',
                'collected_at'],
    'fact_job_skill': ['job_key', 'skill_id'],
}
MARK = {  # PK and FK badges, the only per-column facts the contract does not hold
    'Date': {'Date': 'PK'},
    'dim_source': {'source': 'PK'},
    'dim_catalog': {'source': 'PK'},
    'dim_skill': {'skill_id': 'PK'},
    'dim_role_family': {'role_family': 'PK'},
    'stg_job': {'job_key': 'PK', 'source': 'FK', 'posted_at': 'FK'},
    'stg_course': {'course_key': 'PK', 'source': 'FK'},
    'dim_course': {'course_key': 'PK'},
    'fact_job_skill': {'job_key': 'FK', 'skill_id': 'FK'},
    'fact_course_skill': {'course_key': 'FK', 'skill_id': 'FK'},
    'skill_daily': {'run_date': 'FK', 'skill_id': 'FK'},
    'mart_skill_gap': {'skill_id': 'PK'},
}
META = {
    'Date': ('dim', 'calculated table, marked', {'Date'}),
    'dim_source': ('dim', 'one row per source', {'source'}),
    'dim_catalog': ('dim', 'course sources only', {'source'}),
    'dim_skill': ('dim', 'one row per skill', {'skill_id'}),
    'dim_role_family': ('dim', 'one row per family', {'role_family'}),
    'dim_course': ('dim', 'one row per course ever seen', {'course_key'}),
    'stg_job': ('fact', 'one row per posting', {'source', 'posted_at', 'job_key'}),
    'stg_course': ('fact', 'one row per catalogue item', {'source', 'course_key'}),
    'fact_job_skill': ('fact', 'posting x skill', {'job_key', 'skill_id'}),
    'fact_course_skill': ('fact', 'course x skill', {'course_key', 'skill_id'}),
    'skill_daily': ('fact', 'one row per skill per run', {'run_date', 'skill_id'}),
    'mart_skill_gap': ('mart', 'aggregated mart, one row per skill', set()),
    'mart_family_skill_gap': ('mart', 'aggregated mart, one row per family x skill', set()),
    'mart_family_summary': ('mart', 'aggregated mart, one row per family', set()),
    'fact_family_path': ('fact', 'one row per step', set()),
    'gate_results': ('ops', 'one row per gate per run', set()),
    'pipeline_run': ('ops', 'one row per source per run, no relationships', set()),
}


def columns(t):
    names = list(CONTRACT['tables'][t]['columns']) if t in CONTRACT['tables'] else HAND_COLS[t]
    return [(c, MARK.get(t, {}).get(c, '')) for c in names]


TABLES = {t: (role, grain, columns(t), keys) for t, (role, grain, keys) in META.items()}

POS = {
    'dim_source': (90, 300), 'dim_catalog': (90, 540), 'gate_results': (90, 800), 'pipeline_run': (90, 1020),
    'Date': (1030, 200), 'skill_daily': (1950, 1290),
    'stg_job': (560, 210), 'stg_course': (560, 900),
    'fact_job_skill': (1030, 500), 'fact_course_skill': (1030, 1150), 'fact_family_path': (1030, 1350),
    'dim_skill': (1500, 600), 'dim_role_family': (1500, 1150),
    'mart_skill_gap': (1950, 300), 'mart_family_skill_gap': (1950, 620), 'mart_family_summary': (1950, 960),
    'dim_course': (1500, 200),
}
W, H = 2380, 1800

# (kind, from, from-col, to, to-col, lane)
# lr: source right edge -> target left edge   rl: source left edge -> target right edge
# ll: both left edges, routed in the page margin, `lane` px to the left of the boxes
RELS = [
    ('rl', 'Date', 'Date', 'stg_job', 'posted_at', 60),
    ('lr', 'Date', 'Date', 'skill_daily', 'run_date', 40),
    ('lr', 'dim_source', 'source', 'stg_job', 'source', 60),
    ('ll', 'dim_source', 'source', 'gate_results', 'source', 28),
    ('lr', 'dim_catalog', 'source', 'stg_course', 'source', 40),
    ('lr', 'stg_job', 'job_key', 'fact_job_skill', 'job_key', 62),
    ('lr', 'stg_course', 'course_key', 'fact_course_skill', 'course_key', 62),
    ('lr', 'stg_course', 'course_key', 'fact_family_path', 'course_key', 26),
    ('rl', 'dim_skill', 'skill_id', 'fact_job_skill', 'skill_id', 60),
    ('rl', 'dim_skill', 'skill_id', 'fact_course_skill', 'skill_id', 110),
    ('lr', 'dim_skill', 'skill_id', 'skill_daily', 'skill_id', 70),
    ('lr', 'dim_skill', 'skill_id', 'mart_skill_gap', 'skill_id', 40),
    ('lr', 'dim_skill', 'skill_id', 'mart_family_skill_gap', 'skill_id', 15),
    ('lr', 'dim_role_family', 'role_family', 'mart_family_skill_gap', 'role_family', 30),
    ('lr', 'dim_role_family', 'role_family', 'mart_family_summary', 'role_family', 55),
    ('rl', 'dim_role_family', 'role_family', 'fact_family_path', 'role_family', 60),
    ('rl', 'dim_course', 'course_key', 'fact_course_skill', 'course_key', 40),
    ('rl', 'dim_course', 'course_key', 'fact_family_path', 'course_key', 90),
]


def box_h(t):
    return HEAD + len(TABLES[t][2]) * ROW + PADB


def row_y(t, col):
    for i, (name, _b) in enumerate(TABLES[t][2]):
        if name == col:
            return POS[t][1] + HEAD + i * ROW + ROW / 2
    raise KeyError((t, col))


def draw_table(t, x, y):
    role, grain, cols, relcols = TABLES[t]
    colour, label = ROLE[role]
    h = box_h(t)
    out = [rect(x, y, BOXW, h, fill=WHITE, stroke=colour, rx=5, sw=1.4)]
    out.append(path(f'M{x:.1f},{y + 5} a5,5 0 0 1 5,-5 h{BOXW - 10:.1f} a5,5 0 0 1 5,5 v{HEAD - 5:.1f} '
                    f'h{-BOXW:.1f} z', fill=colour))
    out.append(text(x + 13, y + 24, t, size=15, fill=WHITE, weight='bold'))
    out.append(text(x + 13, y + 41.5, grain, size=9.5, fill=WHITE, opacity=0.84))
    out.append(text(x + BOXW - 13, y + 24, label, size=9, fill=WHITE, weight='bold', anchor='end',
                    spacing=0.9, opacity=0.95))
    for i, (name, badge) in enumerate(cols):
        ry = y + HEAD + i * ROW
        cy = ry + ROW / 2
        if i % 2 == 1:
            out.append(rect(x + 1.5, ry, BOXW - 3, ROW, fill=SOFT))
        if badge:
            out.append(text(x + 13, cy + 3.6, badge, size=8.5,
                            fill=AMBER if badge == 'FK' else ('#8b9ab0' if badge == 'sort' else colour),
                            weight='bold', spacing=0.6))
        strong = name in relcols
        out.append(text(x + 41, cy + 4, name, size=11.5, fill=INK if strong else '#3c4d66',
                        weight='bold' if strong else 'normal'))
    out.append(rect(x, y, BOXW, h, fill='none', stroke=colour, rx=5, sw=1.4))
    return ''.join(out)


def crow(edge_x, y, outside):
    """Three feet landing on the box edge at edge_x; `outside` is +1 if the free space is to the right."""
    tip = edge_x + 15 * outside
    return ''.join(line(tip, y, edge_x, y + dy, sw=1.6) for dy in (-6, 0, 6))


def tick(x, y):
    return line(x, y - 6.5, x, y + 6.5, sw=1.7)


def arrow(x, y, outside):
    """Small arrowhead just outside the many end, pointing at the box edge."""
    tipx = x
    bx = x + 7 * outside
    return path(f'M{bx:.1f},{y - 5:.1f} L{tipx:.1f},{y:.1f} L{bx:.1f},{y + 5:.1f}', stroke=AMBER, sw=1.6)


def route(kind, src, scol, dst, dcol, lane):
    """The polyline of one relationship: a list of points, orthogonal. Read by draw_rel and by the test."""
    x_s, _y_s = POS[src]
    x_t, _y_t = POS[dst]
    y1, y2 = row_y(src, scol), row_y(dst, dcol)
    if kind == 'lr':
        a, b = x_s + BOXW, x_t
        mx = a + lane
    elif kind == 'rl':
        a, b = x_s, x_t + BOXW
        mx = a - lane
    else:                                    # ll: both left edges, out through the page margin
        a, b = x_s, x_t
        mx = a - lane
    return [(a, y1), (mx, y1), (mx, y2), (b, y2)]


def draw_rel(kind, src, scol, dst, dcol, lane):
    pts = route(kind, src, scol, dst, dcol, lane)
    (x1, y1), _m1, _m2, (x2, y2) = pts
    out = [poly(pts)]
    if kind == 'lr':
        out.append(tick(x1 + 9, y1))
        out.append(arrow(x2 - 16, y2, +1))
        out.append(crow(x2, y2, -1))
        out.append(text(x2 - 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold', anchor='end'))
    elif kind == 'rl':
        out.append(tick(x1 - 9, y1))
        out.append(arrow(x2 + 16, y2, -1))
        out.append(crow(x2, y2, +1))
        out.append(text(x2 + 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold'))
    else:
        out.append(tick(x1 - 9, y1))
        out.append(arrow(x2 - 16, y2, +1))
        out.append(crow(x2, y2, -1))
        out.append(text(x2 - 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold', anchor='end'))
    return ''.join(out)


def legend(x, y):
    out = []
    items = [('dim', 'dimension'), ('fact', 'fact'), ('mart', 'mart (aggregated)'), ('ops', 'operations')]
    for i, (role, label) in enumerate(items):
        colour, _ = ROLE[role]
        cx = x + i * 232
        out.append(rect(cx, y, 16, 16, fill=colour, rx=3))
        out.append(text(cx + 24, y + 12.5, label, size=12, fill=INK))
    out.append(line(x + 985, y + 8, x + 1040, y + 8, sw=1.7))
    out.append(tick(x + 994, y + 8))
    out.append(crow(x + 1040, y + 8, +1))
    out.append(text(x + 1062, y + 12.5, 'one to many, single-direction filter, arrow at the many side',
                    size=12, fill=INK))
    return ''.join(out)


def build():
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         rect(0, 0, W, H, fill=WHITE)]
    s.append(text(90, 80, 'Skills Gap: courses vs jobs', size=34, fill=NAVY, weight='bold'))
    s.append(text(90, 114, f'Power BI data model  ·  {len(TABLES)} tables  ·  {len(RELS)} relationships  ·  the fact '
                           f'core and the marts it feeds; the full {len(CONTRACT["tables"])}-table list is in docs/DAX-Measures.md',
                  size=14.5, fill=MUTE))
    s.append(line(90, 136, W - 90, 136, stroke=LINE, sw=1.4))
    s.append(legend(90, 160))

    for kind, a, ac, b, bc, lane in RELS:
        s.append(draw_rel(kind, a, ac, b, bc, lane))
    for t, (x, y) in POS.items():
        s.append(draw_table(t, x, y))

    fy = H - 58
    s.append(line(90, fy - 24, W - 90, fy - 24, stroke=LINE, sw=1.2))
    s.append(text(90, fy, 'stg_job and fact_job_skill carry posting text and stay out of the repository: '
                          'without a local run of pipeline/ops/run.py they load empty, and every measure that '
                          'reads them comes back blank.', size=11.5, fill=MUTE))
    s.append(text(90, fy + 22, 'Columns and keys taken from reference/model_contract.json and the export headers; the course side hangs off dim_catalog, not dim_source. '
                               'Every mart here is filtered by its dimensions, single direction. pipeline_run is the one table with no relationship. '
                               'Date is built in DAX, marked as the date table, and filters posted_at and run_date.',
                  size=11.5, fill=MUTE))
    s.append('</svg>')
    return ''.join(s)


def render(out_dir=None):
    """Write the SVG and the PNG into out_dir (docs/assets/powerbi by default) and return the two paths.

    The PNG carries the sha256 of the SVG it was rendered from, so pipeline/docs/check_diagram.py can tell a PNG rendered from
    an older diagram from a current one without comparing rasteriser bytes, which differ by machine."""
    out = Path(out_dir) if out_dir else OUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    svg = build()
    out_svg, out_png = out / 'model-diagram.svg', out / 'model-diagram.png'
    out_svg.write_text(svg)
    import cairosvg
    cairosvg.svg2png(url=str(out_svg), write_to=str(out_png), output_width=int(W * 1.7))
    import check_diagram as C                    # the stamp lives with the check, so writer and reader cannot drift
    C.stamp(out_png, svg.encode())
    return out_svg, out_png


if __name__ == '__main__':
    a, b = render()
    print('wrote', a.relative_to(ROOT), 'and', b.relative_to(ROOT), f'({b.stat().st_size // 1024} KB)')
