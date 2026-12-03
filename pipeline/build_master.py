"""Builds docs/Analysis-and-Design.pdf: the whole project as one continuous document.

  python pipeline/build_master.py            rebuild when a source document or the style changed
  python pipeline/build_master.py --force    rebuild anyway

Reading order: cover, the one-page project summary with its diagram, one contents page with real page
numbers, then four parts, each opened by a divider page. The per-document PDFs are still built by
build_docs.py from the same markdown, which stays the source of truth.
"""
import sys,hashlib,html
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

def cover(n_docs,parts):
    chips=''.join(f'<span style="background:{p[1]}">{p[0]}</span>' for p in parts)
    rows=''.join(f'<div><b>{i}</b>{p[0]}<span>{len(p[3])} documents</span></div>'
                 for i,p in enumerate(parts,1))
    return (f'<section class="cover"><div class="kicker">{PROJECT}</div><h1>Analysis and design</h1>'
            '<p>What jobs across the market ask for, against what free online courses teach, per role family. '
            'The whole project in one document: what it is for, how it is designed, how it was built and what it produced.</p>'
            f'<div class="chips">{chips}</div>'
            '<div class="note">Every fact keeps its source name and URL. Nothing is invented, estimated or currency-converted. '
            'The markdown is the source of truth and every page here is generated from it.</div>'
            f'<div class="list"><div class="lbl">Inside</div>{rows}</div>'
            '<div class="stripe"></div>'
            '<div class="foot">adhamreda11.github.io/skills-gap-courses-vs-jobs &middot; github.com/AdhamrEDA11/skills-gap-courses-vs-jobs</div></section>')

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
    body=[cover(n,parts),sections[0],''.join(contents)]
    k=1
    for i,(label,color,desc,keys,first,last) in enumerate(parts,1):
        body.append(divider(i,label,color,desc,keys,first,last))
        for key in keys:
            sec,pc=B.section(nums[key],docs[key],key,f'Document {nums[key]}',label,color)
            body.append(sec); csss.append(pc)
    kw='master '+' '.join(f'{d["hash"]}' for d in docs.values())+sumdoc['hash']+f' style:{style_hash}'
    if not force and OUT.exists() and kw.encode() in OUT.read_bytes():
        print('Analysis-and-Design.pdf up to date'); return
    css=CSS.read_text(encoding='utf-8')+'\n'+DIVIDER_CSS+'\n'+'\n'.join(csss)
    page=(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{PROJECT} - Analysis and design</title>'
          f'<meta name="author" content="Adham Reda"><meta name="keywords" content="{kw}"><style>{css}</style></head>'
          f'<body>{"".join(body)}</body></html>')
    HTML(string=page,base_url=str(DOCS_DIR)).write_pdf(OUT)
    print('built',OUT.name,f'({len(docs)+1} sections)')

if __name__=='__main__': main('--force' in sys.argv)
