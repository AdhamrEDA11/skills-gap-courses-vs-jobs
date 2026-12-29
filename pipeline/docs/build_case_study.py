"""Builds docs/case-study.pdf from docs/case-study.md, in the same design as every other document.

Run it by hand after editing the markdown: the documents are static now, and no run rebuilds them.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML


def main():
    md = B.DOCS_DIR / 'case-study.md'
    text, title, purpose, body, heads = B.parse(md)
    doc = dict(group='project', title=title, purpose=purpose, body=body, heads=heads, path=md)
    sec, _css = B.section(0, doc, 'case-study.md', '')
    out = B.DOCS_DIR / 'case-study.pdf'
    HTML(string=B.page_html([sec], [], 'case study'), base_url=str(B.ROOT)).write_pdf(out)
    print(f'built {out.relative_to(B.ROOT)}')


if __name__ == '__main__':
    main()
