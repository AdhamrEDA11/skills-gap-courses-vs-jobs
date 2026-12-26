"""Check the actual rebased site, without depending on ignored warehouse exports."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARD = re.compile(r'<b>([\d,]+)</b><span>course items, ([\d.]+)% free</span><span>[^<]*?([\d,]+) MITx Online courses are paid')


def check():
    model = ROOT / 'data/published'
    manifest = json.loads((model / 'manifest.json').read_text(encoding='utf-8'))
    home = (ROOT / 'site/index.html').read_text(encoding='utf-8')
    day = re.search(r'Data collected (\d{4}-\d\d-\d\d)', home)
    if not day or manifest['generated_at'] not in home:
        return 'homepage and published manifest disagree on the generation'
    if manifest['run_date'] > day[1]:
        return 'the homepage predates the published model'
    # A failed model publication may leave an older complete set. Never use
    # its provider counts as the denominator for a newer site.
    same_day = manifest['run_date'] == day[1]
    with (model / 'mart_course_provider.csv').open(encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    total = sum(int(r['courses']) for r in rows)
    first = None
    for name in ('index.html', 'p1.html'):
        page = (ROOT / 'site' / name).read_text(encoding='utf-8')
        if f'Data collected {day[1]}' not in page:
            stated = re.search(r'Data collected ([0-9-]+)', page)
            return f'{name} date {stated[1] if stated else "missing"} differs from {day[1]}'
        matches = CARD.findall(page)
        if len(matches) != 1:
            return f'{name}: expected one course card with its paid count'
        count, share, paid = matches[0]
        n, paid = int(count.replace(',', '')), int(paid.replace(',', ''))
        if not 0 <= paid <= n or not n or share != f'{100 * ((n - paid) / n):.1f}':
            return f'{name}: free share {share}% disagrees with {paid} paid out of {n}'
        if first and first != matches[0]:
            return 'index and p1 course cards disagree'
        first = matches[0]
        if same_day:
            if total != n:
                return f'{name}: {n} items but provider mart counts {total}'
            for row in rows:
                size = int(row['courses'])
                expected = paid if row['source'] == 'mitx_online' else 0
                # The provider mart rounds each share to four places.
                if not size or round((size - expected) / size, 4) != float(row['free_share']):
                    return f"{name}: paid attribution disagrees with {row['provider']}"
    gap = (ROOT / 'site/p5.html').read_text(encoding='utf-8')
    marker = f'id="free-gap" data-free-items="{n - paid}" data-run="{day[1]}"'
    if gap.count(marker) != 1 or f'{n - paid:,} items classified as free' not in gap:
        return 'p5 free denominator or run disagrees with the course cards'
    if any(token in gap for token in ('<h4>Recent postings</h4>', '>posting</a>', '<th>Company</th>')):
        return 'p5 contains a posting-level table or link'
    if 'Free courses that mention it' in gap:
        return 'p5 labels unfiltered course examples free'


if __name__ == '__main__':
    error = check()
    if error:
        print('FAIL', error)
        raise SystemExit(1)
