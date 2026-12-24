"""Renders the page 1 data model diagram to docs/assets/powerbi/new/model-page1.png. python pipeline/model/render_model1.py"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import subprocess
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent)); import headline
import os
OUT = Path(os.environ.get('ASSET_OUT') or (Path(__file__).resolve().parents[2] / 'docs' / 'assets' / 'powerbi' / 'new'))
OUT.mkdir(parents=True, exist_ok=True)
RH, HH, W = 26, 40, 330
BLUE, NAVY, TEAL, GREY = '#0B57D0', '#0A2A55', '#12A38F', '#6A7C9C'
cards = {}  # name -> dict
def card(name, x, y, rows, kind, rowsn, w=W, note=None):
    rowsn = headline.row_label(name, rowsn)   # row counts come from the exports
    cards[name] = dict(x=x, y=y, rows=rows, kind=kind, n=rowsn, w=w, note=note)
def rowy(name, key):
    c = cards[name]; i = [r[0] for r in c['rows']].index(key)
    return c['y'] + HH + i * RH + RH / 2
def html_card(name):
    c = cards[name]; col = {'dim': BLUE, 'mart': NAVY, 'measure': TEAL, 'free': GREY}[c['kind']]
    rows = ''
    for r in c['rows']:
        tag = ''
        if len(r) > 1 and r[1]: tag = f'<em class="{r[1].lower()}">{r[1]}</em>'
        more = r[0].startswith('+')
        rows += f'<div class="r{" more" if more else ""}"><span>{r[0]}</span>{tag}</div>'
    h = HH + len(c['rows']) * RH
    note = f'<div class="note" style="position:absolute;left:{c["x"]}px;top:{c["y"] + h + 8}px;width:{c["w"]}px">{c["note"]}</div>' if c['note'] else ''
    return (f'<div class="t" style="left:{c["x"]}px;top:{c["y"]}px;width:{c["w"]}px;height:{h}px;border-color:{col}">'
            f'<div class="th" style="background:{col}"><b>{name}</b><i>{c["n"]}</i></div>{rows}</div>' + note)
PK, FK = 'PK', 'FK'
card('dim_country', 60, 170, [('country_iso2', PK), ('country', ''), ('continent', ''), ('un_region', ''), ('un_subregion', ''), ('region_group', '')], 'dim', 'N rows · dimension')
card('dim_source', 60, 440, [('source', PK), ('source_name', ''), ('kind', ''), ('source_url', ''), ('license_terms', ''), ('access', '')], 'dim', 'N rows · dimension')
card('dim_skill', 60, 730, [('skill_id', PK), ('skill', ''), ('family', ''), ('is_soft_skill', ''), ('origin', '')], 'dim', 'N rows · dimension', note='No relationship on page 1. Read by [Skills Tracked].')
card('mart_country_summary', 620, 150, [('country_iso2', FK), ('country', ''), ('jobs', ''), ('named_jobs', ''), ('place_jobs', ''), ('share_of_placed_jobs', ''), ('share_of_all_jobs', '')], 'mart', 'N rows · mart')
card('mart_country_coverage', 620, 400, [('source', FK), ('country_method', ''), ('unresolved_reason', ''), ('jobs', '')], 'mart', 'N rows · mart')
card('mart_source_region', 620, 570, [('source', FK), ('source_kind', ''), ('region_group', ''), ('jobs', '')], 'mart', 'N rows · mart')
card('stg_course', 620, 740, [('course_key', PK), ('source', FK), ('title', ''), ('provider', ''), ('source_name', ''), ('is_free', ''), ('price_usd', ''), ('+ 14 more columns', '')], 'mart', 'N rows · catalogue')
card('mart_skill_gap', 1050, 190, [('skill_id', ''), ('skill', ''), ('is_soft_skill', ''), ('jobs', ''), ('courses', ''), ('demand_share', ''), ('supply_share', ''), ('gap_index', ''), ('+ 3 more columns', '')], 'mart', 'N rows · mart', w=380)
card('mart_family_summary', 1050, 510, [('role_family', ''), ('jobs_all_sources', ''), ('jobs_unfiltered_feed', ''), ('usd_salary_jobs', ''), ('+ 3 more columns', '')], 'mart', 'N rows · mart', w=380)
card('gate_results', 1470, 190, [('run_date', ''), ('gate', ''), ('scope', ''), ('passed', ''), ('detail', '')], 'mart', 'N rows · quality', w=380)
card('pipeline_run', 1470, 390, [('run_date', ''), ('source', ''), ('records_clean', ''), ('status', ''), ('+ 3 more columns', '')], 'mart', 'N rows · run log', w=380)
card('Measures', 1050, 800, [('Jobs · Courses · Free Share', ''), ('Skills Tracked · Role Families', ''), ('Placed / Unplaced / Several Country Jobs', ''), ('Skill Job / Course Mentions · Gap Signal', ''), ('Over-represented Skills · Ranked Skills', ''), ('Source Share · Salary Coverage % · Insights', '')], 'measure', 'measures only · no data columns', w=380)
card('Blocked Catalogs', 1470, 800, [('catalog · reason · status', '')], 'free', 'DAX table · no relationships', w=380)
card('Top N / Metric', 1470, 900, [('Top N value · Metric field parameter', '')], 'free', 'DAX parameters · no relationships', w=380)
rels = [('dim_country', 'country_iso2', 'mart_country_summary', 'country_iso2'),
        ('dim_source', 'source', 'mart_country_coverage', 'source'),
        ('dim_source', 'source', 'mart_source_region', 'source'),
        ('dim_source', 'source', 'stg_course', 'source')]
svg = ''
trunk = {'dim_country': 520, 'dim_source': 500}
for a, ak, b, bk in rels:
    x1 = cards[a]['x'] + cards[a]['w']; y1 = rowy(a, ak); x2 = cards[b]['x']; y2 = rowy(b, bk); mx = trunk[a]
    svg += f'<path d="M{x1},{y1} L{mx},{y1} L{mx},{y2} L{x2},{y2}" fill="none" stroke="{BLUE}" stroke-width="2.2"/>'
    svg += f'<polygon points="{x2-9},{y2-5} {x2},{y2} {x2-9},{y2+5}" fill="{BLUE}"/>'
    svg += f'<text x="{x1+8}" y="{y1-7}" font-size="14" font-weight="800" fill="{BLUE}">1</text><text x="{x2-26}" y="{y2-8}" font-size="15" font-weight="800" fill="{BLUE}">*</text>'
    px = (mx + x2) / 2
    svg += f'<rect x="{px-46}" y="{y2-12}" width="84" height="22" rx="11" fill="#fff" stroke="{BLUE}"/><text x="{px-4}" y="{y2+3}" font-size="11.5" font-weight="700" fill="{NAVY}" text-anchor="middle">1:* Single</text>'
svg += f'<circle cx="{trunk["dim_source"]}" cy="{rowy("dim_source","source")}" r="4" fill="{BLUE}"/>'
N_LOADED = sum(1 for c in cards.values() if c['kind'] in ('dim', 'mart'))
N_MEASURES = sum(1 for c in cards.values() if c['kind'] == 'measure')
H = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:InterV;src:url('file:///home/sandbox/fonts/inter.ttf');font-weight:100 900}}
*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1920px;height:1080px;overflow:hidden;font-family:InterV,sans-serif;color:#0F2447}}
body{{background-color:#EFF4FB;background-image:linear-gradient(rgba(11,87,208,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(11,87,208,.045) 1px,transparent 1px);background-size:32px 32px;position:relative}}
.bar{{position:absolute;left:0;top:0;width:1920px;height:94px;background:linear-gradient(100deg,#0A2A55,#0B3A78 55%,#0B57D0 130%);display:flex;align-items:center;padding:0 60px;color:#fff}}
.bar h1{{font-size:32px;font-weight:700;letter-spacing:-.6px}}.bar span{{margin-left:auto;font-size:15px;color:#C9DAF5}}
.t{{position:absolute;background:#fff;border:1.5px solid;border-radius:8px;box-shadow:0 1px 4px rgba(15,36,71,.08);overflow:hidden}}
.th{{height:{HH}px;color:#fff;padding:0 14px;display:flex;flex-direction:column;justify-content:center}}.th b{{font-size:16px;font-weight:700}}.th i{{font-style:normal;font-size:11px;opacity:.8;margin-top:1px}}
.r{{height:{RH}px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;font-size:13.5px;border-top:1px solid #EEF3FA}}.r.more{{color:#7A8CAC;font-style:italic}}
.r em{{font-style:normal;font-size:10px;font-weight:800;letter-spacing:1px;border-radius:4px;padding:2px 7px}}.r em.pk{{background:#E6EFFD;color:{BLUE}}}.r em.fk{{background:#FFF4DC;color:#9A6A06}}
.note{{font-size:12px;color:#51658A;font-style:italic}}
.g{{position:absolute;font-size:12px;letter-spacing:1.6px;font-weight:800;color:#51658A}}.box{{position:absolute;border:1.5px dashed #9FB2D1;border-radius:12px}}
.leg{{position:absolute;left:60px;top:945px;width:520px;background:#fff;border:1px solid #D3DEEE;border-radius:8px;padding:12px 16px;font-size:12.5px;line-height:1.9}}.leg b{{font-size:11px;letter-spacing:1.4px;color:#51658A}}
.sw{{display:inline-block;width:14px;height:10px;border-radius:2px;margin-right:7px;vertical-align:middle}}
.cap{{position:absolute;left:620px;bottom:18px;font-size:12.5px;color:#51658A;width:1250px}}.cap b{{color:#0F2447}}
</style></head><body><div class="bar"><h1>Data model · Page 1 (Overview)</h1><span>{N_LOADED} tables loaded · {len(rels)} relationships · {N_MEASURES} measures table</span></div>
<div class="g" style="left:60px;top:120px">DIMENSIONS · FILTER THE TABLES ON THEIR RIGHT</div>
<div class="g" style="left:620px;top:120px">FACT AND MART TABLES · FILTERED BY A DIMENSION</div>
<div class="g" style="left:1050px;top:120px">STAND-ALONE MARTS · NO RELATIONSHIPS</div>
<div class="box" style="left:1030px;top:148px;width:840px;height:640px"></div>
<div class="g" style="left:1050px;top:776px;background:#EFF4FB;padding:0 8px;margin-left:-8px;display:none"></div>
<div class="g" style="left:1050px;top:768px">MEASURES AND DAX-ONLY TABLES</div>
<svg style="position:absolute;left:0;top:0" width="1920" height="1080">{svg}</svg>
{''.join(html_card(n) for n in cards)}
<div class="leg"><b>LEGEND</b><br><span class="sw" style="background:{BLUE}"></span>Dimension &nbsp;<span class="sw" style="background:{NAVY}"></span>Mart or catalogue table &nbsp;<span class="sw" style="background:{TEAL}"></span>Measures only<br><span class="sw" style="background:{GREY}"></span>DAX table, no relationship &nbsp;<em style="font-style:normal;background:#E6EFFD;color:{BLUE};font-size:10px;font-weight:800;padding:2px 6px;border-radius:4px">PK</em> key &nbsp;<em style="font-style:normal;background:#FFF4DC;color:#9A6A06;font-size:10px;font-weight:800;padding:2px 6px;border-radius:4px">FK</em> foreign key<br><svg width="46" height="12" style="vertical-align:middle"><path d="M0,6 L36,6" stroke="{BLUE}" stroke-width="2.2"/><polygon points="36,1 46,6 36,11" fill="{BLUE}"/></svg> One to many, single direction: dimension (1) filters table (*)</div>
<div class="cap"><b>Model for page 1.</b> Run of {headline.run_label()} · row counts as loaded · stg_course shown without the description column · job-level tables (stg_job, fact_job_skill) are not part of this load and [Total Jobs] reads mart_source_region.</div>
</body></html>'''
(OUT / 'model-page1.html').write_text(H)
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', '--window-size=1920,1080',
                f'--screenshot={OUT / "model-page1.png"}', f'file://{OUT / "model-page1.html"}'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import png_opt                                   # a 256-colour palette holds a flat diagram: 60-68% fewer
png_opt.shrink(OUT / 'model-page1.png')                 # bytes. Before the stamp: Pillow would drop the tEXt chunk
import check_diagram as _C                      # the stamp lives with the checks, so writer and reader cannot drift
_C.stamp(OUT / 'model-page1.png', H.encode(), key=b'html-sha256')
print('ok')
