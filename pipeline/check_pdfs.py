"""Every committed PDF must match the markdown it was built from.

Each builder writes a keyword into the PDF it produces (build_docs.py: `src:<hash> style:<hash>`, build_powerbi.py:
`<name>:<hash> style:<hash>`, build_master.py: one hash per document). The hash is sha256 of the document's title, its
purpose line and its body, first 12 characters, so it changes whenever the markdown changes. The keyword sits inside a
compressed stream, which is why searching the PDF's raw bytes is not enough: this check decompresses the streams first.

  python pipeline/check_pdfs.py     exit 0 when every PDF matches its markdown, 1 with the PDFs that do not

A PDF that fails here was built from an older version of its markdown (or from nothing at all), so a reader sees a
document that no longer matches its source. Rebuild it: python pipeline/build_docs.py --force (or build_master.py,
build_powerbi.py for the bundles and the Power BI guides).
"""
import hashlib,re,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_docs as B          # parse(), DOCS, DOCS_DIR, PDF_DIR: the markdown stays the source of truth for both builders

EX=ROOT/'data'/'exports'
BUNDLES={'Skills-Gap-Project-Docs.pdf':[k for k,_g in B.DOCS],
         'Analysis-and-Design.pdf':[k for k,g in B.DOCS if g=='analysis-design']}


def powerbi_outputs():
    """The PDFs pipeline/build_powerbi.py builds, read from its build_doc(...) calls so this list cannot drift from it."""
    src=(Path(__file__).resolve().parent/'build_powerbi.py').read_text(encoding='utf-8')
    return re.findall(r"build_doc\('[^']+',\s*'([^']+\.pdf)'",src)

def fill_rows(text):
    """build_powerbi.py replaces {{rows:table|default}} with the export's row count before hashing; the same rule here."""
    def sub(m):
        f=EX/f'{m.group(1)}.csv'
        if not f.exists():return m.group(2)
        with open(f,encoding='utf-8') as fh:return f'{sum(1 for _ in fh)-1:,}'
    return re.sub(r'\{\{rows:([a-z_]+)\|([^}]*)\}\}',sub,text)

def doc_hash(md):
    """The hash both builders write into the PDF: sha256 of title + purpose + body, first 12 hex characters."""
    _text,title,purpose,body,_heads=B.parse(Path(md))
    return hashlib.sha256((fill_rows(body)+title+purpose).encode()).hexdigest()[:12]

def streams(raw):
    """Every FlateDecode stream in the PDF, decompressed: the page text and the metadata keyword live in these."""
    for m in re.finditer(rb'stream\r?\n(.*?)endstream',raw,re.S):
        try:yield zlib.decompress(m.group(1))
        except zlib.error:continue

def has_keyword(pdf,needle):
    """True when the 12-character hash is in the PDF, compressed or not."""
    raw=Path(pdf).read_bytes()
    if needle.encode() in raw:return True
    return any(needle.encode() in s for s in streams(raw))

def documents():
    """[(markdown or None, pdf, [hashes that must be in the pdf])] for every PDF in docs/pdf that has a markdown source."""
    out=[];seen=set()
    for key,_grp in B.DOCS:                       # the 22 project documents, one PDF each
        md=B.DOCS_DIR/key;pdf=B.PDF_DIR/(Path(key).stem+'.pdf')
        if pdf.exists():out.append((md,pdf,[doc_hash(md)]));seen.add(pdf.name)
    for name in powerbi_outputs():                # the Power BI guides and design pages
        md=B.DOCS_DIR/(Path(name).stem+'.md');pdf=B.PDF_DIR/name
        if pdf.exists() and md.exists() and pdf.name not in seen:out.append((md,pdf,[doc_hash(md)]));seen.add(pdf.name)
    for name,members in BUNDLES.items():          # the two bundles carry one hash per document inside them
        pdf=B.PDF_DIR/name
        if pdf.exists():out.append((None,pdf,[doc_hash(B.DOCS_DIR/m) for m in members]));seen.add(name)
    return out

def check():
    """[(pdf name, why)] for every committed PDF that does not match its markdown, or has no markdown source."""
    bad=[]
    for md,pdf,hashes in documents():
        missing=[h for h in hashes if not has_keyword(pdf,h)]
        if missing:
            src=Path(md).name if md else 'its documents'
            bad.append((pdf.name,f'built from a different version of {src}: {len(missing)} of {len(hashes)} document hash(es) not in the PDF'))
    known={pdf.name for _md,pdf,_h in documents()}
    for pdf in sorted(B.PDF_DIR.glob('*.pdf')):
        if pdf.name not in known:bad.append((pdf.name,'no builder in the repository produces this PDF, so it cannot be checked: add it to build_docs.py, build_master.py or build_powerbi.py'))
    return bad

if __name__=='__main__':
    bad=check();n=len(documents())
    for name,why in bad:print('STALE',name,'-',why)
    print(f'{len(bad)} of {n} PDF(s) do not match their markdown' if bad else f'all {n} PDF(s) match their markdown')
    raise SystemExit(1 if bad else 0)
