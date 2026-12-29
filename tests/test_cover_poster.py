"""The poster is page 1 of the System Analysis & Design document, on A4, uncropped and unstretched.

The poster is 4:5 and A4 is 0.707, so the cover has to spend the 34.5mm difference somewhere. Three things can go wrong
without anyone noticing until the document is in someone's hands: the page stops being A4, the poster is stretched or
cropped to fill it, or a rebuild puts the old cover back in front of the text. Each is asserted here, against the
committed document rather than a fresh build, so a rebuild that forgets the cover fails the run.

Run: python tests/test_cover_poster.py
"""
import sys
import tempfile
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import cover_poster

DOC = ROOT / 'Analysis-and-Design' / 'Skills-Gap-System-Analysis-and-Design.pdf'
POSTER = cover_poster.POSTER

# the poster's own pixels, which is what the cover must place without changing their ratio
poster = fitz.Pixmap(str(POSTER))
pw, ph = poster.width, poster.height
W, H = cover_poster.A4
assert (round(W / cover_poster.MM), round(H / cover_poster.MM)) == (210, 297), 'A4 stopped being 210x297mm'

# 1. the committed document: A4, the poster as page 1, and its text still behind it
doc = fitz.open(DOC)
assert doc.page_count > 100, f'{DOC.name} has {doc.page_count} pages: the document is behind the cover, not replaced by it'
first = doc[0]
assert abs(first.rect.width - W) < 0.5 and abs(first.rect.height - H) < 0.5, \
    f'page 1 is {first.rect.width / cover_poster.MM:.1f}x{first.rect.height / cover_poster.MM:.1f}mm, not A4'
images = first.get_images()
assert len(images) == 1, f'page 1 carries {len(images)} images; the cover is one poster and nothing else'
assert (images[0][2], images[0][3]) == (pw, ph), f'page 1 carries a {images[0][2]}x{images[0][3]} image, not the poster'
placed = first.get_image_rects(images[0][0])[0]
# the poster fills the width and keeps its own ratio: a stretch would move one of these, a crop would move the other
assert abs(placed.x0) < 0.5 and abs(placed.x1 - W) < 0.5, f'the poster is placed {placed.x0:.1f}..{placed.x1:.1f}mm wide'
assert abs(placed.height - placed.width * ph / pw) < 0.5, \
    f'the poster is placed {placed.width:.1f}x{placed.height:.1f}pt, which is not its {pw}x{ph} ratio'
assert placed.y0 > 0 and placed.y1 < H, 'the poster was pushed past a page edge, so part of it is cut off'
assert doc[1].get_text().lstrip().startswith('Contents'), 'page 2 is no longer the contents page'
body_text = [doc[i].get_text() for i in range(1, doc.page_count)]
doc.close()

# 2. rebuilding is idempotent: page 1 is a slot, so a rebuild replaces it instead of stacking a second cover
out = Path(tempfile.mkdtemp()) / 'rebuilt.pdf'
cover_poster.rebuild(DOC, out)
again = fitz.open(out)
assert again.page_count == len(body_text) + 1, f'a rebuild gave {again.page_count} pages for {len(body_text)} body pages'
assert [(i[2], i[3]) for i in again[0].get_images()] == [(pw, ph)], 'the rebuilt page 1 is not the poster'
assert [again[i].get_text() for i in range(1, again.page_count)] == body_text, 'a rebuild changed a page of the document'
again.close()
print(f'ok: page 1 is the {pw}x{ph} poster on A4, its ratio kept, {len(body_text)} pages of document behind it, '
      'and a rebuild leaves both alone')
