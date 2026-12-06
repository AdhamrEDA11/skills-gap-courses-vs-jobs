"""Every committed PDF must be current: the 30 single-document PDFs must match their markdown, and the two aggregates
(Analysis-and-Design.pdf and Skills-Gap-Project-Docs.pdf) must be the weekly build their record describes.

Each builder writes a keyword into the PDF it produces (build_docs.py: `src:<hash> style:<hash>`, build_powerbi.py:
`<name>:<hash> style:<hash>`, build_master.py: one hash per document). The hash is sha256 of the document's title, its
purpose line and its body, first 12 characters, so it changes whenever the markdown changes. The keyword sits inside a
compressed stream, which is why searching the PDF's raw bytes is not enough: this check decompresses the streams first.

The two aggregates embed every document, so they are built once a week, on Monday, and on a manual dispatch (see
aggregates_due in build_docs.py). This check follows the same rule, from the same functions, so a skip and a pass cannot
disagree:
  a weekday run  accepts the copy built on the last Monday, provided docs/pdf/aggregates.json says which keyword that PDF
                 carries and when it was built, the PDF really carries that keyword, and the record is at most 7 days old
  a Monday run   requires every current document hash to be inside the aggregate, so a stale aggregate is never accepted
                 on the day it is due (a manual dispatch counts as a build day too)

  python pipeline/check_pdfs.py     exit 0 when every PDF is current, 1 with the PDFs that are not

A PDF that fails here was built from an older version of its markdown (or from nothing at all), so a reader sees a
document that no longer matches its source. Rebuild it: python pipeline/build_docs.py --force (or build_master.py,
build_powerbi.py for the aggregates and the Power BI guides).
"""
import hashlib,re,sys
from datetime import date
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
    """Every FlateDecode stream in the PDF, decompressed. Defined once, in build_docs, so the skip test and this check
    cannot disagree about whether a PDF is current."""
    return B.streams(raw)

def has_keyword(pdf,needle):
    """True when the 12-character hash is in the PDF, compressed or not."""
    return B.has_keyword(pdf,needle)

def documents():
    """[(markdown, pdf, [hashes that must be in the pdf])] for every single-document PDF that has a markdown source."""
    out=[];seen=set()
    for key,_grp in B.DOCS:                       # the 22 project documents, one PDF each
        md=B.DOCS_DIR/key;pdf=B.PDF_DIR/(Path(key).stem+'.pdf')
        if pdf.exists():out.append((md,pdf,[doc_hash(md)]));seen.add(pdf.name)
    for name in powerbi_outputs():                # the Power BI guides and design pages
        md=B.DOCS_DIR/(Path(name).stem+'.md');pdf=B.PDF_DIR/name
        if pdf.exists() and md.exists() and pdf.name not in seen:out.append((md,pdf,[doc_hash(md)]));seen.add(pdf.name)
    return out

def aggregate_problem(name,pdf,today=None):
    """None when the aggregate PDF is acceptable, or why it is not. On a build day it must carry every current document
    hash; on any other day it must be the file its record describes and that record must be at most 7 days old."""
    day=today or B.utc_today();pdf=Path(pdf)
    rec=B.aggregate_records().get(name)
    if not rec:return 'has no entry in docs/pdf/aggregates.json, so nothing records what it was built from'
    if not B.has_keyword(pdf,rec.get('keyword','')):return 'is not the file its build record describes'
    if B.aggregates_due(day):
        hashes=[doc_hash(B.DOCS_DIR/m) for m in BUNDLES[name]]
        missing=[h for h in hashes if not B.has_keyword(pdf,h)]
        if missing:return f'was not rebuilt for today: {len(missing)} of {len(hashes)} document hash(es) are not in it, and today is a build day'
        return None
    try:age=(day-date.fromisoformat(rec['built_on'])).days
    except (KeyError,ValueError):return 'has a build record with no readable date'
    if age>7:return f'was last built on {rec["built_on"]}, {age} days ago: the weekly build has been missed'
    return None

def check(today=None):
    """[(pdf name, why)] for every committed PDF that is not current, or has no builder in the repository."""
    bad=[]
    for md,pdf,hashes in documents():
        missing=[h for h in hashes if not has_keyword(pdf,h)]
        if missing:
            bad.append((pdf.name,f'built from a different version of {Path(md).name}: {len(missing)} of {len(hashes)} document hash(es) not in the PDF'))
    for name in BUNDLES:
        pdf=B.PDF_DIR/name
        if not pdf.exists():bad.append((name,'is missing: build it with python pipeline/build_master.py --force'));continue
        why=aggregate_problem(name,pdf,today)
        if why:bad.append((name,why))
    known={pdf.name for _md,pdf,_h in documents()}|set(BUNDLES)
    for pdf in sorted(B.PDF_DIR.glob('*.pdf')):
        if pdf.name not in known:bad.append((pdf.name,'no builder in the repository produces this PDF, so it cannot be checked: add it to build_docs.py, build_master.py or build_powerbi.py'))
    return bad

if __name__=='__main__':
    bad=check();n=len(documents())+len(BUNDLES)
    for name,why in bad:print('STALE',name,'-',why)
    print(f'{len(bad)} of {n} PDF(s) are not current' if bad else f'all {n} PDF(s) are current')
    raise SystemExit(1 if bad else 0)
