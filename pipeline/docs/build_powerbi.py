"""Render the DAX reference using the same definitions as the import model."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, hashlib, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML
import powerbi_kit as K
import star_files

ROOT = B.ROOT
DOCS_DIR = B.DOCS_DIR
PDF_DIR = B.PDF_DIR

DAX_CSS = """
pre { break-inside: auto; font-size: 6.6pt; line-height: 1.28; }
pre code { font-size: 6.6pt; }
"""


def fill_rows(text):
    def sub(m):
        import headline
        f = headline._path(m.group(1))
        if not f.exists():
            return m.group(2)
        with open(f, encoding='utf-8') as fh:
            return f'{sum(1 for _ in fh) - 1:,}'
    return re.sub(r'\{\{rows:([a-z_]+)\|([^}]*)\}\}', sub, text)


def build_doc(src_name, out_name, label, color, keyword, force=False, css_extra='', *, read_only=False):
    src = DOCS_DIR / src_name
    if not src.exists():
        print('missing', src_name)
        return
    out = PDF_DIR / out_name
    text, title, purpose, body, heads = B.parse(src)
    # The keyword hashes the document as committed, before the row-count markers are filled: check_pdfs hashes the
    # markdown file itself, and a document that carries `{{rows:table|}}` could otherwise never match the PDF it built.
    raw = body
    body = fill_rows(body)
    if not read_only and B.refresh_md_toc(src, text, heads):
        text, title, purpose, body, heads = B.parse(src)
        raw = body
        body = fill_rows(body)
    doc = dict(group='master', path=src, title=title, purpose=purpose, body=body, heads=heads)
    h = hashlib.sha256((raw + title + purpose).encode()).hexdigest()[:12]
    style = hashlib.sha256(B.CSS.read_bytes() + Path(__file__).read_bytes()).hexdigest()[:12]
    import doc_stamp
    prov = doc_stamp.provenance()
    stamp = B.run_stamp()
    kw = f'{keyword}:{h} style:{style} stamp:{prov["run_id"]}:{prov["commit"][:7]}:{prov["data_cutoff"]}'
    if not force and out.exists() and B.has_keyword(out,kw):
        print(out.name, 'up to date')
        return
    sec, _pc = B.section(1, doc, src_name, '', label=label, color=color, stamp=stamp)
    page = B.page_html([sec], [css_extra], kw)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML(string=page, base_url=str(DOCS_DIR)).write_pdf(out)
    print('built', out.name)


if __name__ == '__main__':
    guide_only = '--guide-only' in sys.argv
    force = guide_only or '--force' in sys.argv
    if not guide_only:
        star_files.write_reference(ROOT)
    build_doc('DAX-Measures.md', 'DAX-Measures.pdf', 'Measure library', K.PURPLE, 'dax', force, DAX_CSS, read_only=guide_only)
