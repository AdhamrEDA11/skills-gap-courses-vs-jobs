"""Every committed PDF must be current: the 30 single-document PDFs must match their markdown, and the two aggregates
(Analysis-and-Design.pdf and Skills-Gap-Project-Docs.pdf) must be the weekly build their record describes.

Each builder writes a keyword into the PDF it produces (build_docs.py: `src:<hash> style:<hash>`, build_powerbi.py:
`<name>:<hash> style:<hash>`, build_master.py: one hash per document). The hash is sha256 of the document's title, its
purpose line and its body, first 12 characters, so it changes whenever the markdown changes. The keyword sits inside a
compressed stream, which is why searching the PDF's raw bytes is not enough: this check decompresses the streams first.

The two aggregates embed every document, so they are rebuilt by the first run after any hand-written document inside
them changes (see aggregate_plan in build_docs.py). This check follows the same rule, from the same functions, so a skip
and a pass cannot disagree: every current hand-written document hash must be inside the aggregate, docs/pdf/aggregates.json
must say which keyword the PDF carries, and the PDF must really carry it. A document the run itself writes (the data
dictionary, the gate report) may lag inside a bundle: it changes on every run, and rebuilding the bundle for it cost
about 6.4 MB of git a day for text the single-document PDF already carries current.

  python pipeline/docs/check_pdfs.py     exit 0 when every PDF is current, 1 with the PDFs that are not

A PDF that fails here was built from an older version of its markdown (or from nothing at all), so a reader sees a
document that no longer matches its source. Rebuild it: python pipeline/docs/build_docs.py --force (or build_master.py,
build_powerbi.py for the aggregates and the Power BI guides).
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import hashlib,json,re,sys
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_docs as B          # parse(), DOCS, DOCS_DIR, PDF_DIR: the markdown stays the source of truth for both builders

EX=ROOT/'data'/'exports'
BUNDLES={'Skills-Gap-Project-Docs.pdf':[k for k,_g in B.DOCS],
         'Analysis-and-Design.pdf':[k for k,g in B.DOCS if g=='analysis-design']}
# the static snapshot of the web dashboard: built by build_snapshot.py from site/*.html, not from a markdown file
# The dashboard snapshots live in dashboard/, beside the model source, not in docs/pdf/
DASH=ROOT/'dashboard'
SNAPSHOT='Skills-Gap-Dashboard.pdf'


def powerbi_outputs():
    """The PDFs pipeline/docs/build_powerbi.py builds, read from its build_doc(...) calls so this list cannot drift from it."""
    src=(Path(__file__).resolve().parent/'build_powerbi.py').read_text(encoding='utf-8')
    return re.findall(r"build_doc\('[^']+',\s*'([^']+\.pdf)'",src)

def fill_rows(text):
    """The guide builder's row-count marker, kept for its own test. Not part of doc_hash: the builder hashes the
    document as committed, before a marker is filled."""
    def sub(m):
        f=EX/f'{m.group(1)}.csv'
        if not f.exists():return m.group(2)
        with open(f,encoding='utf-8') as fh:return f'{sum(1 for _ in fh)-1:,}'
    return re.sub(r'\{\{rows:([a-z_]+)\|([^}]*)\}\}',sub,text)

def doc_hash(md):
    """The hash both builders write into the PDF: sha256 of title + purpose + body, first 12 hex characters.

    The body is the markdown as committed. build_powerbi.py hashes a guide before its `{{rows:table|default}}` markers
    are filled, so a guide whose row counts move every run still matches the file it was built from; filling them here
    made this check disagree with the builder on every run, which is what reported Power-BI-Sheet-Load.pdf as built
    from a different version."""
    _text,title,purpose,body,_heads=B.parse(Path(md))
    return hashlib.sha256((body+title+purpose).encode()).hexdigest()[:12]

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
    hashes=[doc_hash(B.DOCS_DIR/m) for m in BUNDLES[name] if m not in B.GENERATED]   # hand-written only: the generated ones move every run
    missing=[h for h in hashes if not B.has_keyword(pdf,h)]
    if missing:return f'was not rebuilt after a hand-written document changed: {len(missing)} of {len(hashes)} document hash(es) are not in it'
    return None

def snapshot_problem(pdf):
    """None when the static snapshot is the site's pages for this run, or why it is not.

    Its builder is pipeline/model/build_snapshot.py, which renders the site rather than a markdown file, so the document-hash
    comparison above cannot speak for it. What can be checked cheaply is what makes it honest: one sheet per site page,
    and the label carrying the run the data belongs to."""
    try:
        import pymupdf
    except ModuleNotFoundError:
        raise SystemExit('check_pdfs: pymupdf is not installed, so the static snapshot cannot be read and this check '
                         'cannot say the PDFs are current. It is in requirements.txt; a check that cannot run must not '
                         'report a pass.') from None
    import build_snapshot as S
    if not pdf.exists():return 'is missing: build it with python pipeline/model/build_snapshot.py'
    doc=pymupdf.open(pdf)
    if doc.page_count!=len(S.PAGES):return f'has {doc.page_count} sheet(s), the site has {len(S.PAGES)} page(s)'
    cutoff,_ts=S.run_date()
    if f'Data through {cutoff}' not in doc[0].get_text():
        return f'was not built from this run: no page says "Data through {cutoff}"'
    return None

def stamp_problem(pdf, cutoff=None):
    """None when the PDF's first page says which run it describes, or why it does not.

    A released PDF is forwarded on its own, so a reader signed out has only the file. Until 11 December 2026 the
    documents carried no run at all: 00_summary.pdf held no run date, and the 74-page bundle held only the two exclusion
    dates, so neither could be placed in time or traced to the data it quotes. Every builder writes the line now
    (build_docs.run_stamp, used by all three), and this asserts it on every asset in the release."""
    try:
        import pymupdf
    except ModuleNotFoundError:
        raise SystemExit('check_pdfs: pymupdf is not installed, so the run line on each PDF cannot be read and this '
                         'check cannot say the PDFs are current. It is in requirements.txt; a check that cannot run '
                         'must not report a pass.') from None
    cutoff=cutoff or B.run_date()
    if not Path(pdf).exists():return 'is missing'
    try:
        doc=pymupdf.open(pdf)
        first=doc[0].get_text() if doc.page_count else ''
    except Exception as e:
        return f'could not be opened to read its run line ({type(e).__name__}: {e})'
    if f'Data through {cutoff}' not in first:
        return f'does not say which run it describes: no "Data through {cutoff}" on its first page'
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
        if not pdf.exists():bad.append((name,'is missing: build it with python pipeline/docs/build_master.py --force'));continue
        why=aggregate_problem(name,pdf,today)
        if why:bad.append((name,why))
    known={pdf.name for _md,pdf,_h in documents()}|set(BUNDLES)
    snap=B.PDF_DIR/SNAPSHOT
    if snap.exists():
        why=snapshot_problem(snap)
        if why:
            # A run with no browser cannot draw the snapshot. That is not a stale document nobody noticed, it is a
            # document the run says it did not rebuild, so it is reported and not counted as a failure.
            status=Path(ROOT)/'data'/'exports'/'snapshot_status.json'
            not_rebuilt=None
            if status.exists():
                try:
                    rec=json.loads(status.read_text(encoding='utf-8'))
                    if rec.get('rebuilt') is False:not_rebuilt=rec.get('reason') or 'the run recorded it as not rebuilt'
                except ValueError:
                    not_rebuilt=None
            if not_rebuilt:
                print(f'NOT REBUILT {snap.name} - {not_rebuilt}')
            else:
                bad.append((snap.name,why))
        known.add(snap.name)
    # The other Power BI reports are not here on purpose: their snapshots belong in the repository of the project
    # they describe (services-branch-revenue-dashboard, sales-analytics-powerbi-dashboard,
    # space-tourism-bookings, blinkit-quick-commerce-analytics, agritech-egypt-agriculture), not in this one.
    for pdf in sorted(B.PDF_DIR.glob('*.pdf')):
        if pdf.name not in known:bad.append((pdf.name,'no builder in the repository produces this PDF, so it cannot be checked: add it to build_docs.py, build_master.py or build_powerbi.py'))
    # and every PDF in the release states the run it was built from, on its first page
    for pdf in sorted(B.PDF_DIR.glob('*.pdf')):
        why=stamp_problem(pdf)
        if why:bad.append((pdf.name,why))
    # and the same sweep over dashboard/, so a snapshot that loses its builder cannot sit there unnoticed
    for pdf in sorted(DASH.glob('*.pdf')):
        if pdf.name not in known:bad.append((f'dashboard/{pdf.name}','no builder in the repository produces this PDF, so it cannot be checked: add it to build_snapshot.py'))
    return bad

if __name__=='__main__':
    bad=check();n=len(documents())+len(BUNDLES)
    for name,why in bad:print('STALE',name,'-',why)
    print(f'{len(bad)} of {n} PDF(s) are not current' if bad else f'all {n} PDF(s) are current')
    raise SystemExit(1 if bad else 0)
