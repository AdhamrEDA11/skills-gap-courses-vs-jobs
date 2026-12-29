import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Draw the Power BI model that is actually in the repository, as four A4 pages.

  python pipeline/model/build_model_pages.py                 write docs/assets/model/pages/page-1..4.svg and .png
  python pipeline/model/build_model_pages.py --dir /tmp/out  write them somewhere else

Where the picture comes from. dashboard/model.bim is the model the report loads: every table, every column, every
relationship with its cardinality. This reads that file and nothing else, so the drawing cannot show a table the model
does not have, and cannot miss one it does. The earlier diagram (build_model_diagram.py) draws the warehouse contract
instead, which is a different and smaller set: it has no report tables (the Pickers, the pay summary, the chart labels,
the directory, the joins, the brand geometry) and none of the newer facts (fact_publication, bridge_provider_skill,
fact_course_profile).

What the four pages hold, between them, once each:
  1. the star: the seven dimensions, the Date table and the four facts and bridges that hang off them, drawn with their
     relationships;
  2. the other twelve facts and bridges, each card naming the key it points at, because their dimensions are on page 1;
  3. the twelve report-support tables, which carry no relationship at all;
  4. every relationship in the model, one row each, with its cardinality and filter direction.
"""
import argparse
import json
from pathlib import Path

from build_model_diagram import (AMBER, BLUE, FONT, GREY, INK, LINE, MUTE, NAVY, ROW, SOFT, TEAL, WHITE,
                                 esc, line, path, poly, rect, text)

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / 'dashboard' / 'model.bim'
OUT = ROOT / 'docs' / 'assets' / 'model' / 'pages'

A4W, A4H = 595.28, 841.89            # one A4 page in points, the page size of both documents
CARDW = 172.0                          # the star page: three columns of cards inside the A4 width
CARDW2 = 268.0                         # the list pages: two wider columns
HEAD = 26.0
ROWH = 11.0
PADB = 6.0
TOP = 88.0                             # first card row, under the page heading
BOTTOM = 800.0                         # last card row, above the page footnote

ROLE_COLOUR = {'dim': NAVY, 'fact': BLUE, 'bridge': TEAL, 'report': GREY}
ROLE_LABEL = {'dim': 'DIMENSION', 'fact': 'FACT', 'bridge': 'BRIDGE', 'report': 'REPORT SUPPORT'}

# The star page is placed by hand: a fact reads left to right into its dimensions, and the picture is worth the routing.
STAR_COLS = [
    ['dim_skill', 'dim_role_family', 'dim_country', 'dim_source'],          # left: the dimensions the facts read
    ['fact_skill_daily', 'fact_role_daily', 'fact_role_skill', 'bridge_course_skill'],
    ['dim_date', 'dim_catalog', 'dim_course'],                              # right: Date and the course side
]
STAR_X = [18.0, 210.0, 402.0]
STAR_RELS = [   # (from table, from column, to table, to column) exactly as model.bim holds them
    ('fact_skill_daily', 'skill_id', 'dim_skill', 'skill_id'),
    ('fact_skill_daily', 'run_date', 'dim_date', 'Date'),
    ('fact_role_daily', 'role_family', 'dim_role_family', 'role_family'),
    ('fact_role_daily', 'run_date', 'dim_date', 'Date'),
    ('fact_role_skill', 'skill_id', 'dim_skill', 'skill_id'),
    ('fact_role_skill', 'role_family', 'dim_role_family', 'role_family'),
    ('fact_role_skill', 'run_date', 'dim_date', 'Date'),
    ('bridge_course_skill', 'skill_id', 'dim_skill', 'skill_id'),
    ('bridge_course_skill', 'course_key', 'dim_course', 'course_key'),
    ('bridge_course_skill', 'run_date', 'dim_date', 'Date'),
]
STAR_NOTE = ('The seven dimensions, the Date table and the four facts that hang off them. Every arrow is a relationship '
             'in dashboard/model.bim: many rows on the fact side to one row on the dimension side, filtering one way.')


def model():
    m = json.loads(MODEL.read_text(encoding='utf-8'))['model']
    tables = {}
    for t in m['tables']:
        name = t['name']
        cols = [c['name'] for c in t.get('columns', [])]
        calculated = any(p.get('source', {}).get('type') == 'calculated' for p in t.get('partitions', []))
        hidden = bool(t.get('isHidden'))
        if name == 'dim_date':
            role = 'dim'
        elif name.startswith('dim_'):
            role = 'dim'
        elif name.startswith('fact_'):
            role = 'fact'
        elif name.startswith('bridge_'):
            role = 'bridge'
        else:
            role = 'report'
        tables[name] = dict(name=name, columns=cols, calculated=calculated, hidden=hidden, role=role)
    rels = [dict(f=r['fromTable'], fc=r['fromColumn'], t=r['toTable'], tc=r['toColumn'],
                 card=f"{r.get('fromCardinality', 'many')}-to-{r.get('toCardinality', 'one')}",
                 cross=r.get('crossFilteringBehavior', 'oneDirection')) for r in m.get('relationships', [])]
    return tables, rels


def wrap_note(note, w, size=7.0):
    maxc = max(12, int((w - 16) / (size * 0.52)))
    words, lines, cur = note.split(' '), [], ''
    for word in words:
        if len(cur) + len(word) + 1 <= maxc:
            cur = (cur + ' ' + word).strip()
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines[:3]


def card_height(t, w=CARDW):
    note = len(wrap_note(t['note'], w)) if t.get('note') else 0
    return HEAD + len(t['columns']) * ROWH + PADB + (note * 9.2 + 4 if note else 0)


def draw_card(t, x, y, w=CARDW):
    colour = ROLE_COLOUR[t['role']]
    h = card_height(t, w)
    size = 7.6 if w < 200 else 8.2
    out = [rect(x, y, w, h, fill=WHITE, stroke=colour, rx=4, sw=1.1)]
    out.append(path(f'M{x:.1f},{y + 4} a4,4 0 0 1 4,-4 h{w - 8:.1f} a4,4 0 0 1 4,4 v{HEAD - 4:.1f} h{-w:.1f} z',
                    fill=colour))
    out.append(text(x + 8, y + 13.5, t['name'], size=9.6 if w < 200 else 10.4, fill=WHITE, weight='bold'))
    tag = ROLE_LABEL[t['role']] + (' · CALC' if t['calculated'] else '') + (' · HIDDEN' if t['hidden'] else '')
    out.append(text(x + 8, y + 22.5, tag, size=6.2, fill=WHITE, opacity=0.9, spacing=0.4))
    out.append(text(x + w - 8, y + 13.5, f"{len(t['columns'])} cols", size=6.2, fill=WHITE, anchor='end', opacity=0.9))
    for i, name in enumerate(t['columns']):
        ry = y + HEAD + i * ROWH
        if i % 2 == 1:
            out.append(rect(x + 1, ry, w - 2, ROWH, fill=SOFT))
        out.append(text(x + 8, ry + ROWH - 3.2, name, size=size, fill=INK))
    if t.get('note'):
        top = y + HEAD + len(t['columns']) * ROWH + 9
        for i, line_text in enumerate(wrap_note(t['note'], w)):
            out.append(text(x + 8, top + i * 9.2, line_text, size=7.0, fill=AMBER))
    return ''.join(out)


def row_y(t, col, x=None, y=None):
    for i, name in enumerate(t['columns']):
        if name == col:
            return y + HEAD + i * ROWH + ROWH / 2
    return y + HEAD + ROWH / 2


def draw_star_rel(rel, tables, pos, lane):
    f, fc, t, tc = rel
    a, b = tables[f], tables[t]
    ax, ay = pos[f]
    bx, by = pos[t]
    y1 = row_y(a, fc, ax, ay)
    y2 = row_y(b, tc, bx, by)
    if ax < bx:                                   # the dimension is to the right: fact right edge -> dimension left edge
        x1, x2 = ax + CARDW, bx
    else:                                         # the dimension is to the left
        x1, x2 = ax, bx + CARDW
    mx = (x1 + x2) / 2 + lane
    return poly([(x1, y1), (mx, y1), (mx, y2), (x2, y2)], stroke=AMBER, sw=1.0)


def page_frame(title, subtitle, foot, label=None):
    s = [rect(0, 0, A4W, A4H, fill=WHITE)]
    s.append(text(24, 40, 'Skills Gap: courses vs jobs', size=13, fill=NAVY, weight='bold'))
    s.append(text(24, 55, title, size=9.4, fill=INK, weight='bold'))
    s.append(text(24, 68, subtitle, size=7.4, fill=MUTE))
    s.append(line(24, 76, A4W - 24, 76, stroke=LINE, sw=1))
    s.append(line(24, A4H - 38, A4W - 24, A4H - 38, stroke=LINE, sw=0.8))
    s.append(text(24, A4H - 24, foot, size=6.6, fill=MUTE))
    if label:
        s.append(text(A4W - 24, A4H - 24, label, size=6.6, fill=MUTE, anchor='end'))
    return s


def page_star(tables, rels, label=None):
    s = page_frame('The star: the dimensions, the Date table, and the facts that hang off them',
                   f'{sum(len(c) for c in STAR_COLS)} of the {len(tables)} tables in dashboard/model.bim, drawn with their relationships',
                   'Drawn from dashboard/model.bim: every table, column and relationship on this page is in that file.',
                   label)
    pos = {}
    for ci, names in enumerate(STAR_COLS):
        y = TOP
        for name in names:
            pos[name] = (STAR_X[ci], y)
            y += card_height(tables[name]) + 10
    for name, (x, y) in pos.items():
        s.append(draw_card(tables[name], x, y, CARDW))
    for i, rel in enumerate(STAR_RELS):
        s.append(draw_star_rel(rel, tables, pos, (-4, 4, -9, 9)[i % 4]))
    for i, line_text in enumerate(('The seven dimensions, the Date table and the four facts that hang off them. Every line is a relationship in',
                                   'dashboard/model.bim: many rows on the fact side to one row on the dimension side, filtering one way. The other',
                                   'twelve facts and bridges are on page 2, the report-support tables on page 3, every relationship on page 4.')):
        s.append(text(24, A4H - 74 + i * 10, line_text, size=6.6, fill=MUTE))
    return ''.join(s)


def page_list(title, subtitle, names, tables, rels, foot, note_for, label=None):
    """Cards in two or three columns, each card naming the key it points at: the dimensions it reads are on page 1."""
    global ROWH
    saved = ROWH
    cards = []
    for name in names:
        t = dict(tables[name])
        t['note'] = note_for(name, [f"-> {r['t']}.{r['tc']}" for r in rels if r['f'] == name])
        cards.append(t)

    def pack(width, ncols):
        xs = [18.0 + i * (width + 20) for i in range(ncols)]
        bottoms = [TOP] * ncols
        trial = []
        for t in cards:
            h = card_height(t, width)
            col = min(range(ncols), key=lambda i: bottoms[i])
            trial.append((xs[col], bottoms[col], t, h))
            bottoms[col] += h + 10
        return trial, max(bottoms) - 10

    placed = None
    for width, ncols in ((CARDW2, 2), (CARDW, 3)):
        for row_h in (11.0, 10.4, 9.8, 9.2, 8.6):
            ROWH = row_h
            trial, deepest = pack(width, ncols)
            if deepest <= BOTTOM:
                placed = (trial, width)
                break
        if placed:
            break
    if not placed:
        raise SystemExit(f'{title}: {len(cards)} cards do not fit the page')
    s = page_frame(title, subtitle, foot, label)
    for x, y, t, h in placed[0]:
        s.append(draw_card(t, x, y, placed[1]))
    ROWH = saved
    return ''.join(s)


def page_relationships(tables, rels, label=None):
    s = page_frame('Every relationship in the model',
                   f'{len(rels)} relationships, read from dashboard/model.bim, one row each',
                   'Cardinality and filter direction as the model holds them; every one is many-to-one, filtering one way.',
                   label)
    x0, x1, x2, x3 = 24, 232, 384, 470
    y = 96
    s.append(rect(x0, y - 12, A4W - 48, 18, fill=NAVY))
    s.append(text(x0 + 6, y, 'From', size=7.6, fill=WHITE, weight='bold'))
    s.append(text(x1, y, 'To', size=7.6, fill=WHITE, weight='bold'))
    s.append(text(x2, y, 'Cardinality', size=7.6, fill=WHITE, weight='bold'))
    s.append(text(x3, y, 'Filter', size=7.6, fill=WHITE, weight='bold'))
    y += 14
    for i, r in enumerate(sorted(rels, key=lambda r: (r['t'], r['f'], r['fc']))):
        if i % 2 == 0:
            s.append(rect(x0, y - 9, A4W - 48, 13.4, fill=SOFT))
        s.append(text(x0 + 6, y, f"{r['f']}.{r['fc']}", size=7.2, fill=INK))
        s.append(text(x1, y, f"{r['t']}.{r['tc']}", size=7.2, fill=INK))
        s.append(text(x2, y, r['card'], size=7.2, fill=MUTE))
        s.append(text(x3, y, 'one way' if r['cross'] == 'oneDirection' else r['cross'], size=7.2, fill=MUTE))
        y += 13.4
    s.append(text(24, y + 12, f'{len(rels)} rows, one per relationship in the model.', size=7, fill=MUTE))
    return ''.join(s)


def build():
    tables, rels = model()
    star = {n for names in STAR_COLS for n in names}
    facts = [n for n in tables if n not in star and tables[n]['role'] in ('fact', 'bridge')]
    support = [n for n in tables if n not in star and tables[n]['role'] == 'report']
    facts.sort(key=lambda n: (-len([r for r in rels if r['f'] == n]), n))
    support.sort()

    def note(name, targets):
        if targets:
            return ' · '.join(targets)
        return 'no relationship'

    lab = lambda i: f'Skills Gap \u2014 System Analysis & Design \u00b7 Adham Reda \u00b7 page {84 + i}'
    pages = [
        page_star(tables, rels, lab(1)),
        page_list('The other facts and bridges', f'{len(facts)} tables, each card naming the key it points at',
                  facts, tables, rels, 'Their dimensions are on page 1; the arrow names the table and column each key reads.',
                  note, lab(2)),
        page_list('The report-support tables', f'{len(support)} tables the report needs and the model does not join',
                  support, tables, rels, 'Pickers, labels, geometry and the pay summary: carried by the report, joined to nothing.',
                  note, lab(3)),
        page_relationships(tables, rels, lab(4)),
    ]
    return pages, len(tables), len(rels)


def render(out_dir=None):
    out = Path(out_dir) if out_dir else OUT
    out.mkdir(parents=True, exist_ok=True)
    pages, ntables, nrels = build()
    paths = []
    for i, body in enumerate(pages, 1):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{A4W:.2f}pt" height="{A4H:.2f}pt" '
               f'viewBox="0 0 {A4W:.2f} {A4H:.2f}">{body}</svg>')
        p = out / f'page-{i}.svg'
        p.write_text(svg, encoding='utf-8')
        paths.append(p)
    return paths, ntables, nrels


DOC = ROOT / 'Analysis-and-Design' / 'Skills-Gap-System-Analysis-and-Design.pdf'
SLOT = (85, 88)          # zero-based: the four pages that carry the model in that document, PDF pages 86 to 89


def place_in_document(src=DOC, out=None, slot=SLOT):
    """Put the four pages where the model belongs, replacing the four screenshot pages, and add or lose none.

    The document has no generator of its own: it was assembled outside this repository and committed as a binary. Page 1 is
    placed by cover_poster.py and these four by this function, so both of its drawn parts can be rebuilt from source. Every
    other page is carried across untouched, which is why the count cannot change.
    """
    import cairosvg
    import fitz
    paths, _nt, _nr = render()
    src, out = Path(src), Path(out or src)
    body = fitz.open(src)
    first, last = slot
    new = fitz.open()
    new.insert_pdf(body, from_page=0, to_page=first - 1)
    for p in paths:
        one = fitz.open(stream=cairosvg.svg2pdf(url=str(p)), filetype='pdf')
        assert abs(one[0].rect.width - A4W) < 1 and abs(one[0].rect.height - A4H) < 1, 'a model page is not A4'
        new.insert_pdf(one)
        one.close()
    new.insert_pdf(body, from_page=last + 1, to_page=body.page_count - 1)
    if new.page_count != body.page_count:
        raise SystemExit(f'{out}: {new.page_count} pages, was {body.page_count}; the slot has to replace, not add')
    tmp = out.with_name(out.name + '.tmp')
    new.save(tmp, garbage=3, deflate=True, no_new_id=True)
    new.close()
    body.close()
    tmp.replace(out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='Draw the Power BI model from dashboard/model.bim as four A4 pages')
    ap.add_argument('--dir', default=None)
    ap.add_argument('--place', action='store_true', help='also put the four pages into the Analysis and Design document')
    a = ap.parse_args(argv)
    if a.place:
        out = place_in_document()
        print(f'{out}: the model pages placed')
        return 0
    paths, ntables, nrels = render(a.dir)
    print(f'{ntables} tables, {nrels} relationships: ' + ', '.join(p.name for p in paths))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
