"""Renders the full data model diagram (every published table and the calculated Date table, with every relationship in model_rels.py, plus one from Date per history table) to docs/assets/powerbi/new/model-full.png. python pipeline/model/render_model_full.py"""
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
RH, HH = 26, 40
BLUE, NAVY, TEAL, GREY, AMB = '#0B57D0', '#0A2A55', '#12A38F', '#6A7C9C', '#C77D0A'
KIND = {'dim': BLUE, 'mart': NAVY, 'bridge': TEAL, 'course': '#5B3FB5', 'log': GREY}
_MODEL = json.loads((Path(__file__).resolve().parents[2] / 'reference' / 'model_contract.json').read_text())
CONTRACT = _MODEL['tables']
N_TABLES, N_RELS = _MODEL['expected_tables'], _MODEL['expected_relationships']   # never typed: the contract owns them
cards = {}
def card(name, side, kind, n, rows):
    n = headline.row_label(name, n)   # row counts come from the exports, never typed
    more = [i for i, (c, _b) in enumerate(rows) if c.startswith('+ ')]
    if more and name in CONTRACT:                      # count from the contract, never by hand
        real = sum(1 for c, _b in rows if not c.startswith('+ '))
        rows = list(rows)
        rows[more[0]] = (f'+ {len(CONTRACT[name]["columns"]) - real} more columns', '')
    cards[name] = dict(side=side, kind=kind, n=n, rows=rows, w=330 if side != 'c' else 320, h=HH + RH * len(rows))
PK, FK = 'PK', 'FK'
# centre: dimensions and the course table
card('dim_source', 'c', 'dim', 'N rows · dimension', [('source', PK), ('source_name', ''), ('kind', ''), ('+ 3 more columns', '')])
card('dim_catalog', 'c', 'dim', 'N rows · dimension', [('source', PK), ('source_name', ''), ('+ 3 more columns', '')])
card('stg_course', 'c', 'course', 'N rows · course table', [('course_key', PK), ('source', FK), ('title', ''), ('+ 18 more columns', '')])
card('dim_course', 'c', 'dim', 'N rows · dimension, every course ever seen', [('course_key', PK), ('source', FK), ('first_seen_run', ''), ('last_seen_run', ''), ('in_current_run', ''), ('+ 9 more columns', '')])
card('dim_skill', 'c', 'dim', 'N rows · dimension', [('skill_id', PK), ('skill', ''), ('family', ''), ('is_soft_skill', ''), ('origin', '')])
card('dim_role_family', 'c', 'dim', 'N rows · dimension', [('role_family', PK), ('is_unclassified', '')])
card('dim_country_region', 'c', 'dim', 'N rows · dimension (countries only)', [('region_group', PK)])
card('dim_source_region', 'c', 'dim', 'N rows · dimension (postings only)', [('region_group', PK)])
card('dim_country', 'c', 'dim', 'N rows · dimension', [('country_iso2', PK), ('country', ''), ('continent', ''), ('region_group', FK), ('+ 2 more columns', '')])
card('dim_employment_type', 'c', 'dim', 'N rows · dimension', [('employment_type_std', PK), ('label', ''), ('sort_order', '')])
card('dim_work_mode', 'c', 'dim', 'N rows · dimension', [('work_mode', PK), ('label', ''), ('sort_order', '')])
card('Date', 'c', 'dim', 'calculated table · marked as the date table', [('Date', PK), ('Year', ''), ('Month', ''), ('Week', ''), ('Week Start', ''), ('+ 6 more columns', '')])
# left
card('pipeline_run', 'l', 'log', 'N rows · run log, one row per source per run date', [('run_date', FK), ('source', FK), ('status', ''), ('+ 3 more columns', '')])
card('gate_results', 'l', 'log', 'quality gates, every stored day', [('run_date', FK), ('source', FK), ('gate', ''), ('scope', ''), ('passed', ''), ('detail', '')])
# the day index the Date table starts from: one row per day whose course tables the archive rebuilt, no measure on it
card('course_day', 'l', 'log', 'the days the archive rebuilt the course tables for', [('run_date', FK), ('courses', '')])
card('mart_country_coverage', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('source', FK), ('country_method', ''), ('unresolved_reason', ''), ('jobs', '')])
card('mart_source_region', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('source', FK), ('region_group', FK), ('source_kind', ''), ('jobs', '')])
card('mart_country_summary', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('country_iso2', FK), ('country', ''), ('jobs', ''), ('+ 3 more columns', '')])
card('mart_country_reach', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('country_iso2', FK), ('country', ''), ('single_jobs', ''), ('listed_country_mentions', ''), ('+ 1 more columns', '')])
card('mart_source_country', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('source', FK), ('country_iso2', FK), ('jobs', '')])
card('mart_job_mix', 'l', 'mart', 'N rows · mart', [('run_date', FK), ('employment_type_std', FK), ('work_mode', FK), ('source_kind', ''), ('jobs', '')])
# right
card('skill_daily', 'r', 'mart', headline.history_label(), [('run_date', FK), ('skill_id', FK), ('skill', ''), ('demand_share', ''), ('supply_share', ''), ('+ 4 more columns', '')])
card('mart_source_family', 'r', 'mart', 'N rows · mart', [('run_date', FK), ('source', FK), ('role_family', FK), ('source_kind', ''), ('jobs', '')])
card('mart_source_family_skill', 'r', 'mart', 'N rows · mart', [('run_date', FK), ('source', FK), ('role_family', FK), ('skill_id', FK), ('jobs', '')])
card('fact_course_skill', 'r', 'bridge', 'N rows · bridge', [('run_date', FK), ('course_key', FK), ('skill_id', FK)])
card('mart_skill_gap', 'r', 'mart', 'N rows · mart (one row per skill)', [('run_date', FK), ('skill_id', FK), ('skill', ''), ('jobs', ''), ('courses', ''), ('gap_index', ''), ('+ 5 more columns', '')])
card('mart_family_skill_gap', 'r', 'mart', 'N rows · mart', [('run_date', FK), ('role_family', FK), ('skill_id', FK), ('skill', ''), ('jobs', ''), ('gap_index', ''), ('+ 6 more columns', '')])
card('mart_family_summary', 'r', 'mart', 'N rows · mart (one row per family)', [('run_date', FK), ('role_family', FK), ('jobs_all_sources', ''), ('jobs_unfiltered_feed', ''), ('+ 3 more columns', '')])
card('fact_family_path', 'r', 'mart', 'N rows · coverage path', [('run_date', FK), ('role_family', FK), ('course_key', FK), ('step', ''), ('title', ''), ('+ 6 more columns', '')])
card('mart_country_skill_gap', 'r', 'mart', 'N rows · mart', [('run_date', FK), ('country_iso2', FK), ('skill_id', FK), ('skill', ''), ('jobs', ''), ('gap_index', ''), ('+ 7 more columns', '')])
from model_rels import RELS, CALC_RELS, AGG_RELS, HISTORY_TABLES
import csv as _csv, datetime as _dt
_d = max(r['run_date'] for r in _csv.DictReader(open(Path(__file__).resolve().parents[2] / 'data' / 'history' / 'skill_daily.csv', encoding='utf-8')))
RUN_LABEL = (lambda x: f'{x.day} {x:%b %Y}')(_dt.date.fromisoformat(_d))   # the latest day in the history, never typed
assert len(RELS) == N_RELS and {r[2] for r in CALC_RELS} == set(HISTORY_TABLES) | {'skill_daily', 'pipeline_run'}, \
    (len(RELS), sorted({r[2] for r in CALC_RELS} ^ (set(HISTORY_TABLES) | {'skill_daily', 'pipeline_run'})))   # one Date edge per history table, never a typed count
# Every table the contract declares gets a card, drawn from the contract. A table added to the model used to break this
# drawing, and the documents step is continue-on-error, so the break was easy to miss and the diagram silently kept an
# older shape. A card is now built for any table the hand-written list above does not name.
for _t in list(CONTRACT) + list(_MODEL.get('published_aggregates', {})):
    if _t in cards:
        continue
    _cols = list((CONTRACT.get(_t) or _MODEL['published_aggregates'][_t])['columns'])
    if 'run_date' in _cols:                      # every history table's Date edge lands on this column
        _cols.remove('run_date'); _cols.insert(0, 'run_date')
    _rows = [(c, '') for c in _cols[:4]] + ([('+ more columns', '')] if len(_cols) > 4 else [])
    card(_t, 'r', 'log' if _t == 'published_manifest' else 'mart', 'N rows · table', _rows)
rels = RELS + AGG_RELS + CALC_RELS
XC, XL, XR, TOP, GAP = 800, 60, 1530, 130, 30
y = TOP
for n, c in cards.items():
    if c['side'] == 'c': c['x'], c['y'] = XC, y; y += c['h'] + GAP
CB = y
for side, x in (('l', XL), ('r', XR)):
    items = []
    for n, c in cards.items():
        if c['side'] != side: continue
        ps = []
        for a, ak, b, bk, _ in rels:
            if b == n and cards[a]['side'] == 'c':
                ca = cards[a]; ps.append(ca['y'] + HH + [r[0] for r in ca['rows']].index(ak) * RH + RH / 2)
        items.append(((sum(ps) / len(ps) - c['h'] / 2) if ps else 1e9, n))
    items.sort(); cur = TOP
    for want, n in items:
        c = cards[n]; c['x'] = x; c['y'] = cur if want >= 1e9 else max(cur, want); cur = c['y'] + c['h'] + GAP
    CB = max(CB, cur)
def rowy(n, k):
    c = cards[n]; names = [r[0] for r in c['rows']]
    # a column a card does not list (a wide table truncated to four rows) lands on its first row rather than breaking
    # the drawing: the edge is still drawn, and the card's '+ N more columns' row says the column exists
    return c['y'] + HH + (names.index(k) if k in names else 0) * RH + RH / 2
def html_card(n):
    c = cards[n]; col = KIND[c['kind']]; rows = ''
    for r in c['rows']:
        tag = f'<em class="{r[1].lower()}">{r[1]}</em>' if r[1] else ''
        rows += f'<div class="r{" more" if r[0].startswith("+") else ""}"><span>{r[0]}</span>{tag}</div>'
    return (f'<div class="t" style="left:{c["x"]}px;top:{c["y"]}px;width:{c["w"]}px;height:{c["h"]}px;border-color:{col}">'
            f'<div class="th" style="background:{col}"><b>{n}</b><i>{c["n"]}</i></div>{rows}</div>')
PAL = {'dim_skill': '#0B57D0', 'dim_role_family': '#C77D0A', 'dim_source': '#12A38F', 'dim_country': '#D1495B', 'dim_country_region': '#7A4FD0', 'dim_source_region': '#9B6BE8',
       'dim_employment_type': '#2D8F3E', 'dim_work_mode': '#1B7F9E', 'stg_course': '#5B3FB5', 'dim_catalog': '#0B57D0', 'Date': '#B5307A', 'dim_course': '#5B3FB5'}
svg = ''
for a, ak, b, bk, card_ in rels:
    ca, cb = cards[a], cards[b]; col = PAL[a]; y1, y2 = rowy(a, ak), rowy(b, bk)
    if ca['side'] == 'c' and cb['side'] == 'c':   # centre to centre, down the left side of the column
        x1 = x2 = XC; dx = 40
        svg += f'<path d="M{x1},{y1} C{x1-dx-30},{y1} {x2-dx-30},{y2} {x2},{y2}" fill="none" stroke="{col}" stroke-width="2.4" opacity=".9"/>'
        lx1, lx2, s1, s2 = x1 - 18, x2 - 18, -1, -1
    else:
        side = cb['side']
        x1 = ca['x'] + ca['w'] if side == 'r' else ca['x']
        x2 = cb['x'] if side == 'r' else cb['x'] + cb['w']
        if ca['side'] != 'c': x1, x2 = x2, x1
        d = (x2 - x1) * .5
        svg += f'<path d="M{x1},{y1} C{x1+d},{y1} {x2-d},{y2} {x2},{y2}" fill="none" stroke="{col}" stroke-width="2.4" opacity=".9"/>'
        s = 1 if x2 > x1 else -1
        lx1, lx2 = x1 + s * 12, x2 - s * 12
    svg += f'<circle cx="{x1}" cy="{y1}" r="4" fill="{col}"/><circle cx="{x2}" cy="{y2}" r="4" fill="{col}"/>'
    dy = 20 if (ca['side'] == 'c' and cb['side'] == 'c') else -6   # centre-to-centre labels sit below the dot so they do not meet the side lines
    svg += f'<text x="{lx1}" y="{y1+dy}" font-size="14" font-weight="800" fill="{col}" text-anchor="middle">1</text>'
    svg += f'<text x="{lx2}" y="{y2+dy}" font-size="14" font-weight="800" fill="{col}" text-anchor="middle">{card_}</text>'
H = int(max(CB, y) + 150)
leg = ''.join(f'<span class="sw" style="background:{KIND[k]}"></span>{t} &nbsp; ' for k, t in (('dim', 'Dimension'), ('course', 'Course table'), ('bridge', 'Bridge'), ('mart', 'Mart'), ('log', 'Run log')))
html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:InterV;src:url('file:///home/sandbox/fonts/inter.ttf');font-weight:100 900}}
*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1920px;height:{H}px;overflow:hidden;font-family:InterV,sans-serif;color:#0F2447}}
body{{background-color:#EFF4FB;background-image:linear-gradient(rgba(11,87,208,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(11,87,208,.045) 1px,transparent 1px);background-size:32px 32px;position:relative}}
.bar{{position:absolute;left:0;top:0;width:1920px;height:94px;background:linear-gradient(100deg,#0A2A55,#0B3A78 55%,#0B57D0 130%);display:flex;align-items:center;padding:0 60px;color:#fff}}
.bar h1{{font-size:32px;font-weight:700;letter-spacing:-.6px}}.bar span{{margin-left:auto;font-size:15px;color:#C9DAF5}}
.t{{position:absolute;background:#fff;border:1.5px solid;border-radius:8px;box-shadow:0 1px 4px rgba(15,36,71,.08);overflow:hidden}}
.th{{height:{HH}px;color:#fff;padding:0 14px;display:flex;flex-direction:column;justify-content:center}}.th b{{font-size:16px;font-weight:700}}.th i{{font-style:normal;font-size:11px;opacity:.85;margin-top:1px}}
.r{{height:{RH}px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;font-size:13.5px;border-top:1px solid #EEF3FA}}.r.more{{color:#7A8CAC;font-style:italic}}
.r em{{font-style:normal;font-size:10px;font-weight:800;letter-spacing:1px;border-radius:4px;padding:2px 7px}}.r em.pk{{background:#E6EFFD;color:{BLUE}}}.r em.fk{{background:#FFF4DC;color:#9A6A06}}
.g{{position:absolute;top:104px;font-size:12px;letter-spacing:1.6px;font-weight:800;color:#51658A}}
.foot{{position:absolute;left:60px;right:60px;bottom:16px;font-size:13px;line-height:1.55;color:#34496F}}.foot b{{color:#0F2447}}
.sw{{display:inline-block;width:14px;height:10px;border-radius:2px;margin:0 6px 0 0;vertical-align:middle}}
</style></head><body><div class="bar"><h1>Data model · the {len(cards)-1} published tables + Date</h1><span>{len(rels)} relationships ({len(RELS)+len(AGG_RELS)} between the tables + {len(CALC_RELS)} from Date, one per history table) · every one is one-to-many, single direction · pipeline_run has none · run of {RUN_LABEL}</span></div>
<div class="g" style="left:{XL}px">MARTS AND LOGS</div><div class="g" style="left:{XC}px">DIMENSIONS (THE ONE SIDE)</div><div class="g" style="left:{XR}px">MARTS, BRIDGE AND PATHS</div>
<svg style="position:absolute;left:0;top:0" width="1920" height="{H}">{svg}</svg>
{''.join(html_card(n) for n in cards)}
<div class="foot">{leg}<br><b>Line labels:</b> 1 = the unique key on the dimension side, * = many rows on the mart side (mart_skill_gap, mart_family_summary, mart_country_summary and mart_country_reach hold one row per key but are still declared one-to-many, so Power BI never filters both ways). All filters run from the dimension to the mart, single direction. Region is two dimensions: dim_country_region (3 values) filters countries, dim_source_region (5 values) filters mart_source_region.<br>
<b>Course to skill:</b> fact_course_skill is the bridge, so a skill filters the courses that teach it through stg_course. <b>Role family to skill</b> runs through mart_family_skill_gap (role_family and skill_id). dim_skill[family] is a skill family (database, cloud, soft), a different list from role families, so there is no line between them.<br>
<b>Logs:</b> gate_results joins dim_source on source; pipeline_run is a run log with its own source column and no dimension relationship, so a slicer on it cannot filter dim_source. Gate rows that cover everything ("all") have a blank source, so no source filters them. Both pipeline_run and gate_results relate to the Date table on run_date, so a date filter returns that day's sources and that day's gates. <b>Stored days:</b> the calculated Date table is built from skill_daily[run_date] and relates to the run_date of every history table (skill_daily and the marts and facts the pages plot), so a date filter returns that day's rows. Every table but skill_daily also keeps its dimension keys, so a skill or family slicer still applies on any stored day.</div>
</body></html>'''
(OUT / 'model-full.html').write_text(html)
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', f'--window-size=1920,{H}',
                f'--screenshot={OUT / "model-full.png"}', f'file://{OUT / "model-full.html"}'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import png_opt                                   # a 256-colour palette holds a flat diagram: 60-68% fewer
png_opt.shrink(OUT / 'model-full.png')                 # bytes. Before the stamp: Pillow would drop the tEXt chunk
import check_diagram as _C                      # the stamp lives with the checks, so writer and reader cannot drift
_C.stamp(OUT / 'model-full.png', html.encode(), key=b'html-sha256')
print('ok', H)
