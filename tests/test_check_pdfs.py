"""The PDF freshness check must catch a PDF that no longer matches its markdown. Run: python tests/test_check_pdfs.py"""
import sys,tempfile,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline'))
import check_pdfs as C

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


def test_every_committed_pdf_matches_its_markdown():
    bad=C.check()
    assert not bad,bad


if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
