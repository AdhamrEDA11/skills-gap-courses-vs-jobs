"""The PDF freshness check must catch a PDF that no longer matches its markdown. Run: python tests/test_check_pdfs.py"""
import json,os,sys,tempfile,zlib
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline'))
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


def test_every_committed_pdf_matches_its_markdown():
    """On a plain day every committed PDF must match its markdown. The build-day rebuild rule is checked by
    pipeline/check_pdfs.py in the step that runs before this one, with the real environment."""
    bad=no_dispatch(C.check)
    assert not bad,bad

# A run with no browser cannot draw the dashboard snapshot. That must be reported, not passed off as current, and it
# must not fail the run either: the record the run writes is what makes the difference, so both states are checked here.
import json as _json
status = ROOT / 'data' / 'exports' / 'snapshot_status.json'
try:
    status.parent.mkdir(parents=True, exist_ok=True)
    status.write_text(_json.dumps({'rebuilt': False, 'reason': 'no headless Chrome on this runner'}), encoding='utf-8')
    with_status = C.check()
    assert not [b for b in with_status if 'Skills-Gap-Dashboard' in b[0]], (
        f'a snapshot the run recorded as not rebuilt was still reported as a failure: {with_status}')
    status.unlink()
    without = C.check()
    assert [b for b in without if 'Skills-Gap-Dashboard' in b[0]], (
        'a stale snapshot with no record of why was not reported: nothing would tell a reader it is old')
finally:
    if status.exists():
        status.unlink()




AGG='Skills-Gap-Project-Docs.pdf'

def aggregate_fixture(d,built_on,record_kw,pdf_kw=None,hashes=(),extra=''):
    """A fake aggregate PDF carrying pdf_kw and `extra` (the hand-written keyword a real bundle also carries), plus the
    record that says which keyword it carries and when it was built."""
    pdf=Path(d)/AGG
    def text(kw):return f'bundle {kw} {" ".join(hashes)} style:deadbeefcafe {extra}'.replace('  ',' ')
    write_pdf(pdf,text(pdf_kw if pdf_kw is not None else record_kw))
    rec=Path(d)/'aggregates.json'
    rec.write_text(json.dumps({AGG:{'built_on':built_on,'keyword':text(record_kw)}}))
    return AGG,pdf,rec

def no_dispatch(fn):
    """Run fn with DOCS_AGGREGATES cleared, then put it back. A manual dispatch exports DOCS_AGGREGATES=now for the whole
    job, so the Tests step inherits it: a test that means a plain day must not read it, or it fails only in CI."""
    old=os.environ.pop('DOCS_AGGREGATES',None)
    try:return fn()
    finally:
        if old is not None:os.environ['DOCS_AGGREGATES']=old


def with_record(rec,fn):
    """Run fn with the aggregate record pointed at a temp file and no dispatch override, then put both back."""
    old=B.AGGREGATE_RECORD;B.AGGREGATE_RECORD=rec
    try:return no_dispatch(fn)
    finally:B.AGGREGATE_RECORD=old


def test_a_weekday_document_change_rebuilds_the_aggregate():
    """7 December built the aggregate. On Sunday the 13th a page has changed: the builder must rebuild it and the check
    must fail until it has, because a weekday edit is published in the bundle the same day, not on the next Monday."""
    d=tempfile.mkdtemp();name,pdf,rec=aggregate_fixture(d,'2026-12-07','aaaaaa')
    sunday=date(2026,12,13)
    def run():
        action,why=B.aggregate_plan(name,pdf,'bundle bbbbbb style:deadbeefcafe',today=sunday)
        assert action=='build' and 'document changed' in why, (action,why)
        assert C.aggregate_problem(name,pdf,sunday)
    with_record(rec,run)


def test_an_aggregate_missing_one_document_hash_is_not_accepted():
    """The aggregate must carry every current document hash, so a copy from before one document changed fails and the
    builder rebuilds it. The same fixture with every hash inside it passes."""
    d=tempfile.mkdtemp();monday=date(2026,12,14)
    written=[m for m in C.BUNDLES[AGG] if m not in B.GENERATED]
    hashes=[C.doc_hash(B.DOCS_DIR/m) for m in written]
    name,pdf,rec=aggregate_fixture(d,'2026-12-12','aaaaaa',hashes=hashes[1:])   # one hand-written document's hash missing
    def stale():
        assert C.aggregate_problem(name,pdf,monday),'a stale aggregate passed'
        assert B.aggregate_plan(name,pdf,'bundle bbbbbb style:deadbeefcafe',today=monday)[0]=='build'
    with_record(rec,stale)
    d2=tempfile.mkdtemp();name,pdf,rec=aggregate_fixture(d2,'2026-12-14','aaaaaa',hashes=hashes)
    def fresh():
        assert C.aggregate_problem(name,pdf,monday) is None
    with_record(rec,fresh)


def test_a_generated_document_alone_does_not_rebuild_the_aggregate():
    """The data dictionary and the gate report are written by the run and change every day. A bundle that carries them
    one run behind is accepted and refreshed rather than rebuilt: rebuilding it daily cost about 6.4 MB of git a day for
    text the single-document PDF already carries current."""
    d=tempfile.mkdtemp();monday=date(2026,12,14)
    written=[C.doc_hash(B.DOCS_DIR/m) for m in C.BUNDLES[AGG] if m not in B.GENERATED]
    generated=[C.doc_hash(B.DOCS_DIR/m) for m in C.BUNDLES[AGG] if m in B.GENERATED]
    assert generated,'the bundle holds at least one generated document'
    authkw='bundle '+' '.join(written)+' style:deadbeefcafe'
    name,pdf,rec=aggregate_fixture(d,'2026-12-14','aaaaaa',hashes=written,extra=authkw)   # hand-written current, generated lagging
    def run():
        assert C.aggregate_problem(name,pdf,monday) is None
        action,why=B.aggregate_plan(name,pdf,'bundle bbbbbb style:deadbeefcafe',authkw,today=monday)
        assert action=='refresh' and 'hand-written' in why,(action,why)
    with_record(rec,run)


def test_an_aggregate_with_no_build_record_is_rebuilt():
    """Nothing records what the file was built from, so it cannot be vouched for: the builder rebuilds it."""
    d=tempfile.mkdtemp();name,pdf,rec=aggregate_fixture(d,'2026-12-06','aaaaaa')
    def run():
        Path(rec).unlink()
        action,why=B.aggregate_plan(name,pdf,'bundle bbbbbb style:deadbeefcafe',today=date(2026,12,14))
        assert action=='build' and 'no build record' in why,(action,why)
        assert C.aggregate_problem(name,pdf,date(2026,12,14))
    with_record(rec,run)


def test_a_record_that_does_not_describe_the_pdf_is_not_trusted():
    """The record cannot vouch for a PDF it does not describe: the keyword it names has to be inside the file."""
    d=tempfile.mkdtemp();name,pdf,rec=aggregate_fixture(d,'2026-12-13','aaaaaa',pdf_kw='cccccc')
    def run():
        assert B.aggregate_plan(name,pdf,'bundle aaaaaa style:deadbeefcafe',today=date(2026,12,13))[0]=='build'
        assert C.aggregate_problem(name,pdf,date(2026,12,13))
    with_record(rec,run)


def test_a_current_aggregate_is_not_rebuilt_on_a_monday():
    """A Monday with no document change must not spend 6.4 MB: the record's date moves, the PDF stays."""
    d=tempfile.mkdtemp();monday=date(2026,12,7)
    hashes=[C.doc_hash(B.DOCS_DIR/m) for m in C.BUNDLES[AGG]]
    name,pdf,rec=aggregate_fixture(d,'2026-12-07','aaaaaa',hashes=hashes)
    def run():
        assert B.aggregate_plan(name,pdf,f'bundle aaaaaa {" ".join(hashes)} style:deadbeefcafe',today=monday)[0]=='refresh'
        assert C.aggregate_problem(name,pdf,monday) is None
    with_record(rec,run)


def test_the_weekday_is_not_part_of_the_rule():
    """Every day is a build day when a document changed, so the same fixture gives the same answer on a Wednesday and
    on a Monday."""
    d=tempfile.mkdtemp();name,pdf,rec=aggregate_fixture(d,'2026-12-07','aaaaaa')
    def run():
        for day in (date(2026,12,9), date(2026,12,14)):
            assert B.aggregate_plan(name,pdf,'bundle bbbbbb style:deadbeefcafe',today=day)[0]=='build'
            assert C.aggregate_problem(name,pdf,day)
    with_record(rec,run)


if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
