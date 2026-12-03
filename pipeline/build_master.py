"""Builds docs/Analysis-and-Design.pdf: the whole project as one continuous document.

  python pipeline/build_master.py            rebuild when a source document or the style changed
  python pipeline/build_master.py --force    rebuild anyway

Reading order: cover, one dashboard page with the figures and the data flow diagram, the one-page project
summary in prose, one contents page with real page
numbers, then four parts, each opened by a divider page. The per-document PDFs are still built by
build_docs.py from the same markdown, which stays the source of truth.
"""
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
  'The question, the sources and their terms, the seven pages, the architecture and the warehouse.',
  ['analysis-design/01_system_concept.md','analysis-design/02_target_question.md','analysis-design/03_source_register.md',
   'analysis-design/04_dashboard_pages.md','analysis-design/05_architecture.md','analysis-design/06_data_model.md']),
 ('Build phases','#12a38f',
  'The phases in order, what each one did and how it was checked, and the result of every gate in the last run.',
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

# ---- the figures on the cover and the opening page -------------------------------------------
# These are the numbers the document set describes: the run recorded in project/00_summary.md
# (2026-12-02). data/exports is rewritten by every daily run and describes a later run, so it is
# not read at build time. Refresh this block together with the markdown when the numbers move.
RUN_DATE='2026-12-02'
POSTINGS=10826
COURSES=7997
SKILLS=181; SKILLS_HARD=173; SKILLS_SOFT=8
GATES=46; GATES_PASSED=46
COMM_JOBS=2554; COMM_COURSES=41
SALARY_PCT='26.6'
FAMILIES=[('Software Development',1795),('Sales & Business Development',1264),('Marketing & Content',1192),
          ('Data & AI',1064),('Hardware, Research & Engineering',999),('Other / unclassified',820),
          ('Finance & Accounting',635),('Operations & Logistics',615),('People & HR',577),
          ('Customer Support & Success',480),('Product & Project Management',344),('Design & Creative',330),
          ('Healthcare',321),('Legal & Compliance',234),('Education',156)]
PALETTE=['#12a38f','#1f6fd1','#7b4fc9','#f08a24','#2e9e5b','#c97a10']+['#a9b8cc']*9
assert sum(v for _n,v in FAMILIES)==POSTINGS, 'family counts must add up to the posting total'

def pct(n,d,dp=1):
    return f'{100*n/d:.{dp}f}%'

def donut(size=88):
    r=size/2-9; cx=size/2; cy=size/2; circ=2*math.pi*r
    out=[f'<svg width="{size}mm" height="{size}mm" viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg">']
    off=0
    for i,(name,v) in enumerate(FAMILIES):
        dash=v/POSTINGS*circ
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{PALETTE[i]}" stroke-width="13" '
                   f'stroke-dasharray="{dash-0.7:.3f} {circ-dash+0.7:.3f}" stroke-dashoffset="{-off:.3f}" '
                   f'transform="rotate(-90 {cx} {cy})"/>')
        off+=dash
    out.append(f'<text x="{cx}" y="{cy-1}" text-anchor="middle" font-family="DejaVu Sans" font-size="11" '
               f'font-weight="bold" fill="#0f2a4a">{POSTINGS:,}</text>')
    out.append(f'<text x="{cx}" y="{cy+5.6}" text-anchor="middle" font-family="DejaVu Sans" font-size="3.2" '
               'fill="#5b6b82" letter-spacing="0.5">CURRENT POSTINGS</text>')
    out.append('</svg>')
    return ''.join(out)

FRONT_CSS="""
@page coverL{margin:0;background:#f6f8fb;
  @top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}
@page dash{margin:0;background:#fff;
  @top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}
.cv{page:coverL;position:relative;width:210mm;height:297mm;background:#f6f8fb;color:#0f2a4a;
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
.db .dbfig img{width:162mm}
.db .dbf{width:100%;border-collapse:collapse;margin-top:6mm;border-top:.5pt solid #c9d4e5}
.db .dbf td{width:33.33%;vertical-align:top;padding:3.4mm 6mm 0 0}
.db .dbf b{font-size:15pt;color:#1f6fd1}
.db .dbf p{font-size:8pt;line-height:1.4;color:#33465f;margin:1mm 0 0 0}
.db .dbfoot{position:absolute;left:15mm;right:15mm;bottom:10mm;font-size:6.9pt;color:#5b6b82;
  border-top:.5pt solid #c9d4e5;padding-top:2.4mm}
.db .dbfoot i{font-style:normal;float:right}
"""

def cover():
    facts=(f'<div><b>{POSTINGS:,}</b><span>postings</span></div>'
           f'<div><b>{COURSES:,}</b><span>courses</span></div>'
           f'<div><b>{SKILLS}</b><span>skills</span></div>'
           f'<div><b>{GATES_PASSED} of {GATES}</b><span>gates passed</span></div>')
    return ('<section class="cv"><div class="cvrule"></div>'
            '<div class="cvkick">Data analysis &middot; Adham Reda</div>'
            '<h1 class="cvt"><span>Skills</span><span class="cvg">Gap</span></h1>'
            '<div class="cvband"><b>Courses vs Jobs</b><p>What the market asks for, measured against what free '
            f'courses teach. {POSTINGS:,} postings and {COURSES:,} courses, joined through one dictionary of {SKILLS} skills.</p></div>'
            f'<div class="cvfacts">{facts}</div>'
            '<p class="cvclose">The gap is not a shortage of courses. It is a mismatch: the skills named most often '
            'are the ones taught least.</p>'
            f'<div class="cvdonut">{donut()}</div>'
            '<p class="cvcap">The market in fifteen role families. Each arc is one family&#39;s share of current postings; '
            'the four largest take half of it.</p>'
            '<div class="cvfoot">adhamreda11.github.io/skills-gap-courses-vs-jobs'
            '<i>github.com/AdhamrEDA11/skills-gap-courses-vs-jobs</i></div></section>')

def dashboard():
    unclass=[v for n,v in FAMILIES if n.startswith('Other')][0]
    return ('<section class="db"><div class="dbtop">'
            '<div class="dbkick">Skills gap: courses vs jobs &middot; project summary</div>'
            '<h1 class="dbh1">What the market asks for, against what free courses teach<span>.</span></h1>'
            '<p class="dblede">One pipeline, run daily: five job APIs and four free catalogs, cleaned into a warehouse, '
            f'matched through one dictionary of {SKILLS} skills, checked by {GATES} gates, and published as a site and a '
            'document set where every number keeps its source and URL.</p></div>'
            '<table class="dbk"><tr>'
            f'<td><b>{POSTINGS:,}</b><span>current postings</span><i>5 public job APIs</i></td>'
            f'<td><b>{COURSES:,}</b><span>free courses</span><i>4 public catalogs</i></td>'
            f'<td><b>{SKILLS}</b><span>skills, one dictionary</span><i>{SKILLS_HARD} hard, {SKILLS_SOFT} soft</i></td>'
            f'<td><b>{GATES_PASSED} of {GATES}</b><span>gates, all passed</span><i>a failure stops the run</i></td>'
            '</tr></table>'
            '<div class="dbfig"><img src="analysis-design/diagrams/02-dfd-level-1.png" '
            'alt="Data flow diagram, level 1: six processes, the stores each one writes, and the flows between them"></div>'
            '<table class="dbf"><tr>'
            f'<td><b>{pct(COMM_JOBS,POSTINGS)}</b><p>of postings name Communication; {COMM_COURSES} of {COURSES:,} courses teach it.</p></td>'
            f'<td><b>{100-100*unclass/POSTINGS:.1f}%</b><p>of postings sit inside the 15 role families; '
            f'{pct(unclass,POSTINGS,2)} stay unclassified.</p></td>'
            f'<td><b>{SALARY_PCT}%</b><p>of postings state a salary. None is converted between currencies.</p></td>'
            '</tr></table>'
            f'<div class="dbfoot">Run of {RUN_DATE} &middot; {POSTINGS:,} postings, {COURSES:,} courses, {SKILLS} skills, '
            f'{GATES_PASSED} of {GATES} gates passed<i>adhamreda11.github.io/skills-gap-courses-vs-jobs</i></div></section>')

def divider(i,label,color,desc,keys,first,last):
    return (f'<section class="partdiv" style="--accent:{color}"><div class="pnum">Part {i}</div>'
            f'<div class="rule"></div><h1>{html.escape(label)}</h1><p>{html.escape(desc)}</p>'
            f'<div class="meta">{len(keys)} documents &middot; sections {first} to {last}</div></section>')

def main(force=False):
    import build_diagrams; build_diagrams.build()
    style_hash=hashlib.sha256(CSS.read_bytes()+Path(__file__).read_bytes()
        +(ROOT/'pipeline'/'build_docs.py').read_bytes()).hexdigest()[:12]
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
    # the opening page carries the data flow diagram, so the summary keeps its prose only
    sumdoc['body']=(sumdoc['body'].replace('<div style="break-before:page"></div>','')
                    .replace('<img src="analysis-design/diagrams/02-dfd-level-1.png" alt="Data flow diagram, '
                             'level 1: the six processes, the stores each one writes, and the flows between them">',''))
    sumdoc['body']=re.sub(r'<p class="cap">The same run as data flow\..*?</p>\s*','',sumdoc['body'],flags=re.S)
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
    kw='master '+' '.join(f'{d["hash"]}' for d in docs.values())+sumdoc['hash']+f' style:{style_hash}'
    if not force and OUT.exists() and kw.encode() in OUT.read_bytes():
        print('Analysis-and-Design.pdf up to date'); return
    css=CSS.read_text(encoding='utf-8')+'\n'+DIVIDER_CSS+'\n'+FRONT_CSS+'\n'+'\n'.join(csss)
    page=(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{PROJECT} - Analysis and design</title>'
          f'<meta name="author" content="Adham Reda"><meta name="keywords" content="{kw}"><style>{css}</style></head>'
          f'<body>{"".join(body)}</body></html>')
    HTML(string=page,base_url=str(DOCS_DIR)).write_pdf(OUT)
    print('built',OUT.name,f'({len(docs)+1} sections)')

if __name__=='__main__': main('--force' in sys.argv)
