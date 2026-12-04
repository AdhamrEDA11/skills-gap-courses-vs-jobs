"""Renders the full data model diagram (22 tables, 23 relationships) to docs/assets/powerbi/new/model-full.png. python pipeline/render_model_full.py"""
import subprocess
from pathlib import Path
OUT = Path(__file__).resolve().parents[1] / 'docs' / 'assets' / 'powerbi' / 'new'; OUT.mkdir(parents=True, exist_ok=True)
RH, HH = 26, 40
BLUE, NAVY, TEAL, GREY, AMB = '#0B57D0', '#0A2A55', '#12A38F', '#6A7C9C', '#C77D0A'
KIND = {'dim': BLUE, 'mart': NAVY, 'bridge': TEAL, 'course': '#5B3FB5', 'log': GREY}
cards = {}
def card(name, side, kind, n, rows):
    cards[name] = dict(side=side, kind=kind, n=n, rows=rows, w=330 if side != 'c' else 320, h=HH + RH * len(rows))
PK, FK = 'PK', 'FK'
# centre: dimensions and the course table
card('dim_source', 'c', 'dim', '12 rows · dimension', [('source', PK), ('source_name', ''), ('kind', ''), ('+ 3 more columns', '')])
card('stg_course', 'c', 'course', '8,007 rows · course table', [('course_key', PK), ('source', FK), ('title', ''), ('+ 18 more columns', '')])
card('dim_skill', 'c', 'dim', '181 rows · dimension', [('skill_id', PK), ('skill', ''), ('family', ''), ('is_soft_skill', ''), ('origin', '')])
card('dim_role_family', 'c', 'dim', '15 rows · dimension', [('role_family', PK), ('is_unclassified', '')])
card('dim_region', 'c', 'dim', '5 rows · dimension', [('region_group', PK)])
card('dim_country', 'c', 'dim', '235 rows · dimension', [('country_iso2', PK), ('country', ''), ('continent', ''), ('region_group', FK), ('+ 2 more columns', '')])
card('dim_employment_type', 'c', 'dim', '8 rows · dimension', [('employment_type_std', PK), ('label', ''), ('sort_order', '')])
card('dim_work_mode', 'c', 'dim', '4 rows · dimension', [('work_mode', PK), ('label', ''), ('sort_order', '')])
# left
card('pipeline_run', 'l', 'log', '12 rows · run log', [('run_date', ''), ('source', FK), ('status', ''), ('+ 3 more columns', '')])
card('gate_results', 'l', 'log', '80 rows · quality gates', [('run_date', ''), ('source', FK), ('gate', ''), ('scope', ''), ('passed', ''), ('detail', '')])
card('mart_country_coverage', 'l', 'mart', '42 rows · mart', [('source', FK), ('country_method', ''), ('unresolved_reason', ''), ('jobs', '')])
card('mart_source_region', 'l', 'mart', '26 rows · mart', [('source', FK), ('region_group', FK), ('source_kind', ''), ('jobs', '')])
card('mart_country_summary', 'l', 'mart', '92 rows · mart', [('country_iso2', FK), ('country', ''), ('jobs', ''), ('+ 4 more columns', '')])
card('mart_country_reach', 'l', 'mart', '233 rows · mart', [('country_iso2', FK), ('country', ''), ('single_jobs', ''), ('listed_jobs', ''), ('+ 2 more columns', '')])
card('mart_job_mix', 'l', 'mart', '34 rows · mart', [('employment_type_std', FK), ('work_mode', FK), ('source_kind', ''), ('jobs', '')])
# right
card('mart_source_family', 'r', 'mart', '103 rows · mart', [('source', FK), ('role_family', FK), ('source_kind', ''), ('jobs', '')])
card('fact_course_skill', 'r', 'bridge', '7,642 rows · bridge', [('course_key', FK), ('skill_id', FK)])
card('mart_skill_gap', 'r', 'mart', '181 rows · mart (1 to 1 with dim_skill)', [('skill_id', FK), ('skill', ''), ('jobs', ''), ('courses', ''), ('gap_index', ''), ('+ 6 more columns', '')])
card('mart_family_skill_gap', 'r', 'mart', '2,263 rows · mart', [('role_family', FK), ('skill_id', FK), ('skill', ''), ('jobs', ''), ('gap_index', ''), ('+ 7 more columns', '')])
card('mart_family_summary', 'r', 'mart', '15 rows · mart (1 to 1 with dim_role_family)', [('role_family', FK), ('all_jobs', ''), ('feed_jobs', ''), ('+ 4 more columns', '')])
card('fact_family_path', 'r', 'mart', '36 rows · learning path', [('role_family', FK), ('course_key', FK), ('step', ''), ('title', ''), ('+ 7 more columns', '')])
card('mart_country_skill_gap', 'r', 'mart', '4,172 rows · mart', [('country_iso2', FK), ('skill_id', FK), ('skill', ''), ('jobs', ''), ('gap_index', ''), ('+ 8 more columns', '')])
rels = [('dim_skill','skill_id','mart_skill_gap','skill_id','1'),('dim_skill','skill_id','fact_course_skill','skill_id','*'),
('stg_course','course_key','fact_course_skill','course_key','*'),('dim_skill','skill_id','mart_family_skill_gap','skill_id','*'),
('dim_skill','skill_id','mart_country_skill_gap','skill_id','*'),('dim_role_family','role_family','mart_family_skill_gap','role_family','*'),
('dim_role_family','role_family','mart_family_summary','role_family','1'),('dim_role_family','role_family','mart_source_family','role_family','*'),
('dim_role_family','role_family','fact_family_path','role_family','*'),('stg_course','course_key','fact_family_path','course_key','*'),
('dim_source','source','stg_course','source','*'),('dim_source','source','mart_source_family','source','*'),
('dim_source','source','mart_source_region','source','*'),('dim_source','source','mart_country_coverage','source','*'),
('dim_source','source','pipeline_run','source','1'),('dim_source','source','gate_results','source','*'),
('dim_region','region_group','dim_country','region_group','*'),('dim_region','region_group','mart_source_region','region_group','*'),
('dim_country','country_iso2','mart_country_summary','country_iso2','1'),('dim_country','country_iso2','mart_country_reach','country_iso2','1'),
('dim_country','country_iso2','mart_country_skill_gap','country_iso2','*'),('dim_employment_type','employment_type_std','mart_job_mix','employment_type_std','*'),
('dim_work_mode','work_mode','mart_job_mix','work_mode','*')]
assert len(rels) == 23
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
        items.append((sum(ps) / len(ps) - c['h'] / 2, n))
    items.sort(); cur = TOP
    for want, n in items:
        c = cards[n]; c['x'] = x; c['y'] = max(cur, want); cur = c['y'] + c['h'] + GAP
    CB = max(CB, cur)
def rowy(n, k): c = cards[n]; return c['y'] + HH + [r[0] for r in c['rows']].index(k) * RH + RH / 2
def html_card(n):
    c = cards[n]; col = KIND[c['kind']]; rows = ''
    for r in c['rows']:
        tag = f'<em class="{r[1].lower()}">{r[1]}</em>' if r[1] else ''
        rows += f'<div class="r{" more" if r[0].startswith("+") else ""}"><span>{r[0]}</span>{tag}</div>'
    return (f'<div class="t" style="left:{c["x"]}px;top:{c["y"]}px;width:{c["w"]}px;height:{c["h"]}px;border-color:{col}">'
            f'<div class="th" style="background:{col}"><b>{n}</b><i>{c["n"]}</i></div>{rows}</div>')
PAL = {'dim_skill': '#0B57D0', 'dim_role_family': '#C77D0A', 'dim_source': '#12A38F', 'dim_country': '#D1495B', 'dim_region': '#7A4FD0',
       'dim_employment_type': '#2D8F3E', 'dim_work_mode': '#1B7F9E', 'stg_course': '#5B3FB5'}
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
</style></head><body><div class="bar"><h1>Data model · all 22 tables</h1><span>23 relationships · every one is one-to-many or one-to-one on a unique key · run of 4 Dec 2026</span></div>
<div class="g" style="left:{XL}px">MARTS AND LOGS</div><div class="g" style="left:{XC}px">DIMENSIONS (THE ONE SIDE)</div><div class="g" style="left:{XR}px">MARTS, BRIDGE AND PATHS</div>
<svg style="position:absolute;left:0;top:0" width="1920" height="{H}">{svg}</svg>
{''.join(html_card(n) for n in cards)}
<div class="foot">{leg}<br><b>Line labels:</b> 1 = the unique key on the dimension side, * = many rows on the mart side (1 on both ends is a one-to-one: mart_skill_gap, mart_family_summary, mart_country_summary, mart_country_reach, pipeline_run to dim_source). All filters run from the dimension to the mart, single direction.<br>
<b>Course to skill:</b> fact_course_skill is the bridge, so a skill filters the courses that teach it through stg_course. <b>Role family to skill</b> runs through mart_family_skill_gap (role_family and skill_id). dim_skill[family] is a skill family (database, cloud, soft), a different list from role families, so there is no line between them.<br>
<b>Logs:</b> gate_results and pipeline_run join dim_source on source. Gate rows that cover everything ("all") have a blank source, so no source filters them. run_date is not linked: no other table carries a date, so a date table would have nothing to filter.</div>
</body></html>'''
(OUT / 'model-full.html').write_text(html)
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', f'--window-size=1920,{H}',
                f'--screenshot={OUT / "model-full.png"}', f'file://{OUT / "model-full.html"}'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('ok', H)
