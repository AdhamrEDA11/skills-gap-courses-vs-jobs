"""Builds the PDF for every document in docs/ from its markdown (the markdown stays the source of truth).

  python pipeline/build_docs.py            rebuild PDFs whose markdown or style changed, refresh the contents block in each .md
  python pipeline/build_docs.py --force    rebuild every PDF

Output: docs/pdf/<document>.pdf for each document, plus docs/pdf/Skills-Gap-Project-Docs.pdf (all documents in one file).
Needs: markdown, weasyprint (see requirements.txt). Style: docs/assets/docs.css (same design language as the site and the poster).
The document list and order are DOCS below. Titles and one-line purposes are read from each markdown file:
the first '# ' heading is the title and the first '> ' quote line is the purpose."""
import re,sys,hashlib,html
from pathlib import Path
import markdown
from weasyprint import HTML

ROOT=Path(__file__).resolve().parents[1]
DOCS_DIR=ROOT/'docs'; PDF_DIR=DOCS_DIR/'pdf'; CSS=DOCS_DIR/'assets'/'docs.css'
PROJECT='Skills Gap: Courses vs Jobs'
GROUPS={'analysis-design':('Analysis and design','#1f6fd1'),'phases':('Build phases','#12a38f'),'reference':('Reference','#7b4fc9')}
DOCS=[  # (path under docs/, group)
 ('analysis-design/01_system_concept.md','analysis-design'),
 ('analysis-design/02_target_question.md','analysis-design'),
 ('analysis-design/03_source_register.md','analysis-design'),
 ('analysis-design/04_dashboard_pages.md','analysis-design'),
 ('analysis-design/05_architecture.md','analysis-design'),
 ('analysis-design/06_data_model.md','analysis-design'),
 ('phases/01_phase_plan.md','phases'),
 ('phases/02_phase_writeups.md','phases'),
 ('phases/03_quality_gate_results.md','phases'),
 ('reference/data_dictionary.md','reference'),
]
TOC_RE=re.compile(r'<!-- toc -->.*?<!-- /toc -->',re.S)

def gh_slug(t):
    t=re.sub(r'[`*_]','',t.lower()); t=re.sub(r'[^\w\s-]','',t); return re.sub(r'\s','-',t.strip())
def parse(path):
    text=path.read_text(encoding='utf-8')
    title=re.search(r'^# (.+)$',text,re.M).group(1).strip()
    q=re.search(r'^> (.+)$',text,re.M); purpose=q.group(1).strip() if q else ''
    body=TOC_RE.sub('',text)
    body=re.sub(r'^# .+\n','',body,count=1,flags=re.M)
    body=re.sub(r'^> .+\n','',body,count=1,flags=re.M)
    heads=[h.strip() for h in re.findall(r'^## (.+)$',body,re.M)]
    return text,title,purpose,body,heads
def refresh_md_toc(path,text,heads):
    """Writes the contents list between <!-- toc --> markers (for readers on GitHub). Returns True when the file changed."""
    if '<!-- toc -->' not in text: return False
    lines=['<!-- toc -->','**Contents**','']+[f'- [{h}](#{gh_slug(h)})' for h in heads]+['','<!-- /toc -->']
    new=TOC_RE.sub('\n'.join(lines),text)
    if new!=text: path.write_text(new,encoding='utf-8'); return True
    return False
def to_html(body):
    md=markdown.Markdown(extensions=['tables','fenced_code','sane_lists','attr_list','toc'],extension_configs={'toc':{'permalink':False}})
    h=md.convert(body)
    return h,[(t['id'],t['name']) for t in md.toc_tokens]
def section(i,doc,path_key,number_label):
    path=DOCS_DIR/path_key; grp=doc['group']; label,color=GROUPS[grp]
    h,toc=to_html(doc['body']); sid=f's{i}'
    # make heading ids unique across the bundle
    h=re.sub(r'id="([^"]+)"',lambda m:f'id="{sid}-{m.group(1)}"',h)
    toc=[(f'{sid}-{a}',b) for a,b in toc]
    tochtml='' if doc.get('notoc') else ('<div class="toc"><h2>Contents</h2><ol>'+''.join(f'<li><a href="#{a}">{html.escape(b)}</a></li>' for a,b in toc)+'</ol></div>' if toc else '')
    kick=f'{label} &middot; {number_label}' if number_label else label
    band=(f'<div class="band"><span class="kicker">{kick}</span><h1>{html.escape(doc["title"])}</h1>'
          f'<p class="purpose">{html.escape(doc["purpose"])}</p><div class="meta">{PROJECT} &middot; docs/{path_key}</div></div>')
    page_css=f'@page {sid}:nth(1){{margin-top:16mm;@top-left{{content:none;border:0}}@top-right{{content:none;border:0}}}}'
    return (f'<section class="docsec" id="{sid}" style="page:{sid};--accent:{color}">{band}{tochtml}{h}</section>',page_css)
def page_html(parts,css_extra,keywords,body_prefix=''):
    css=CSS.read_text(encoding='utf-8')+'\n'+'\n'.join(css_extra)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{PROJECT}</title>'
            f'<meta name="author" content="Adham Reda"><meta name="keywords" content="{keywords}"><style>{css}</style></head><body>{body_prefix}{"".join(parts)}</body></html>')
def number_label(path_key):
    m=re.search(r'/(\d\d)_',path_key); return f'Document {int(m.group(1))}' if m else ''
def main(force=False):
    PDF_DIR.mkdir(parents=True,exist_ok=True)
    style_hash=hashlib.sha256(CSS.read_bytes()+Path(__file__).read_bytes()).hexdigest()[:12]
    docs={}; changed_md=[]
    for key,grp in DOCS:
        path=DOCS_DIR/key
        if not path.exists(): print('missing',key); continue
        text,title,purpose,body,heads=parse(path)
        if refresh_md_toc(path,text,heads): changed_md.append(key)
        docs[key]=dict(group=grp,title=title,purpose=purpose,body=body,heads=heads,notoc=('<!-- no-toc -->' in text),hash=hashlib.sha256((body+title+purpose).encode()).hexdigest()[:12])
    built=[]; sections=[]; csss=[]
    for i,(key,d) in enumerate(docs.items(),1):
        sec,pcss=section(i,d,key,number_label(key)); sections.append((key,sec)); csss.append(pcss)
        out=PDF_DIR/(Path(key).stem+'.pdf'); kw=f'src:{d["hash"]} style:{style_hash}'
        if not force and out.exists() and kw.encode() in out.read_bytes(): continue
        HTML(string=page_html([sec],[pcss],kw),base_url=str(DOCS_DIR)).write_pdf(out); built.append(out.name)
    # all documents in one file: cover, contents with page numbers, then every document
    allkw='bundle '+' '.join(f'{d["hash"]}' for d in docs.values())+f' style:{style_hash}'
    bundle=PDF_DIR/'Skills-Gap-Project-Docs.pdf'
    if force or not bundle.exists() or allkw.encode() not in bundle.read_bytes():
        counts={}
        for _k,_g in DOCS: counts[_g]=counts.get(_g,0)+1
        rows=''.join(f'<div><b>{i}</b>{label}<span>{counts.get(g,0)} document{"" if counts.get(g,0)==1 else "s"}</span></div>'
                     for i,(g,(label,_c)) in enumerate(GROUPS.items(),1))
        chips=''.join(f'<span style="background:{c}">{l}</span>' for l,c in GROUPS.values())
        cover=(f'<section class="cover"><div class="kicker">Project documentation</div><h1>{PROJECT}</h1>'
               '<p>What jobs across the market ask for, against what free online courses teach, per role family. '
               'Analysis, design, build phases and reference for the data pipeline and dashboard.</p>'
               f'<div class="chips">{chips}</div>'
               '<div class="note">Every fact keeps its source name and URL. Nothing is invented, estimated or currency-converted. '
               'The markdown is the source of truth and every PDF here is generated from it.</div>'
               f'<div class="list"><div class="lbl">Inside</div>{rows}</div>'
               '<div class="stripe"></div>'
               '<div class="foot">adhamreda11.github.io/skills-gap-courses-vs-jobs &middot; github.com/AdhamrEDA11/skills-gap-courses-vs-jobs</div></section>')
        toc='<section class="bundle-toc" style="page:s0"><h2 style="font-size:16pt;color:#0f2a4a;border-bottom:1.2pt solid #1f6fd1;padding-bottom:2mm">Contents</h2>'
        last=None
        for i,(key,_) in enumerate(sections,1):
            d=docs[key]; label,color=GROUPS[d['group']]
            if d['group']!=last: toc+=f'<div class="grp" style="color:{color}">{label}</div>'; last=d['group']
            toc+=f'<a href="#s{i}">{html.escape(d["title"])}<small>{html.escape(d["purpose"])}</small></a>'
        toc+='</section>'
        HTML(string=page_html([s for _,s in sections],csss+['@page s0:nth(1){margin-top:16mm;@top-left{content:none;border:0}@top-right{content:none;border:0}}'],allkw,cover+toc),base_url=str(DOCS_DIR)).write_pdf(bundle); built.append(bundle.name)
    print('markdown contents refreshed:',changed_md or 'none'); print('PDFs built:',built or 'none (up to date)')
if __name__=='__main__': main('--force' in sys.argv)
