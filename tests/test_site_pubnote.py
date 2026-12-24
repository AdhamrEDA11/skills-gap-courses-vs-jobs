"""The page must name the published set it was built from, and name the one this run committed.

The footer carries one sentence for auditability: "The published set this page was built from is the manifest generated
<ts>." The pages are built in the notebook step and the manifest is written by the publish step afterwards, so on
12 December 2026 site/index.html named 2026-12-11T18:53:51Z while data/published/manifest.json said 21:22:56Z - a
different set, six rows apart in two tables. pipeline/warehouse/publish.py --stamp-site rewrites the sentence from the committed
manifest; this holds the two together.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = re.compile(r'The published set this page was built from is the manifest generated (\d{4}-\d{2}-\d{2}T[\d:]+Z)\.')

manifest = ROOT / 'data' / 'published' / 'manifest.json'
assert manifest.exists(), f'{manifest} is missing, so no page can name the set it was built from'
generated = (json.loads(manifest.read_text(encoding='utf-8')).get('generated_at') or '').strip()
assert generated, 'the published manifest names no generated_at'

pages = sorted((ROOT / 'site').glob('*.html'))
assert pages, 'site/ holds no pages'
named = 0
for page in pages:
    body = page.read_text(encoding='utf-8')
    found = SENTENCE.findall(body)
    if not found:
        continue
    named += 1
    for stamp in found:
        assert stamp == generated, (f'{page.name} says the published set is the manifest generated {stamp}, and '
                                    f'data/published/manifest.json says {generated}')
assert named, 'no page says which published set it was built from, so the sentence was never checked'

print(f'ok site pubnote: {named} of {len(pages)} pages name the manifest this run published ({generated})')
