"""Builds docs/Analysis-and-Design.pdf: the whole project as one continuous document.

  python pipeline/docs/build_master.py            rebuild when a source document or the style changed
  python pipeline/docs/build_master.py --force    rebuild anyway

Reading order: cover, one dashboard page with the figures and the data flow diagram, the one-page project
summary in prose, one contents page with real page
numbers, then four parts, each opened by a divider page. The per-document PDFs are still built by
build_docs.py from the same markdown, which stays the source of truth.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys,hashlib,html,re,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML

ROOT=B.ROOT; DOCS_DIR=B.DOCS_DIR; PDF_DIR=B.PDF_DIR; CSS=B.CSS
OUT=PDF_DIR/'Analysis-and-Design.pdf'
PROJECT=B.PROJECT

SUMMARY='project/00_summary.md'
PARTS=[
 ('Project definition','#c97a10',
  'What the project is for, what it must do, how it is run, and what its data cannot say.',
  ['project/01_introduction.md','project/02_scope.md','project/03_stakeholders.md','project/04_requirements.md',
   'project/05_methodology.md','project/06_planning.md','project/07_source_mapping.md','project/08_kpis.md',
   'project/09_assumptions_limitations.md','project/10_glossary.md','project/11_operations.md']),
 ('Analysis and design','#1f6fd1',
  'The question, the sources and their terms, the eight pages, the architecture and the warehouse.',
  ['analysis-design/01_system_concept.md','analysis-design/02_target_question.md','analysis-design/03_source_register.md',
   'analysis-design/04_dashboard_pages.md','analysis-design/05_architecture.md','analysis-design/06_data_model.md']),
 ('Build phases','#12a38f',
  'The phases in order, what each one did and how it was checked, and what each quality gate covers.',
  ['phases/01_phase_plan.md','phases/02_phase_writeups.md','phases/03_quality_gate_results.md']),
 ('Reference','#7b4fc9',
  'Every table and view of the warehouse, generated from the live database.',
  ['reference/data_dictionary.md']),
]
DIVIDER_CSS="""
.partdiv{break-before:page;padding-top:74mm}
.partdiv .pnum{font-size:8.4pt;letter-spacing:.18em;text-transform:uppercase;color:var(--mute);font-weight:700;string-set:docnum content()}
.partdiv .rule{height:2.6mm;width:44mm;background:var(--accent);border-radius:1mm;margin:4.4mm 0 6mm 0}
.partdiv h1{font-size:29pt;line-height:1.1;color:var(--navy);margin:0 0 5mm 0;border:0;padding:0;string-set:doctitle content()}
.partdiv p{font-size:10.6pt;color:var(--mute);max-width:132mm;line-height:1.55;margin:0}
.partdiv .meta{font-size:8.4pt;color:var(--mute);margin-top:10mm;letter-spacing:.04em}
"""

def load(key):
    path=DOCS_DIR/key
    text,title,purpose,body,heads=B.parse(path)
    if B.refresh_md_toc(path,text,heads): pass
    return dict(group='master',title=title,purpose=purpose,body=body,heads=heads,
                hash=hashlib.sha256((body+title+purpose).encode()).hexdigest()[:12])

# ---- headline figures for the cover and the opening page -------------------------------------
# The master must describe the same run as the site, so the figures are read at build time: the
# warehouse when it is there (daily.yml, right after the notebooks), else the committed exports,
# whichever carries the later run date. SNAP below is only the last resort for a tree without
# either. The hand-written prose in the markdown keeps its own dated numbers.
SNAP=dict(source='snapshot (2026-12-02)',run_date='2026-12-02',postings=10826,courses=7997,
          skills=181,hard=173,soft=8,gates=46,gates_passed=46,comm_jobs=2554,comm_courses=41,
          families=[('Software Development',1795),('Sales & Business Development',1264),('Marketing & Content',1192),
                    ('Data & AI',1064),('Hardware, Research & Engineering',999),('Other / unclassified',820),
                    ('Finance & Accounting',635),('Operations & Logistics',615),('People & HR',577),
                    ('Customer Support & Success',480),('Product & Project Management',344),('Design & Creative',330),
                    ('Healthcare',321),('Legal & Compliance',234),('Education',156)])
PALETTE=['#12a38f','#1f6fd1','#7b4fc9','#f08a24','#2e9e5b','#c97a10']

def _from_warehouse():
    pass  # the bootstrap above puts every pipeline folder on the path
    import wh
    c=wh.connect()
    q=lambda sql,*a:c.execute(sql,*a).fetchall()
    run=max(r[0] for r in q('select run_date from gate_results'))
    gates=q("select passed from gate_results where run_date=? and coalesce(severity,'blocking')='blocking'",(run,))
    fam=sorted(q('select role_family, jobs_all_sources from mart_family_summary order by jobs_all_sources desc, role_family'),key=lambda t:-t[1])
    comm=q("select jobs, courses from mart_skill_gap where skill='Communication'")[0]
    soft=q('select is_soft_skill, count(*) from dim_skill group by is_soft_skill')
    soft=dict(soft)
    fig=dict(source='SQL Server warehouse',run_date=run,families=fam,
             postings=q('select count(*) from v_job_current')[0][0],
             courses=q('select count(*) from stg_course')[0][0],
             skills=sum(soft.values()),hard=soft.get(0,0),soft=soft.get(1,0),
             gates=len(gates),gates_passed=sum(1 for g in gates if g[0]),
             comm_jobs=comm[0],comm_courses=comm[1])
    fig['skill_bars']=[(r[0],r[1],r[2]) for r in q("select skill, demand_share, supply_share from mart_skill_gap where is_soft_skill=0 order by demand_share desc, skill_id")[:9]]
    c.close(); return fig

def _from_exports():
    import csv
    ex=ROOT/'data'/'exports'
    def rows(name):
        with open(ex/name,newline='',encoding='utf-8') as f: return list(csv.DictReader(f))
    gates=rows('gate_results.csv')
    run=max(g['run_date'] for g in gates); gates=[g for g in gates if g['run_date']==run]
    gates=[g for g in gates if (g.get('severity') or 'blocking')=='blocking']   # a flag is shown, it does not change the poster's count
    fam=sorted(((r['role_family'],int(r['jobs_all_sources'])) for r in rows('mart_family_summary.csv')),key=lambda t:-t[1])
    comm=[r for r in rows('mart_skill_gap.csv') if r['skill']=='Communication'][0]
    skills=rows('dim_skill.csv')
    with open(ex/'stg_course.csv',encoding='utf-8') as f: courses=sum(1 for _ in f)-1
    return dict(source='data/exports',run_date=run,families=fam,postings=sum(v for _n,v in fam),courses=courses,
                skills=len(skills),hard=sum(1 for r in skills if r['is_soft_skill']!='1'),
                soft=sum(1 for r in skills if r['is_soft_skill']=='1'),
                gates=len(gates),gates_passed=sum(1 for g in gates if g['passed']=='1'),
                comm_jobs=int(comm['jobs']),comm_courses=int(comm['courses']),
                skill_bars=[(r['skill'],float(r['demand_share']),float(r['supply_share'])) for r in sorted((r for r in rows('mart_skill_gap.csv') if r['is_soft_skill']!='1'),key=lambda r:-float(r['demand_share']))[:9]])

def load_figures():
    found=[]
    for reader in (_from_warehouse,_from_exports):
        try: found.append(reader())
        except Exception as e: print(f'figures: {reader.__name__} unavailable ({e})')
    if not found:
        print(f'figures: no warehouse and no exports, using {SNAP["source"]}')
        return dict(SNAP)
    fig=max(found,key=lambda f:f['run_date'])
    fam_total=sum(v for _n,v in fig['families'])
    if fam_total!=fig['postings']:
        print(f'figures: warning, families add to {fam_total:,} but there are {fig["postings"]:,} postings')
    print(f'figures: {fig["source"]}, run {fig["run_date"]}, {fig["postings"]:,} postings, {len(fig["families"])} families')
    return fig

FIG=load_figures()

WORDS={n:w for n,w in zip(range(1,21),'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split())}

def word(n):
    return WORDS.get(n,str(n))

def pct(n,d,dp=1):
    return f'{100*n/d:.{dp}f}%'

def donut(size=88):
    fam=FIG['families']; total=sum(v for _n,v in fam) or 1
    cols=PALETTE+['#a9b8cc']*len(fam)
    r=size/2-9; cx=size/2; cy=size/2; circ=2*math.pi*r
    out=[f'<svg width="{size}mm" height="{size}mm" viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg">']
    off=0
    for i,(name,v) in enumerate(fam):
        dash=v/total*circ
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{cols[i]}" stroke-width="13" '
                   f'stroke-dasharray="{dash-0.7:.3f} {circ-dash+0.7:.3f}" stroke-dashoffset="{-off:.3f}" '
                   f'transform="rotate(-90 {cx} {cy})"/>')
        off+=dash
    out.append(f'<text x="{cx}" y="{cy-1}" text-anchor="middle" font-family="DejaVu Sans" font-size="11" '
               f'font-weight="bold" fill="#0f2a4a">{len(fam)}</text>')
    out.append(f'<text x="{cx}" y="{cy+5.6}" text-anchor="middle" font-family="DejaVu Sans" font-size="3.2" '
               'fill="#5b6b82" letter-spacing="0.5">ROLE FAMILIES</text>')
    out.append('</svg>')
    return ''.join(out)

FRONT_CSS="""
@page coverL{margin:0;background:#0f2a4a;
  @top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}
@page dash{margin:0;background:#fff;
  @top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}
.cv{page:coverL;position:relative;width:210mm;height:297mm;background:#0f2a4a;color:#0f2a4a;
  overflow:hidden;break-after:page;font-family:'DejaVu Sans'}
.cv .cvrule{position:absolute;left:18mm;top:16mm;right:18mm;border-top:.6pt solid #0f2a4a}
.cv .cvkick{position:absolute;left:18mm;top:18.5mm;font-size:7pt;letter-spacing:.26em;text-transform:uppercase;
  color:#5b6b82;font-weight:700}
.cv .cvt{position:absolute;left:16mm;top:34mm;font-family:'DejaVu Serif';font-size:74pt;line-height:.92;
  letter-spacing:-.03em;font-weight:700;margin:0;border:0;padding:0;color:#0f2a4a}
.cv .cvt span{display:block}
.cv .cvg{color:#1f6fd1}
.cv .cvband{position:absolute;left:0;top:104mm;width:210mm;background:#0f2a4a;color:#fff;padding:9mm 18mm 10mm 18mm}
.cv .cvband b{font-family:'DejaVu Serif';font-size:30pt;font-weight:700;letter-spacing:-.01em;line-height:1.12;display:block}
.cv .cvband p{font-size:10pt;color:#c3d6ea;margin-top:3.5mm;width:120mm;line-height:1.5}
.cv .cvfacts{position:absolute;left:18mm;top:158mm;width:88mm}
.cv .cvfacts div{border-top:.5pt solid #c9d4e5;padding:4mm 0 3.6mm 0}
.cv .cvfacts b{font-size:19pt;font-weight:700;letter-spacing:-.01em}
.cv .cvfacts span{font-size:7.4pt;letter-spacing:.12em;text-transform:uppercase;color:#5b6b82;margin-left:3mm}
.cv .cvclose{position:absolute;left:18mm;top:238mm;width:88mm;font-size:9pt;line-height:1.45;color:#33465f;
  border-top:.5pt solid #cfd8e3;padding-top:3mm;margin:0}
.cv .cvdonut{position:absolute;right:15mm;top:166mm}
.cv .cvcap{position:absolute;right:15mm;top:258mm;width:86mm;text-align:right;font-size:7.4pt;color:#5b6b82;
  line-height:1.45;margin:0}
.cv .cvfoot{position:absolute;left:18mm;right:18mm;bottom:12mm;font-size:7.2pt;color:#5b6b82;
  border-top:.5pt solid #c9d4e5;padding-top:3mm}
.cv .cvfoot i{font-style:normal;float:right;color:#1f6fd1}
.db{page:dash;position:relative;width:210mm;height:297mm;padding:14mm 15mm 12mm 15mm;box-sizing:border-box;
  background:#fff;color:#0f2a4a;overflow:hidden;break-after:page;font-family:'DejaVu Sans'}
.db .dbtop{border-bottom:.6pt solid #0f2a4a;padding-bottom:3mm}
.db .dbkick{font-size:7pt;letter-spacing:.24em;text-transform:uppercase;color:#5b6b82;font-weight:700}
.db .dbh1{font-size:24pt;line-height:1.08;letter-spacing:-.02em;margin:2mm 0 0 0;color:#0f2a4a;border:0;padding:0}
.db .dbh1 span{color:#1f6fd1}
.db .dblede{font-size:9.4pt;line-height:1.45;color:#33465f;width:155mm;margin:3mm 0 0 0}
.db table{border:0;margin:0;font-size:inherit;line-height:inherit}
.db td{border:0;padding:0;overflow-wrap:normal}
.db .dbk{width:100%;border-collapse:collapse;margin-top:6mm}
.db .dbk td{width:25%;vertical-align:top;padding:0 5mm 3mm 0}
.db .dbk td::before{content:'';display:block;width:86%;border-top:2.2mm solid #1f6fd1;margin-bottom:3.4mm}
.db .dbk td:nth-child(2)::before{border-top-color:#12a38f}
.db .dbk td:nth-child(3)::before{border-top-color:#7b4fc9}
.db .dbk td:nth-child(4)::before{border-top-color:#f08a24}
.db .dbk b{display:block;font-size:23pt;font-weight:700;letter-spacing:-.02em;line-height:1}
.db .dbk span{display:block;font-size:6.9pt;letter-spacing:.13em;text-transform:uppercase;color:#5b6b82;margin-top:1.6mm}
.db .dbk i{display:block;font-style:normal;font-size:7.6pt;color:#4a5d75;margin-top:1mm}
.db .dbfig{margin-top:7mm;text-align:center}
.db .dbfig img{width:180mm}
.db .dbf{width:100%;border-collapse:collapse;margin-top:6mm;border-top:.5pt solid #c9d4e5}
.db .dbf td{width:33.33%;vertical-align:top;padding:3.4mm 6mm 0 0}
.db .dbf b{font-size:15pt;color:#1f6fd1}
.db .dbf p{font-size:8pt;line-height:1.4;color:#33465f;margin:1mm 0 0 0}
.db .dbfoot{position:absolute;left:15mm;right:15mm;bottom:10mm;font-size:6.9pt;color:#5b6b82;
  border-top:.5pt solid #c9d4e5;padding-top:2.4mm}
.db .dbfoot i{font-style:normal;float:right}
"""

def cover_svg():
    """Full-bleed cover artwork. Bars are schematic (demand against supply), carry no figures or labels."""
    W,H=210,297
    o=[f'<svg width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="DejaVu Sans">',
       '<defs>'
       '<linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#0a1c36"/><stop offset="0.55" stop-color="#0f2a4a"/><stop offset="1" stop-color="#0b2a44"/></linearGradient>'
       '<linearGradient id="dem" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1f6fd1"/><stop offset="1" stop-color="#5aa2f0"/></linearGradient>'
       '<linearGradient id="sup" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#12a38f"/><stop offset="1" stop-color="#46d0b8"/></linearGradient>'
       '<linearGradient id="gap" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#f08a24" stop-opacity=".95"/><stop offset="1" stop-color="#f08a24" stop-opacity=".25"/></linearGradient>'
       '<linearGradient id="gt" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#5aa2f0"/><stop offset="1" stop-color="#46d0b8"/></linearGradient>'
       '</defs>',
       f'<rect width="{W}" height="{H}" fill="url(#bg)"/>']
    # dot grid
    for gy in range(10,H,10):
        for gx in range(10,W,10):
            o.append(f'<circle cx="{gx}" cy="{gy}" r=".28" fill="#6f8fb8" fill-opacity=".28"/>')
    # soft glows
    o.append('<circle cx="178" cy="60" r="70" fill="#1f6fd1" fill-opacity=".10"/><circle cx="30" cy="262" r="80" fill="#12a38f" fill-opacity=".09"/>')
    # header
    o.append('<rect x="18" y="17" width="174" height=".35" fill="#c3d6ea" fill-opacity=".7"/>')
    o.append('<text x="18" y="23.5" font-size="2.6" letter-spacing=".7" fill="#9fb6d3" font-weight="bold">DATA ANALYSIS  ·  ADHAM REDA</text>')
    # title
    o.append('<text x="16" y="62" font-family="DejaVu Serif" font-size="30" font-weight="bold" fill="#ffffff" letter-spacing="-.8">Skills</text>')
    o.append('<text x="16" y="90" font-family="DejaVu Serif" font-size="30" font-weight="bold" fill="#46d0b8" letter-spacing="-.8">Gap</text>')
    o.append('<rect x="18" y="99" width="22" height="1.3" fill="#f08a24"/>')
    o.append('<text x="18" y="112" font-family="DejaVu Serif" font-size="10.5" font-weight="bold" fill="#ffffff">Courses vs Jobs</text>')
    o.append('<text x="18" y="120" font-size="3.3" fill="#b7cbe4">What the market asks for, measured against what free courses teach.</text>')
    # bars: the nine hard skills most named in postings, demand share against supply share on one common scale
    bars=FIG.get('skill_bars') or []
    x0=18; y0=134; rh=12.4; wmax=150
    mx=max([d for _s,d,_u in bars] or [1])
    for i,(name,d,u) in enumerate(bars):
        y=y0+i*rh
        dw=wmax*d/mx; sw=max(1.6,wmax*u/mx)
        o.append(f'<text x="{x0}" y="{y+2.2}" font-size="2.5" fill="#b7cbe4" font-weight="bold">{html.escape(name)}</text>')
        o.append(f'<rect x="{x0}" y="{y+3.4}" width="{dw:.1f}" height="3" rx="1.5" fill="#3f8fe6"/>')
        o.append(f'<rect x="{x0}" y="{y+7.2}" width="{sw:.1f}" height="3" rx="1.5" fill="#22b8a2"/>')
        if dw>sw+3:
            o.append(f'<rect x="{x0+sw+1.2:.1f}" y="{y+7.2}" width="{dw-sw-1.2:.1f}" height="3" rx="1.5" fill="#f08a24" fill-opacity=".75"/>')
    ly=y0+len(bars)*rh+1
    o.append(f'<rect x="18" y="{ly}" width="6" height="2.2" rx="1.1" fill="#3f8fe6"/><text x="26" y="{ly+2}" font-size="2.7" fill="#c3d6ea">What jobs ask for</text>')
    o.append(f'<rect x="64" y="{ly}" width="6" height="2.2" rx="1.1" fill="#22b8a2"/><text x="72" y="{ly+2}" font-size="2.7" fill="#c3d6ea">What free courses teach</text>')
    o.append(f'<rect x="120" y="{ly}" width="6" height="2.2" rx="1.1" fill="#f08a24"/><text x="128" y="{ly+2}" font-size="2.7" fill="#c3d6ea">The gap</text>')
    o.append(f'<text x="18" y="{ly+7}" font-size="2.2" fill="#7f97b8">Snapshot of the current run: the nine hard skills named most in postings, demand and supply on one scale.</text>')
    # pipeline strip
    py=262; steps=['Job APIs','Course catalogs','Warehouse','Quality gates','Dashboard']
    sw_=30; gp=6
    for i,s in enumerate(steps):
        x=18+i*(sw_+gp)
        o.append(f'<rect x="{x}" y="{py}" width="{sw_}" height="9" rx="1.6" fill="#ffffff" fill-opacity=".07" stroke="#6f8fb8" stroke-opacity=".6" stroke-width=".25"/>')
        o.append(f'<text x="{x+sw_/2}" y="{py+5.6}" font-size="2.7" fill="#e6eef8" text-anchor="middle" font-weight="bold">{s}</text>')
        if i<len(steps)-1:
            o.append(f'<path d="M{x+sw_+1} {py+4.5} h{gp-2.4}" stroke="#f08a24" stroke-width=".4"/><path d="M{x+sw_+gp-1.8} {py+3.2} l1.4 1.3 l-1.4 1.3" fill="none" stroke="#f08a24" stroke-width=".4"/>')
    o.append(f'<text x="18" y="278" font-size="2.7" fill="#b7cbe4">One pipeline, run daily, with every fact traced to its source.</text>')
    o.append('<rect x="18" y="283" width="174" height=".3" fill="#6f8fb8" fill-opacity=".7"/>')
    # the run this bundle describes, on the cover: a reader who is handed the PDF alone has only this page to place it
    o.append(f'<text x="18" y="282.5" font-size="2.5" fill="#c3d6ea">{html.escape(B.run_stamp())}</text>')
    o.append('<text x="18" y="288" font-size="2.5" fill="#9fb6d3">adhamreda11.github.io/skills-gap-courses-vs-jobs</text>')
    o.append('<text x="192" y="288" font-size="2.5" fill="#5aa2f0" text-anchor="end">github.com/AdhamrEDA11/skills-gap-courses-vs-jobs</text>')
    o.append('</svg>')
    return ''.join(o)

def cover():
    return f'<section class="cv">{cover_svg()}</section>'

def dashboard():
    f=FIG; fam=f['families']
    unclass=next((v for n,v in fam if n.startswith('Other')),0)
    top4=sum(v for _n,v in fam[:4])
    return ('<section class="db"><div class="dbtop">'
            '<div class="dbkick">Skills gap: courses vs jobs &middot; project summary</div>'
            '<h1 class="dbh1">What the market asks for, against what free courses teach<span>.</span></h1>'
            '<p class="dblede">One pipeline, run daily: job APIs, employer career boards and four free catalogs, cleaned into a warehouse, '
            f'matched through one skill dictionary, checked by quality gates, and published as a site '
            'and a document set where every number keeps its source and URL.</p></div>'
            '<div class="dbfig"><img src="analysis-design/diagrams/02-dfd-level-1.png" '
            'alt="Data flow diagram, level 1: six processes, the stores each one writes, and the flows between them"></div>'
            '<table class="dbf"><tr>'
            '<td><b>Communication</b><p>is named in a large share of postings and taught by very few courses.</p></td>'
            f'<td><b>{word(len(fam)).capitalize()} families</b><p>hold nearly every posting; a small share stays unclassified.</p></td>'
            '<td><b>Concentrated</b><p>demand: the largest families carry most of the postings and the rest share what is left.</p></td>'
            '</tr></table>'
            f'<div class="dbfoot">Skills gap: courses vs jobs &middot; project summary'
            '<i>adhamreda11.github.io/skills-gap-courses-vs-jobs</i></div></section>')

def divider(i,label,color,desc,keys,first,last):
    return (f'<section class="partdiv" style="--accent:{color}"><div class="pnum">Part {i}</div>'
            f'<div class="rule"></div><h1>{html.escape(label)}</h1><p>{html.escape(desc)}</p>'
            f'<div class="meta">{len(keys)} documents &middot; sections {first} to {last}</div></section>')

def main(force=False):
    import build_diagrams; build_diagrams.build()
    style_hash=hashlib.sha256(CSS.read_bytes()+Path(__file__).read_bytes()
        +(ROOT/'pipeline'/'docs'/'build_docs.py').read_bytes()).hexdigest()[:12]
    docs={}; nums={}; n=0
    for _l,_c,_d,keys in PARTS:
        for k in keys: docs[k]=load(k)
    sumdoc=load(SUMMARY)
    parts=[]
    for label,color,desc,keys in PARTS:
        idx=[]
        for k in keys: n+=1; nums[k]=n; idx.append(n)
        parts.append((label,color,desc,keys,idx[0],idx[-1]))
    sections=[];csss=[]
    # front matter: summary, then the contents page
    n+=1
    sec,pc=B.section(n,sumdoc,SUMMARY,'','Summary','#c97a10'); sections.append(sec); csss.append(pc)
    contents=['<section class="bundle-toc" style="page:s0">'
              '<h2 style="font-size:15pt;color:#0f2a4a;border-bottom:1pt solid #1f6fd1;padding-bottom:1.6mm;margin-top:0">Contents</h2>'
              '<p class="lead">Four parts. The definition set says what the project is for and what it must do; '
              'the design set says how it answers the question; the phase set records what was built and checked; '
              'the reference is generated from the warehouse.</p>']
    for i,(label,color,desc,keys,first,last) in enumerate(parts,1):
        contents.append(f'<div class="grp" style="color:{color}">Part {i} &middot; {html.escape(label)}</div>')
        for k in keys:
            d=docs[k]; contents.append(f'<a href="#s{nums[k]}">{html.escape(d["title"])}</a>')
    contents.append('</section>')
    body=[cover(),dashboard(),sections[0],''.join(contents)]
    k=1
    for i,(label,color,desc,keys,first,last) in enumerate(parts,1):
        body.append(divider(i,label,color,desc,keys,first,last))
        for key in keys:
            sec,pc=B.section(nums[key],docs[key],key,f'Document {nums[key]}',label,color)
            body.append(sec); csss.append(pc)
    kw='master '+' '.join(f'{d["hash"]}' for d in docs.values())+sumdoc['hash']+f' style:{style_hash} through:{B.run_date()}'
    authkw='master '+' '.join(f'{d["hash"]}' for k,d in docs.items() if k not in B.GENERATED)+sumdoc['hash']+f' style:{style_hash} through:{B.run_date()}'
    action,why=B.aggregate_plan(OUT.name,OUT,kw,authkw,force)
    if action=='refresh': B.record_refresh(OUT.name,authkw)
    if action!='build':
        print(f'{OUT.name}: {why}'); return
    css=CSS.read_text(encoding='utf-8')+'\n'+DIVIDER_CSS+'\n'+FRONT_CSS+'\n'+'\n'.join(csss)
    page=(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{PROJECT} - Analysis and design</title>'
          f'<meta name="author" content="Adham Reda"><meta name="keywords" content="{kw} {authkw}"><style>{css}</style></head>'
          f'<body>{"".join(body)}</body></html>')
    HTML(string=page,base_url=str(DOCS_DIR)).write_pdf(OUT)
    B.record_aggregate(OUT.name,kw,authkw)
    print('built',OUT.name,f'({len(docs)+1} sections)')

if __name__=='__main__': main('--force' in sys.argv)
