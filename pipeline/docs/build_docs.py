"""Builds the PDF for every document in docs/ from its markdown (the markdown stays the source of truth).

  python pipeline/docs/build_docs.py            rebuild PDFs whose markdown, diagram or style changed
  python pipeline/docs/build_docs.py --force    rebuild every PDF
  python pipeline/docs/build_docs.py --no-diagrams   keep the SVGs already in docs/assets/

Output: docs/pdf/<document>.pdf for each document, plus docs/pdf/Skills-Gap-Project-Docs.pdf (all documents in one file).
Needs: markdown, weasyprint (see requirements.txt). Style: docs/assets/docs.css. Diagrams: pipeline/model/build_diagrams.py,
which writes the SVGs in docs/assets/ and is called here first so they are never stale.
The document list and order are DOCS below. Titles and one-line purposes are read from each markdown file:
the first '# ' heading is the title and the first '> ' quote line is the purpose."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import re,sys,hashlib,html,zlib,json,os
from datetime import date,datetime,timezone
from pathlib import Path
import markdown
from weasyprint import HTML

ROOT=Path(__file__).resolve().parents[2]
DOCS_DIR=ROOT/'docs'; PDF_DIR=DOCS_DIR/'pdf'; CSS=DOCS_DIR/'assets'/'docs.css'
PROJECT='Skills Gap: Courses vs Jobs'
GROUPS={'project':('Project definition','#0056df'),'analysis-design':('Analysis and design','#05857c'),'phases':('Build phases','#12b39a'),'reference':('Reference','#f08a24')}
GROUP_DESC={'project':'The question, the scope, the requirements, the plan and how a run is operated',
 'analysis-design':'What the system answers, where each fact comes from, how it is built and modelled',
 'phases':'The phase plan, what each phase produced, and what the gates check',
 'reference':'The warehouse tables and columns, and the meaning of every field'}
DOCS=[  # (path from the repository root, group). The design set lives in its own folder at the root, beside the
          # committed master PDF it produces, so the folder a reader opens holds the markdown, the diagrams and the PDF.
 ('docs/project/00_summary.md','project'),
 ('docs/project/01_introduction.md','project'),
 ('docs/project/02_scope.md','project'),
 ('docs/project/03_stakeholders.md','project'),
 ('docs/project/04_requirements.md','project'),
 ('docs/project/05_methodology.md','project'),
 ('docs/project/06_planning.md','project'),
 ('docs/project/07_source_mapping.md','project'),
 ('docs/project/08_kpis.md','project'),
 ('docs/project/09_assumptions_limitations.md','project'),
 ('docs/project/10_glossary.md','project'),
 ('docs/project/11_operations.md','project'),
 ('Analysis-and-Design/01_system_concept.md','analysis-design'),
 ('Analysis-and-Design/02_target_question.md','analysis-design'),
 ('Analysis-and-Design/03_source_register.md','analysis-design'),
 ('Analysis-and-Design/04_dashboard_pages.md','analysis-design'),
 ('Analysis-and-Design/05_architecture.md','analysis-design'),
 ('Analysis-and-Design/06_data_model.md','analysis-design'),
 ('docs/phases/01_phase_plan.md','phases'),
 ('docs/phases/02_phase_writeups.md','phases'),
 ('docs/phases/03_quality_gate_results.md','phases'),
 ('docs/reference/data_dictionary.md','reference'),
]
TOC_RE=re.compile(r'<!-- toc -->.*?<!-- /toc -->',re.S)

def streams(raw):
    """Every FlateDecode stream in the PDF, decompressed. WeasyPrint compresses the stream that carries the keyword, so a
    plain byte search never finds it and every PDF would look stale."""
    for m in re.finditer(rb'stream\r?\n(.*?)endstream',raw,re.S):
        try:yield zlib.decompress(m.group(1))
        except zlib.error:continue
def has_keyword(pdf,needle):
    """True when the keyword is in the PDF, compressed or not. The one test both this builder and check_pdfs use, so a
    PDF is skipped exactly when the check that guards it would pass."""
    raw=Path(pdf).read_bytes()
    if needle.encode() in raw:return True
    return any(needle.encode() in s for s in streams(raw))

AGGREGATES=('Skills-Gap-Project-Docs.pdf',)   # every document in one file
GENERATED={'docs/phases/03_quality_gate_results.md','docs/reference/data_dictionary.md'}   # written by the run, not by hand: they change on every run, so they do not decide a rebuild
AGGREGATE_RECORD=PDF_DIR/'aggregates.json'   # when each aggregate was last built, and the keyword it carries

def utc_today():
    return datetime.now(timezone.utc).date()
def aggregate_records(path=None):
    """{pdf name: {'built_on': 'YYYY-MM-DD', 'keyword': '...'}} from the committed record; {} when it is not there yet."""
    try: return json.loads(Path(path or AGGREGATE_RECORD).read_text(encoding='utf-8'))
    except (OSError,ValueError): return {}
def record_aggregate(name,keyword,authored=None,today=None,path=None):
    """Write one aggregate's entry: which run and commit built it, from what data, when, and the keywords it carries.

    A date alone is not a build. The record used to hold the build's date and nothing else, so a PDF rebuilt from the
    previous day's data read as current, and a reader checking whether the file was current had nothing to check it
    against. The date stays, second and clearly labelled, because it is the one field a person can compare with a
    calendar."""
    import doc_stamp
    prov=doc_stamp.provenance()
    rec=aggregate_records(path)
    rec[name]={'run_id':prov['run_id'],'commit':prov['commit'],'data_cutoff':prov['data_cutoff'],
               'built_at':prov['built_at'],'build_date':str(today or utc_today()),'keyword':keyword}
    if authored is not None: rec[name]['authored']=authored
    p=Path(path or AGGREGATE_RECORD); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(rec,indent=1,sort_keys=True)+'\n',encoding='utf-8')
def record_refresh(name,authored,path=None):
    """Move the record's date without moving its keyword off the file that is there.

    A refresh does not rebuild the PDF, so the keyword it carries is still the last build's. Recording the keyword over
    every document here (which includes the two the run rewrites) made the record describe a PDF nobody wrote, and
    check_pdfs compares the PDF to this record: on 2026-12-08 run 79 failed the documents check on the step right after
    the build, on a day where only a run-written document had changed."""
    rec=aggregate_records(path).get(name) or {}
    record_aggregate(name,rec.get('keyword',''),authored,path=path)
def aggregate_plan(name,pdf,keyword,authored=None,force=False,today=None,record_path=None):
    """('build'|'refresh', why) for one aggregate PDF. One rule, used by both builders and by check_pdfs, so a skip and
    a pass cannot disagree. `keyword` is over every document in the bundle and is what the PDF records; `authored` is
    over the hand-written ones and is what the decision compares, so a bundle is not rebuilt on every run just because a
    document the run writes changed. build: write the PDF and its record. refresh: the PDF already carries every
    hand-written document's current hash, so only the record's date moves."""
    pdf=Path(pdf)
    if force: return 'build','forced'
    if not pdf.exists(): return 'build','no PDF yet'
    rec=aggregate_records(record_path).get(name)
    if not rec: return 'build','no build record yet'
    if not has_keyword(pdf,rec.get('keyword','')): return 'build','the PDF is not the file its record describes'
    if has_keyword(pdf,authored if authored is not None else keyword): return 'refresh','every hand-written document inside it is the one it carries'
    return 'build','a hand-written document changed since the last build'

def gh_slug(t):
    t=re.sub(r'[`*_]','',t.lower()); t=re.sub(r'[^\w\s-]','',t); return re.sub(r'\s','-',t.strip())
SRC_RE=re.compile(r'(src)="([^"]+)"')
def localise(body,md_path):
    """Point every image at the file it names, resolved from the markdown file's own folder.

    A relative src in markdown is read by GitHub against the file's folder, and by WeasyPrint against one base for the
    whole build. The two disagreed the moment a document sat in a subfolder: `src="assets/x.svg"` in docs/project/ is
    docs/project/assets/x.svg on github.com and docs/assets/x.svg in the PDF, so one of them was always broken. Resolving
    here means the markdown keeps the path a reader on github.com can follow, and the PDF still gets the right file
    whatever base the build uses."""
    base=Path(md_path).parent
    def rep(m):
        src=m.group(2)
        if src.startswith(('http://','https://','data:','file:')): return m.group(0)
        return f'{m.group(1)}="{(base/src).resolve().as_uri()}"'
    return SRC_RE.sub(rep,body)

def parse(path):
    text=path.read_text(encoding='utf-8')
    title=re.search(r'^# (.+)$',text,re.M).group(1).strip()
    q=re.search(r'^> (.+)$',text,re.M); purpose=q.group(1).strip() if q else ''
    body=TOC_RE.sub('',text)
    body=re.sub(r'^# .+\n','',body,count=1,flags=re.M)
    body=re.sub(r'^> .+\n','',body,count=1,flags=re.M)
    heads=[h.strip() for h in re.findall(r'^## (.+)$',body,re.M)]
    return text,title,purpose,body,heads
COVERAGE_DOC = 'docs/project/07_source_mapping.md'
COVERAGE_START = '<!-- source-coverage -->'
COVERAGE_END = '<!-- /source-coverage -->'


def coverage_section(root=ROOT):
    """What each source was read to this run, against what it reports, as a table and a sentence.

    The master stated postings and shares for a sample nobody described: one board is read to a fixed depth out of a
    board that reports far more of itself, and until this disclosure existed no document said so. It is written from the
    run's own coverage record (data/history/source_coverage.csv, written by the collector), so the page cannot state a
    depth the run did not record. Returns '' when the run recorded none: a page that invented one would be worse than a
    page that says nothing.
    """
    import csv
    path = Path(root) / 'data' / 'history' / 'source_coverage.csv'
    if not path.exists():
        return ''
    with open(path, newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r.get('run_date')]
    if not rows:
        return ''
    run = max(r['run_date'] for r in rows)
    rows = [r for r in rows if r['run_date'] == run]
    rows.sort(key=lambda r: (-int(r['records_read'] or 0), r['source']))
    def pct(r):
        s = (r.get('share') or '').strip()
        return f'{100 * float(s):.1f}%' if s else '&mdash;'
    windows = [r for r in rows if (r.get('coverage') or '') in ('sampled', 'partial')]
    parts = []
    for r in windows:
        kind = 'read at a fixed depth' if r['coverage'] == 'sampled' else 'stopped before its end'
        total, share = (r.get('reported_total') or ''), (r.get('share') or '')
        if str(total).strip() and str(share).strip():
            parts.append(f"**{r['source']}** was {kind}: {int(r['records_read']):,} of the "
                         f"{int(total):,} postings it reported when we read it ({pct(r)})")
        else:
            # a pull that did not capture the board's total: the depth is the run's, the share is not computable, and
            # printing "of the 0 postings" would invent a total the board never gave
            parts.append(f"**{r['source']}** was {kind}: {int(r['records_read']):,} records, with the board's total "
                         f"not captured this run, so no share of it can be stated")
    rebuilt = [r for r in rows if (r.get('note') or '').startswith('reconstructed:')]
    lead = (f"**What this run actually read.** The figures on every page come from these pulls, and they are not the "
            f"whole market. ")
    if rebuilt:
        # A record written after the run says so on the page: a reader must be able to tell a coverage record the run
        # took from one put together later from what could still be sourced.
        lead = (f"**What this run actually read, reconstructed.** This run did not record its own coverage, so the "
                f"figures below were put together afterwards from the board's own API and the run's log, and the "
                f"sources it says nothing about are marked unknown. The figures on every page come from these pulls, "
                f"and they are not the whole market. ")
    if parts:
        lead += ('; '.join(parts) + '. That source is a recency window on the board, not the board: a share of this '
                 'sample is not a share of it.')
    else:
        unknown = [r['source'] for r in rows if (r.get('coverage') or '') not in ('full', 'sampled', 'partial')]
        if unknown:
            # "every source was read to its end" is not true when a pull recorded neither a total nor an end: say which
            # ones, and that their share cannot be stated, rather than making a claim the record does not support
            lead += (f"{len(unknown)} source{'s' if len(unknown) != 1 else ''} ({', '.join(unknown)}) recorded neither "
                     'the total the board reports nor an end to the pull, so no share can be stated for them.')
        else:
            lead += 'Every source was read to its end this run.'
    table = ['', f'| Source | Records read | Board reported | Coverage | Share |', '|---|---|---|---|---|']
    for r in rows:
        reported = f"{int(r['reported_total']):,}" if (r.get('reported_total') or '').strip() else '&mdash;'
        table.append(f"| {r['source']} | {int(r['records_read'] or 0):,} | {reported} | "
                     f"{r.get('coverage') or 'unknown'} | {pct(r)} |")
    table.append('')
    table.append(f'Coverage as the collector recorded it for the {run} run: `full` is every page the endpoint offers, '
                 '`sampled` a fixed depth of a board that reports a bigger total, `partial` a pull that stopped early, '
                 '`unknown` no total stated and no proven end. The table is generated from '
                 '`data/history/source_coverage.csv` at build time.')
    return lead + '\n' + '\n'.join(table)


def refresh_source_coverage(root=ROOT):
    """Put the coverage disclosure into the source-mapping document, between its markers."""
    path = Path(root) / COVERAGE_DOC
    if not path.exists():
        return False
    text = path.read_text(encoding='utf-8')
    if COVERAGE_START not in text or COVERAGE_END not in text:
        return False
    section = coverage_section(root)
    if not section:
        return False
    head, rest = text.split(COVERAGE_START, 1)
    _, tail = rest.split(COVERAGE_END, 1)
    new = head + COVERAGE_START + '\n' + section + '\n' + COVERAGE_END + tail
    if new == text:
        return False
    path.write_text(new, encoding='utf-8')
    return True


def refresh_md_toc(path,text,heads):
    """Writes the contents list between <!-- toc --> markers (for readers on GitHub; the PDF has no contents block).
    Returns True when the file changed."""
    if '<!-- toc -->' not in text: return False
    lines=['<!-- toc -->','**Contents**','']+[f'- [{h}](#{gh_slug(h)})' for h in heads]+['','<!-- /toc -->']
    new=TOC_RE.sub('\n'.join(lines),text)
    if new!=text: path.write_text(new,encoding='utf-8'); return True
    return False
def keep_short_tables(html):
    """Marks short tables so they move to the next page whole instead of spilling a row, and sets long
    run-log tables to the dense style so a 40-plus-row check table fits on one page.
    Tables in between are left to break, with the header row repeated."""
    html=re.sub(r'<!-- dense -->\s*<table>',lambda m:'<table class="dense">',html)
    html=re.sub(r'<!-- widefirst -->\s*<table>',lambda m:'<table class="wf">',html)
    def mark(m):
        block=m.group(0); n=block.count('<tr')
        if n<=12: return block.replace('<table>','<table class="keep">',1)
        if n>25: return block.replace('<table>','<table class="dense">',1)
        return block
    html=re.sub(r'<table>.*?</table>',mark,html,flags=re.S)
    # keep the line that introduces a short table with the table, so a heading and its intro never
    # stay behind on the previous page while the table moves on
    return re.sub(r'<p>(.*?)</p>(\s*)<table class="keep">',
                  lambda m:f'<p class="lead">{m.group(1)}</p>{m.group(2)}<table class="keep">',html,flags=re.S)
def to_html(body):
    md=markdown.Markdown(extensions=['tables','fenced_code','sane_lists','attr_list','toc'],extension_configs={'toc':{'permalink':False}})
    return keep_short_tables(md.convert(body)),[(t['id'],t['name']) for t in md.toc_tokens]
def run_date():
    """The day the documents are built for: the newest day in the run log the pipeline writes."""
    import doc_stamp
    return doc_stamp.current()['run_date']


def run_stamp():
    """The provenance line every released PDF carries on its first page.

    A reader who is forwarded one PDF, signed out, has only that file. Without this line the file cannot say which run
    it describes: the released summary and the bundle held no run date at all, so neither could be placed in time or
    traced to the data it quotes. (No figure is typed here on purpose: a date in this file is a figure the run owns.)"""
    import doc_stamp
    prov = doc_stamp.provenance()
    return f'Data through {prov["data_cutoff"]} · run {prov["run_id"]} · commit {prov["commit"][:7]}'


def section(i,doc,path_key,number_label,label=None,color=None,stamp=None):
    # Every released PDF is forwarded on its own, so it has to say which run it describes (check_pdfs.stamp_problem and
    # check_guide_rebuild both read this line). The dashboard redesign dropped it from the head by accident and left
    # both checks failing on every document; it is written here for every builder, so no caller can forget it.
    stamp = stamp if stamp is not None else run_stamp()
    if label is None: label,color=GROUPS[doc['group']]
    h,_toc=to_html(localise(doc['body'],doc['path'])); sid=f's{i}'
    h=re.sub(r'id="([^"]+)"',lambda m:f'id="{sid}-{m.group(1)}"',h)   # unique heading ids across the bundle
    kick=f'{label}' if not number_label else f'{label} &middot; {number_label}'
    # The document states no figures: the dashboard and the published JSON carry them, and every figure there is the
    # current run's. The strip says that in print the way the dashboard's own strip says what a page is for.
    strip=(f'<div class="strip">'
           f'<div class="k"><div class="klabel">Part of the set</div><div class="kval">{html.escape(label)}</div>'
           f'<div class="ref">Skills Gap: Courses vs Jobs &middot; project documentation</div></div>'
           f'<div class="k"><div class="klabel">Read with</div><div class="kval blue">The live dashboard</div>'
           f'<div class="ref">Every figure lives there, and it is the current run each time it opens</div></div>'
           f'<div class="k"><div class="klabel">What this is</div><div class="kval">The written record</div>'
           f'<div class="ref">Markdown in the repository is the source of truth behind this page</div></div>'
           f'</div>')
    head=(f'<div class="dochead"><div class="rule"></div>'
          f'<div class="kicker">{kick}</div>'
          f'<h1>{html.escape(doc["title"])}</h1>'
          f'<p class="purpose">{html.escape(doc["purpose"])}</p>'
          f'<div class="stamp">{html.escape(stamp)}</div></div>')
    page_css=''   # the first page of a document carries no running header (see string(...,first-except) in docs.css)
    return f'<section class="docsec" id="{sid}" style="page:{sid};--accent:{color}">{head}{strip}{h}</section>',page_css
def page_html(parts,css_extra,keywords,body_prefix=''):
    css=CSS.read_text(encoding='utf-8')+'\n'+'\n'.join(css_extra)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{PROJECT}</title>'
            f'<meta name="author" content="Adham Reda"><meta name="keywords" content="{keywords}"><style>{css}</style></head><body>{body_prefix}{"".join(parts)}</body></html>')
def number_label(path_key):
    m=re.search(r'/(\d\d)_',path_key); return f'Document {int(m.group(1))}' if m else ''
def main(force=False,diagrams=True):
    if diagrams:
        pass  # the bootstrap above puts every pipeline folder on the path
        import build_diagrams; build_diagrams.build(verbose=False)
    PDF_DIR.mkdir(parents=True,exist_ok=True)
    style_hash=hashlib.sha256(CSS.read_bytes()+Path(__file__).read_bytes()
                              +(ROOT/'pipeline'/'model'/'build_diagrams.py').read_bytes()).hexdigest()[:12]
    docs={}; changed_md=[]
    for key,grp in DOCS:
        path=ROOT/key
        if not path.exists(): print('missing',key); continue
        text,title,purpose,body,heads=parse(path)
        if refresh_md_toc(path,text,heads): changed_md.append(key)
        docs[key]=dict(group=grp,title=title,purpose=purpose,body=body,heads=heads,path=path,
                       hash=hashlib.sha256((body+title+purpose).encode()).hexdigest()[:12])
    built=[]; sections=[]; csss=[]
    for i,(key,d) in enumerate(docs.items(),1):
        sec,pcss=section(i,d,key,''); sections.append((key,sec)); csss.append(pcss)
        # the run date is part of the keyword: a document whose text did not change still has to say which day it
        # describes, or a release assembled on 12 December ships a page stamped "Data through 2026-12-11"
        out=PDF_DIR/(Path(key).stem+'.pdf'); kw=f'src:{d["hash"]} style:{style_hash} through:{run_date()}'
        if not force and out.exists() and has_keyword(out,kw): continue
        HTML(string=page_html([sec],[pcss],kw),base_url=str(ROOT)).write_pdf(out); built.append(out.name)
    # all documents in one file: cover, one contents page, then every document
    allkw='bundle '+' '.join(f'{d["hash"]}' for d in docs.values())+f' style:{style_hash} through:{run_date()}'
    authkw='bundle '+' '.join(d['hash'] for k,d in docs.items() if k not in GENERATED)+f' style:{style_hash} through:{run_date()}'
    bundle=PDF_DIR/'Skills-Gap-Project-Docs.pdf'
    action,why=aggregate_plan(bundle.name,bundle,allkw,authkw,force)
    if action=='refresh': record_refresh(bundle.name,authkw)
    if action=='build':
        rows=''.join(f'<div class="g"><div class="n"><i style="background:{_c}"></i></div><div class="t"><b>{label}</b><span>{GROUP_DESC[g]}</span></div></div>'
                     for g,(label,_c) in GROUPS.items())
        chips=''.join(f'<span>{l}</span>' for l,_c in GROUPS.values())
        cover=(f'<section class="cover">'
               f'<div class="band"><div class="mark"><i></i><i></i><i></i></div>'
               '<div class="kicker">Project documentation</div>'
               f'<h1>{PROJECT}</h1>'
               '<p>What the job market asks for, against what free online courses teach, per role family. '
               'Analysis, design, build record and reference for the data pipeline and the dashboard.</p>'
               f'<div class="chips">{chips}</div></div>'
               f'<div class="list"><div class="lbl">Inside</div>{rows}</div>'
               '<div class="note">Every fact keeps its source name and URL. Nothing is invented, estimated or '
               'currency-converted. The documents state no figures: the dashboard and the published JSON carry the '
               'current run, and the markdown in the repository is the source of truth behind every page here.</div>'
               f'<div class="foot">{html.escape(run_stamp())} &middot; '
               'adhamreda11.github.io/skills-gap-courses-vs-jobs &middot; '
               'github.com/AdhamrEDA11/skills-gap-courses-vs-jobs</div></section>')
        toc=('<section class="bundle-toc" style="page:s0"><h2 style="font-size:15pt;color:#0f2a4a;border-bottom:1pt solid #1f6fd1;padding-bottom:1.6mm;margin-top:0">Contents</h2>'
             '<p class="lead">The project definition set states the question, the scope and the requirements. The analysis and design set '
             'explains what the system answers and how it is built. The phase set records what was done and checked, and the '
             'reference holds the warehouse tables.</p>')
        last=None
        for i,(key,_) in enumerate(sections,1):
            d=docs[key]; label,color=GROUPS[d['group']]
            if d['group']!=last: toc+=f'<div class="grp" style="color:{color}">{label}</div>'; last=d['group']
            toc+=f'<a href="#s{i}">{html.escape(d["title"])}<small>{html.escape(d["purpose"])}</small></a>'
        toc+='</section>'
        # both keywords are written into the PDF: `all` says which version of every document it holds, `authored` is the
        # one the rebuild decision compares, and has_keyword can only find a keyword that is really in the file
        HTML(string=page_html([s for _,s in sections],csss,allkw+' '+authkw,cover+toc),base_url=str(ROOT)).write_pdf(bundle); built.append(bundle.name)
        record_aggregate(bundle.name,allkw,authkw)
    else: print(f'{bundle.name}: {why}')
    print('markdown contents refreshed:',changed_md or 'none'); print('PDFs built:',built or 'none (up to date)')
if __name__=='__main__': main('--force' in sys.argv,'--no-diagrams' not in sys.argv)
