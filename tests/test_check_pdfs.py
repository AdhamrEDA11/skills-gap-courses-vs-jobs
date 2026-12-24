"""The PDF freshness check must catch a PDF that no longer matches its markdown. Run: python tests/test_check_pdfs.py"""
import json,os,sys,tempfile,zlib
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_pdfs as C
import build_docs as B

MD='# A document\n> What it is for.\n\nBody line one.\n'


def write_pdf(path,text,compress=True):
    """The smallest PDF that carries a keyword the way weasyprint does: inside a compressed stream."""
    body=zlib.compress(text.encode()) if compress else text.encode()
    Path(path).write_bytes(b'%PDF-1.4\n1 0 obj\n<< /Length 1 >>\nstream\n'+body+b'\nendstream\nendobj\n%%EOF\n')


def md_in(d,text=MD):
    p=Path(d)/'a.md';p.write_text(text);return p


def test_the_hash_changes_when_the_markdown_changes():
    d=tempfile.mkdtemp();p=md_in(d);h1=C.doc_hash(p)
    p.write_text(MD+'Body line two.\n');h2=C.doc_hash(p)
    assert h1!=h2 and len(h1)==12 and all(c in '0123456789abcdef' for c in h1)


def test_the_keyword_is_found_compressed_and_plain():
    d=tempfile.mkdtemp();p=md_in(d);h=C.doc_hash(p)
    pdf=Path(d)/'a.pdf'
    write_pdf(pdf,f'src:{h} style:deadbeefcafe')
    assert C.has_keyword(pdf,h) is True
    write_pdf(pdf,f'src:{h} style:deadbeefcafe',compress=False)
    assert C.has_keyword(pdf,h) is True


def test_a_stale_pdf_is_not_matched():
    """A PDF built before the last markdown edit carries the old hash, so the current one is missing from it."""
    d=tempfile.mkdtemp();p=md_in(d)
    old=C.doc_hash(p);p.write_text(MD+'Body line two.\n');new=C.doc_hash(p)
    pdf=Path(d)/'a.pdf';write_pdf(pdf,f'src:{old} style:deadbeefcafe')
    assert C.has_keyword(pdf,new) is False
    assert C.has_keyword(pdf,old) is True


def test_fill_rows_counts_the_export():
    d=Path(tempfile.mkdtemp());(d/'t.csv').write_text('a,b\n1,2\n3,4\n')
    old=C.EX;C.EX=d
    try:
        assert C.fill_rows('{{rows:t|0}} rows')=='2 rows'
        assert C.fill_rows('{{rows:missing|unknown}} rows')=='unknown rows'
    finally:C.EX=old


def test_the_hash_does_not_read_the_exports():
    """The hash is of the committed body: a {{rows:...}} marker is not filled before hashing, or a guide whose counts
    move every run could never match the PDF its builder wrote."""
    d=Path(tempfile.mkdtemp());(d/'t.csv').write_text('a\n1\n2\n')
    p=md_in(d, MD+'\n{{rows:t|0}} rows\n')
    old=C.EX
    try:
        C.EX=Path(tempfile.mkdtemp()); h_empty=C.doc_hash(p)
        C.EX=d; h_full=C.doc_hash(p)
    finally:
        C.EX=old
    assert h_empty==h_full


def test_every_committed_pdf_matches_its_markdown():
    """On a plain day every committed PDF must match its markdown. The build-day rebuild rule is checked by
    pipeline/docs/check_pdfs.py in the step that runs before this one, with the real environment."""
    bad=no_dispatch(C.check)
    assert not bad,bad

# A run with no browser cannot draw the dashboard snapshot. That must be reported, not passed off as current, and it
# must not fail the run either: the record the run writes is what makes the difference. Both directions are checked
# where they apply, because in a run that has just rebuilt the snapshot there is nothing stale to report at all - run
# 119 failed here for assuming the tree's PDF was behind.
import json as _json
status = ROOT / 'data' / 'exports' / 'snapshot_status.json'
snap = C.B.PDF_DIR / C.SNAPSHOT   # the snapshot lives with the published PDFs, not in dashboard/
stale_before = C.snapshot_problem(snap) if snap.exists() else ''   # no snapshot in the tree is nothing to report
try:
    status.parent.mkdir(parents=True, exist_ok=True)
    status.write_text(_json.dumps({'rebuilt': False, 'reason': 'no headless Chrome on this runner'}), encoding='utf-8')
    with_status = C.check()
    assert not [b for b in with_status if 'Skills-Gap-Dashboard' in b[0]], (
        f'a snapshot the run recorded as not rebuilt was still reported as a failure: {with_status}')
    status.unlink()
    if stale_before:
        without = C.check()
        assert [b for b in without if 'Skills-Gap-Dashboard' in b[0]], (
            'a stale snapshot with no record of why was not reported: nothing would tell a reader it is old')
finally:
    if status.exists():
        status.unlink()
