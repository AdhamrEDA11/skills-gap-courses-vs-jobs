"""Every page's footer must read as a sentence, because two writers put text in the same place.

On 10 December 2026 every page the site built carried a welded sentence: "…the run they came from cannot be named
Every row in the warehouse keeps its own source name and URL…". Two templates produce that span, the site builder
(notebook 06) and doc_stamp.py, and both wrote a fragment: lowercase start, no closing full stop, so it ran into the
next sentence in the page template. A reader cannot tell where the note ends.

This reads the span on every page and checks it is one or more whole sentences, so the next fragment fails here
rather than on the live site.
"""
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import doc_stamp as DS

SRC = re.compile(r"<div class=['\"]src['\"]>(.*?)</div>", re.S)
TAG = re.compile(r'<[^>]*>')
CUT = re.compile(r'Data collected \d{4}-\d{2}-\d{2}\.')
NEXT = 'Every row in the warehouse'


def note(html):
    """The text between "Data collected <date>." and the sentence the page template writes after it."""
    m = SRC.search(html)
    assert m, 'no .src footer block on the page'
    text = TAG.sub('', m.group(1))
    cut = CUT.search(text)
    assert cut, 'the footer does not say "Data collected <date>."'
    rest = text[cut.end():]
    i = rest.find(NEXT)
    assert i != -1, 'the footer lost the sentence that follows the documents note'
    return rest[:i].strip()


def sentence_shaped(text, where):
    assert text, f'{where}: the documents note is empty'
    assert text[0].isupper(), f'{where}: the note starts mid-sentence: {text[:60]!r}'
    assert text.endswith('.'), f'{where}: the note has no closing full stop: {text[-60:]!r}'
    welded = re.search(r'\.\s+[a-z]', text)
    assert not welded, f'{where}: two sentences are welded: {text[welded.start()-40:welded.start()+40]!r}'


pages = sorted((ROOT / 'site').glob('*.html'))
assert pages, 'site/ has no pages to check, so this check cannot pass'
for page in pages:
    sentence_shaped(note(page.read_text(encoding='utf-8')), page.name)

# the site builder's own wording, read out of the notebook rather than restated here: the three notes it can write
import json
cell = json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))['cells'][3]['source']
src = ''.join(cell)
block = src[src.index('if _stamp and _stamp.get'):src.index('def page(')]
for label, stamp, stamp_path in (
        ('built from a stamp', dict(run_date='2026-12-10', run_ts='2026-12-10T22:22:35Z'), False),
        ('stamp unreadable', None, True),
        ('no stamp', None, False)):
    ns = {'_stamp': stamp, '_stamp_p': Path(tempfile.mkdtemp()) / ('run_stamp.json' if stamp_path else 'none')}
    exec(block, ns)
    sentence_shaped(ns['_docnote'], f'notebook ({label})')

# the other writer of the same span: the documents step restamps it after the rebuild, complete or partial
for complete in (True, False):
    root = Path(tempfile.mkdtemp())
    (root / 'site').mkdir()
    page = root / 'site' / 'p1.html'
    page.write_text("<div class='src'>Data collected 2026-12-10. <span id='docstamp'>documents not rebuilt in this "
                    f"run</span> {NEXT} keeps its own source name and URL.</div>", encoding='utf-8')
    stamp = dict(run_date='2026-12-10', run_ts='2026-12-10T22:22:35Z', complete=complete)
    assert DS.stamp_site(root, stamp) == ['p1.html']
    sentence_shaped(note(page.read_text(encoding='utf-8')), f'doc_stamp (complete={complete})')

# the check has to catch the fragment this was written for
try:
    sentence_shaped('documents not rebuilt in this run, and they carry no run stamp, so the run they came from '
                    'cannot be named', 'the 10 December page')
except AssertionError:
    pass
else:
    raise AssertionError('the welded 10 December note passed, so this check does not catch what it was written for')

print(f'ok site footer: {len(pages)} pages read as sentences, both writers of the note checked, the welded note fails')
