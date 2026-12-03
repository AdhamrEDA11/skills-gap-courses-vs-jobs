#!/usr/bin/env python3
"""Draw the Power BI data model as one SVG, then rasterise to PNG.

  python pipeline/build_model_diagram.py      write docs/assets/powerbi/model-diagram.svg and .png

The table list, the columns and the relationships here are the same ones docs/DAX-Measures.md
documents in section 2, so the picture and the document cannot disagree about the model.
"""
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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


TABLES = {
    'Date': ('dim', 'calculated table, marked', [
        ('Date', 'PK'), ('Year', ''), ('Quarter Number', ''), ('Quarter', ''), ('Year Quarter', ''),
        ('Year Quarter Sort', 'sort'), ('Month Number', ''), ('Month', ''), ('Month Short', ''),
        ('Year Month', ''), ('Year Month Sort', 'sort'), ('Month Year', ''), ('Day of Month', ''),
        ('Day of Year', ''), ('Day Name', ''), ('Day Short', ''), ('Day of Week', ''),
        ('Is Weekend', ''), ('Is Working Day', ''), ('Week of Year', ''), ('ISO Week', ''),
        ('ISO Year', ''), ('Year Week', ''), ('Year Week Sort', 'sort'), ('Start of Week', ''),
        ('Start of Month', ''), ('End of Month', ''), ('Start of Quarter', ''), ('End of Quarter', ''),
        ('Start of Year', ''), ('End of Year', ''), ('Is Today', ''), ('Is Past', ''), ('Is Future', ''),
        ('Day Offset', ''), ('Month Offset', '')], {'Date'}),
    'dim_source': ('dim', 'one row per source',
                   [('source', 'PK'), ('kind', ''), ('source_name', ''), ('source_url', ''),
                    ('license_terms', ''), ('access', '')], {'source'}),
    'dim_skill': ('dim', 'one row per skill',
                  [('skill_id', 'PK'), ('skill', ''), ('family', ''), ('is_soft_skill', ''), ('origin', '')],
                  {'skill_id'}),
    'stg_job': ('fact', 'one row per posting',
                [('job_key', 'PK'), ('source', 'FK'), ('source_id', ''), ('title', ''), ('company', ''),
                 ('posted_at', 'FK'), ('expires_at', ''), ('seniority', ''), ('employment_type', ''),
                 ('location', ''), ('region_group', ''), ('salary_min', ''), ('salary_max', ''),
                 ('currency', ''), ('salary_period', ''), ('category', ''), ('tags', ''), ('description', ''),
                 ('role_family', ''), ('family_rule', ''), ('data_role', ''), ('is_data_job', ''),
                 ('in_unfiltered_feed', ''), ('is_duplicate', ''), ('is_active', ''), ('source_name', ''),
                 ('source_url', ''), ('collected_at', '')], {'source', 'posted_at', 'job_key'}),
    'stg_course': ('fact', 'one row per catalogue item',
                   [('course_key', 'PK'), ('source', 'FK'), ('source_id', ''), ('title', ''), ('description', ''),
                    ('provider', ''), ('level', ''), ('duration_hours', ''), ('language', ''),
                    ('certificate', ''), ('price_usd', ''), ('is_free', ''), ('rating', ''),
                    ('popularity', ''), ('last_modified', ''), ('year_taught', ''), ('instructors', ''),
                    ('has_prerequisites', ''), ('topics', ''), ('source_name', ''), ('source_url', ''),
                    ('collected_at', '')], {'source', 'course_key'}),
    'fact_job_skill': ('fact', 'posting x skill',
                       [('job_key', 'FK'), ('skill_id', 'FK')], {'job_key', 'skill_id'}),
    'fact_course_skill': ('fact', 'course x skill',
                          [('course_key', 'FK'), ('skill_id', 'FK')], {'course_key', 'skill_id'}),
    'skill_daily': ('fact', 'one row per skill per run',
                    [('run_date', 'FK'), ('skill', ''), ('jobs', ''), ('all_jobs', ''), ('demand_share', ''),
                     ('courses', ''), ('all_courses', ''), ('supply_share', '')], {'run_date'}),
    'mart_skill_gap': ('mart', 'aggregated, standalone',
                       [('skill_id', 'PK'), ('skill', ''), ('family', ''), ('is_soft_skill', ''), ('jobs', ''),
                        ('all_jobs', ''), ('demand_share', ''), ('courses', ''), ('all_courses', ''),
                        ('supply_share', ''), ('gap_index', '')], set()),
    'mart_family_skill_gap': ('mart', 'aggregated, standalone',
                              [('role_family', ''), ('skill', ''), ('skill_family', ''), ('is_soft_skill', ''),
                               ('jobs', ''), ('family_jobs', ''), ('demand_share', ''), ('courses', ''),
                               ('supply_share', ''), ('gap_index', ''), ('thin_coverage', '')], set()),
    'mart_family_summary': ('mart', 'aggregated, standalone',
                            [('role_family', ''), ('all_jobs', ''), ('feed_jobs', ''), ('feed_share', ''),
                             ('himalayas_feed_jobs', ''), ('himalayas_feed_share', ''), ('usd_salary_jobs', '')],
                            set()),
    'fact_family_path': ('fact', 'one row per step',
                         [('role_family', ''), ('step', ''), ('course_key', ''), ('title', ''), ('provider', ''),
                          ('level', ''), ('hours', ''), ('new_skills', ''), ('covered_after', ''),
                          ('required', ''), ('source_url', '')], set()),
    'gate_results': ('ops', 'one row per gate per run',
                     [('run_date', ''), ('gate', ''), ('scope', ''), ('passed', ''), ('detail', '')], set()),
    'pipeline_run': ('ops', 'one row per source per run',
                     [('run_date', ''), ('source', ''), ('requests', ''), ('records_raw', ''),
                      ('records_clean', ''), ('status', '')], set()),
}

POS = {
    'dim_source': (90, 210), 'skill_daily': (90, 440), 'Date': (90, 712),
    'stg_job': (560, 210), 'stg_course': (560, 900),
    'fact_job_skill': (1030, 430), 'fact_course_skill': (1030, 1120),
    'dim_skill': (1500, 760),
}
PANEL = [('mart_skill_gap', 1950, 350), ('mart_family_skill_gap', 1950, 700),
         ('mart_family_summary', 1950, 1050),
         ('fact_family_path', 2320, 350), ('gate_results', 2320, 700),
         ('pipeline_run', 2320, 950)]
W, H = 2760, 1660
PX, PY, PW, PH = 1900, 240, 810, 1240

# (kind, from, from-col, to, to-col, lane)
# lr: source right edge -> target left edge    rl: source left edge -> target right edge
# ll: both left edges, routed in the page margin
RELS = [
    ('lr', 'dim_source', 'source', 'stg_job', 'source', 60),
    ('lr', 'dim_source', 'source', 'stg_course', 'source', 30),
    ('lr', 'Date', 'Date', 'stg_job', 'posted_at', 118),
    ('ll', 'Date', 'Date', 'skill_daily', 'run_date', 0),
    ('lr', 'stg_job', 'job_key', 'fact_job_skill', 'job_key', 62),
    ('lr', 'stg_course', 'course_key', 'fact_course_skill', 'course_key', 62),
    ('rl', 'dim_skill', 'skill_id', 'fact_job_skill', 'skill_id', 60),
    ('rl', 'dim_skill', 'skill_id', 'fact_course_skill', 'skill_id', 110),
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


def draw_rel(kind, src, scol, dst, dcol, lane):
    x_s, y_s = POS[src]
    x_t, y_t = POS[dst]
    y1, y2 = row_y(src, scol), row_y(dst, dcol)
    out = []
    if kind == 'lr':
        a = x_s + BOXW
        b = x_t
        mx = a + lane
        out.append(poly([(a, y1), (mx, y1), (mx, y2), (b, y2)]))
        out.append(tick(a + 9, y1))
        out.append(arrow(b - 16, y2, +1))
        out.append(crow(b, y2, -1))
        out.append(text(b - 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold', anchor='end'))
    elif kind == 'rl':
        a = x_s
        b = x_t + BOXW
        mx = a - lane
        out.append(poly([(a, y1), (mx, y1), (mx, y2), (b, y2)]))
        out.append(tick(a - 9, y1))
        out.append(arrow(b + 16, y2, -1))
        out.append(crow(b, y2, +1))
        out.append(text(b + 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold'))
    else:  # ll
        a = x_s
        b = x_t
        mx = 46
        out.append(poly([(a, y1), (mx, y1), (mx, y2), (b, y2)]))
        out.append(tick(a - 9, y1))
        out.append(arrow(b - 16, y2, +1))
        out.append(crow(b, y2, -1))
        out.append(text(b - 22, y2 - 9, '1 : *', size=10.5, fill=AMBER, weight='bold', anchor='end'))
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
    s.append(text(90, 114, 'Power BI data model  ·  14 tables  ·  8 relationships  ·  three dimensions '
                           'around the posting, course and skill facts',
                  size=14.5, fill=MUTE))
    s.append(line(90, 136, W - 90, 136, stroke=LINE, sw=1.4))
    s.append(legend(90, 160))

    s.append(rect(PX, PY, PW, PH, fill='#fbfcfe', stroke=TEAL, rx=8, sw=1.4, dash='7 5'))
    s.append(text(PX + 20, PY + 30, 'STANDALONE  ·  NO RELATIONSHIPS', size=11, fill=TEAL, weight='bold',
                  spacing=1.2))
    s.append(text(PX + 20, PY + 54, 'Already aggregated, so a relationship would double every',
                  size=11.5, fill=MUTE))
    s.append(text(PX + 20, PY + 72, 'number that reads them. Read by measure, not filtered.',
                  size=11.5, fill=MUTE))

    for t, x, y in PANEL:
        s.append(draw_table(t, x, y))
    for kind, a, ac, b, bc, lane in RELS:
        s.append(draw_rel(kind, a, ac, b, bc, lane))
    for t, (x, y) in POS.items():
        s.append(draw_table(t, x, y))

    fy = H - 58
    s.append(line(90, fy - 24, W - 90, fy - 24, stroke=LINE, sw=1.2))
    s.append(text(90, fy, 'stg_job and fact_job_skill carry posting text and stay out of the repository: '
                          'without a local run of pipeline/run.py they load empty, and every measure that '
                          'reads them comes back blank.', size=11.5, fill=MUTE))
    s.append(text(90, fy + 22, 'Columns and keys taken from sql/schema and the headers in data/exports. '
                               'Date is built in DAX, marked as the date table, and filters posted_at and '
                               'run_date; its sort keys (grey) exist only to order the month and day labels.',
                  size=11.5, fill=MUTE))
    s.append('</svg>')
    return ''.join(s)


if __name__ == '__main__':
    svg = build()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_svg = OUT_DIR / 'model-diagram.svg'
    out_png = OUT_DIR / 'model-diagram.png'
    out_svg.write_text(svg)
    import cairosvg
    cairosvg.svg2png(url=str(out_svg), write_to=str(out_png), output_width=int(W * 1.7))
    print('wrote', out_svg.relative_to(ROOT), 'and', out_png.relative_to(ROOT),
          f'({out_png.stat().st_size // 1024} KB)')
