"""Every generated page must be able to say it is an old copy.

The bare Pages URL serves an eleven-day-old cached copy to some clients, with no collection date on it, so a reader -
including anyone Adham shares the link with - can see old numbers and no way to tell. pipeline/assets/stale-banner.js
reads the "Data collected YYYY-MM-DD" line the page prints, fetches the published manifest from main with a cache
buster, and on a mismatch (or a page with no printed date) puts a banner at the top of the page. A failed fetch shows
nothing, deliberately: a blocked network must never raise a false alarm.

The property: the page writer in notebooks/06_site_and_docs.ipynb - the one place the notebook closes a page - emits
the script tag as the last element inside <body>, and the file the tag names is copied into site/ so it resolves on
Pages. A page written any other way would be a page that cannot warn its reader.

Run: python tests/test_stale_banner.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / 'pipeline' / 'assets' / 'stale-banner.js'
NOTEBOOK = ROOT / 'notebooks' / '06_site_and_docs.ipynb'
TAG = "<script src='stale-banner.js'></script></body></html>"
COPY = "_sh.copy(str(ROOT/'pipeline'/'assets'/'stale-banner.js'), f'{O}/stale-banner.js')"


def main():
    assert ASSET.exists(), f'{ASSET.relative_to(ROOT)} is missing: the pages would name a file that is not in the repo'
    js = ASSET.read_text(encoding='utf-8')
    assert js.strip(), 'the banner script is empty'
    for needle, why in (
        ("Data collected (\\d{4}-\\d{2}-\\d{2})", 'it does not read the date the page printed'),
        ('cache: \'no-store\'', 'it does not bypass the cache when it asks for the manifest'),
        ('?cb=', 'it asks for the manifest without a cache buster'),
        ('stale-copy-banner', 'it does not mark the banner it adds'),
        ('Reload', 'the banner has no way to reload the page'),
        ('.catch(function () {', 'a failed check has no handler, so a blocked network could raise a false alarm'),
    ):
        assert needle in js, f'the banner script cannot do its job: {why}'

    nb = json.loads(NOTEBOOK.read_text(encoding='utf-8'))
    cells = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
    body = '\n'.join(cells)

    closers = body.count('</body>')
    assert closers == 1, (
        f'{closers} places in the notebook close a page: the banner has to sit in the one template every page goes '
        'through, and a second writer would emit pages that cannot warn their reader')
    assert TAG in body, (
        'the page writer does not emit the stale-copy banner as the last element inside <body>, so a cached copy of a '
        'page cannot say it is old')
    assert COPY in body, (
        'the writer never copies pipeline/assets/stale-banner.js into site/, so the tag would name a file that Pages '
        'does not serve')
    assert body.index(COPY) < body.index('def page('), (
        'the copy runs after the pages are written in the same cell, which is only luck: it belongs beside the writer, '
        'before it')
    print('every generated page carries the stale-copy guard, and the file it names is copied into site/')


if __name__ == '__main__':
    main()
