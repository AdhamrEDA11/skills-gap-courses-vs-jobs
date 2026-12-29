#!/usr/bin/env python3
"""The poster as the first page of a document: A4, no crop, no stretch.

The poster is 4800x6000, which is 4:5. An A4 page is 210x297mm, which is 0.707, so the poster cannot fill the page at its
own proportions. Filling the height would cut 13.8mm off each side - the SG badge, the right-hand name block and the QR
code all sit inside that margin. Stretching it to the page would distort every circle and every letter on it. So it fills
the width instead, at exactly the size it was drawn, and the 34.5mm that is left over is spent on the poster's own two
edge colours, read from the poster itself: white above the header, and the light-blue band that closes the poster below
the last row. Neither join shows a seam, so the page reads as one design rather than a picture pasted onto a sheet.

The point of doing it here rather than in the PDF by hand is that the document can be rebuilt: every run of
`python pipeline/docs/build_system_design.py` puts this cover back, from the same committed poster, with the same
geometry. Nothing about the cover is typed into the PDF.

  python pipeline/docs/cover_poster.py --out /tmp/cover.pdf        the A4 cover page on its own
  python pipeline/docs/cover_poster.py --in DOC --out /tmp/x.pdf   the same document with the poster as page 1

PyMuPDF only, which the document checks already require (requirements.txt).
"""
import argparse
import os
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
POSTER = ROOT / 'images' / 'cover' / 'skills-gap-poster.png'
DOC = ROOT / 'Analysis-and-Design' / 'Skills-Gap-System-Analysis-and-Design.pdf'

MM = 72 / 25.4                  # PostScript points in a millimetre
A4 = (210 * MM, 297 * MM)       # the page size every document in this set uses
HEAD_MM = 16.0                  # white head-room above the poster's own header bar; the rest of the 34.5mm goes below


def _pixmap(poster):
    pix = fitz.Pixmap(str(poster))
    return fitz.Pixmap(pix, 0) if pix.alpha else pix


def _rgb(pix, x, y):
    """A pixel as a colour PyMuPDF can fill with, so the bands are the poster's own colours and not a guess."""
    return tuple(v / 255 for v in pix.pixel(x, y)[:3])


def plan(poster=POSTER):
    """Where the poster goes on an A4 page, and the colours that continue it into the space left over.

    Both covers read this: the document that is rebuilt by replacing page 1 (draw_cover, below) and the master that
    WeasyPrint lays out from HTML (html and css, below). One set of numbers, so the two documents cannot drift apart.
    """
    pix = _pixmap(poster)
    pw, ph = pix.width, pix.height
    W, H = A4
    if ph / pw > H / W:
        raise SystemExit(f'{poster}: taller than A4, which this cover does not place; the poster in this repository is '
                         'wider than A4 and fills the width')
    h = W * ph / pw
    head = min(HEAD_MM * MM, H - h)
    top, bottom = _rgb(pix, 0, 0), _rgb(pix, 0, ph - 1)
    return dict(poster=Path(poster), w=W, h=h, head=head, bottom_mm=(H - head - h) / MM,
                top_rgb=top, bottom_rgb=bottom,
                top_hex='#%02x%02x%02x' % tuple(round(v * 255) for v in top),
                bottom_hex='#%02x%02x%02x' % tuple(round(v * 255) for v in bottom))


def draw_cover(page, poster=POSTER):
    """Draw the poster on an A4 page at its own proportions and continue its edges into the space left over."""
    g = plan(poster)
    W, H = A4
    page.draw_rect(fitz.Rect(0, 0, W, H), color=None, fill=g['bottom_rgb'])
    page.draw_rect(fitz.Rect(0, 0, W, g['head']), color=None, fill=g['top_rgb'])
    rect = fitz.Rect(0, g['head'], W, g['head'] + g['h'])
    page.insert_image(rect, filename=str(g['poster']))
    return rect


def html(poster=POSTER, src=None):
    """The same cover as markup, for a document WeasyPrint lays out. `src` is relative to the HTML's base_url."""
    g = plan(poster)
    src = src or ('../' + g['poster'].relative_to(ROOT).as_posix())
    return (f'<section class="cv"><div class="cvhead" style="height:{g["head"] / MM:.2f}mm;'
            f'background:{g["top_hex"]}"></div>'
            f'<img class="cvposter" src="{src}" alt="Skills Gap: Courses vs Jobs, the poster this document belongs to" '
            f'style="width:{g["w"] / MM:.2f}mm;height:{g["h"] / MM:.2f}mm"></section>')


def css(poster=POSTER):
    """The page and section rules the markup above needs: a full-bleed A4 page in the poster's own bottom colour."""
    g = plan(poster)
    return (f'@page coverL{{margin:0;background:{g["bottom_hex"]};'
            '@top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}\n'
            f'.cv{{page:coverL;width:{g["w"] / MM:.2f}mm;height:297mm;background:{g["bottom_hex"]};overflow:hidden;'
            'break-after:page;margin:0;padding:0;position:relative}\n'
            '.cv .cvhead{display:block;width:100%}\n'
            '.cv .cvposter{display:block;margin:0;padding:0;border:0}\n')


def cover_page(poster=POSTER):
    """A one-page PDF holding the cover, for a caller that wants to place it itself."""
    doc = fitz.open()
    draw_cover(doc.new_page(width=A4[0], height=A4[1]), poster)
    return doc


def rebuild(src=DOC, out=None, poster=POSTER):
    """The document with the poster as page 1. Page 1 is the cover slot, so it is replaced and no page is added or lost.

    Replacing rather than prepending keeps this idempotent: run it on the document it produced and page 1 is the cover
    again, so a run that rebuilds the documents cannot put the old cover back or stack two covers in front of the text.
    """
    src = Path(src)
    out = Path(out or src)
    body = fitz.open(src)
    if body.page_count < 2:
        raise SystemExit(f'{src} has {body.page_count} page(s): there is no document behind the cover to keep')
    doc = fitz.open()
    draw_cover(doc.new_page(width=A4[0], height=A4[1]), poster)
    doc.insert_pdf(body, from_page=1, to_page=body.page_count - 1)
    meta = body.metadata or {}
    if meta.get('title'):
        doc.set_metadata({k: (meta.get(k) or '') for k in
                          ('title', 'author', 'subject', 'keywords', 'creator', 'producer', 'creationDate', 'modDate')})
    tmp = out.with_name(out.name + '.tmp')
    # no_new_id: the trailer ID is the one thing PyMuPDF randomises per save, and a rebuild that changes no page should
    # not put a new binary in the repository. With it, running this twice gives the same bytes.
    doc.save(tmp, garbage=3, deflate=True, no_new_id=True)
    doc.close()
    body.close()
    os.replace(tmp, out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--in', dest='src', default=None, help='the document to put the cover on')
    ap.add_argument('--out', dest='out', required=True, help='where to write the result')
    ap.add_argument('--poster', default=str(POSTER), help='the poster image')
    a = ap.parse_args(argv)
    if a.src:
        rebuild(a.src, a.out, a.poster)
        print(f'{a.out}: the poster as page 1')
    else:
        doc = cover_page(a.poster)
        doc.save(a.out, garbage=3, deflate=True, no_new_id=True)
        doc.close()
        print(f'{a.out}: the A4 cover page')
    return 0


if __name__ == '__main__':
    sys.exit(main())
