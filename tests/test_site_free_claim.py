"""No page may call a mixed count free, and the catalogue card must be the run's own numbers.

On 11 December 2026 site/index.html read "8,026 free-course items". The 8,026 was every row of stg_course, and 239 of
those rows are MITx Online courses with is_free=0: a paid course counted, and named, as free. Nothing on the site or in
the docs could catch it, because the figure was checked only for being a number.

The card now counts course items and states the free share beside them. This test holds that to the run's own table:
the total must be the row count of the export, a count labelled free must be a free count, a share stated as free must
be the share the table gives, and the docs must state the same total and the same share.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARD = re.compile(r'<b>([^<]+)</b><span>([^<]+)</span>')
SHARE = re.compile(r'(\d+(?:\.\d+)?)%\s*free', re.I)

exports = ROOT / 'data' / 'exports' / 'stg_course.csv'
assert exports.exists(), f'{exports} is missing, so the catalogue card has no table to be checked against'
with exports.open(encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
assert rows, f'{exports} holds no rows, so this check cannot pass'
total = len(rows)
free = sum(1 for r in rows if str(r.get('is_free')).strip() == '1')
paid = sum(1 for r in rows if str(r.get('is_free')).strip() == '0')
assert free and paid, f'the export does not mark courses free and paid ({free} free, {paid} paid)'
share = f'{100 * free / total:.1f}%'


def number(text):
    t = text.replace(',', '').strip()
    return int(t) if t.isdigit() else None


cards = 0
saw_total = 0
for page in sorted((ROOT / 'site').glob('*.html')):
    for figure, label in CARD.findall(page.read_text(encoding='utf-8')):
        cards += 1
        low = label.lower()
        if 'course item' in low:
            assert number(figure) == total, (f'{page.name}: the catalogue card says {figure} course items, the run\'s '
                                            f'table holds {total:,}')
            saw_total += 1
        if 'free' not in low:
            continue
        m = SHARE.search(label)
        if m:
            assert f'{float(m.group(1)):.1f}%' == share, (f'{page.name}: the card says {m.group(1)}% free, the run\'s '
                                                         f'table gives {share} ({free:,} of {total:,})')
        else:
            assert number(figure) == free, (f'{page.name}: "{figure} {label}" calls a count free, but the run\'s table '
                                           f'holds {free:,} free course items and {paid} paid ones')

assert cards, 'no cards were found on any page, so this check cannot pass'
assert saw_total, 'no page carries the catalogue card, so the free claim was never checked'

# the card must say what the free share rests on: the share counts an item free unless it is marked paid, and a reader
# who is not told that will assume every item was price-checked (auditor, 11 December 2026)
CARD_DIV = re.compile(r'<div class="card">(.*?)</div>', re.S)
noted = 0
for page in sorted((ROOT / 'site').glob('*.html')):
    for div in CARD_DIV.findall(page.read_text(encoding='utf-8')):
        spans = re.findall(r'<span>(.*?)</span>', div, re.S)
        if not spans or 'free' not in spans[0].lower():
            continue
        assert len(spans) >= 2, (f'{page.name}: the course card states a free share and no note says what it rests on')
        note = spans[1].lower()
        assert 'paid' in note and 'free at source' in note, (
            f'{page.name}: the course card note does not say what the share rests on: {spans[2]!r}')
        noted += 1
assert noted, 'no card stating a free share was found, so this check proves nothing'

# the published model carries the same two numbers, so the page, the model Power BI reads and the docs agree
provider = ROOT / 'data' / 'published' / 'mart_course_provider.csv'
assert provider.exists(), f'{provider} is missing, so the published model cannot be checked against the card'
with provider.open(encoding='utf-8') as fh:
    summary = list(csv.DictReader(fh))
model_total = sum(int(r['courses']) for r in summary)
model_free = round(sum(int(r['courses']) * float(r['free_share']) for r in summary))
assert model_total == total, f'the published model counts {model_total:,} courses, the run\'s table holds {total:,}'
assert model_free == free, f'the published model counts {model_free:,} free courses, the run\'s table holds {free:,}'
assert f'{100 * model_free / model_total:.1f}%' == share, 'the published model\'s free share is not the table\'s'

# the docs state the same two numbers, or the site and the documents disagree about the same run
numbers = (ROOT / 'docs' / 'Page1-Numbers.md').read_text(encoding='utf-8')
kpi = re.search(r'^\|\s*KPI 1\.2\s*\|\s*Course items\s*\|\s*([\d,]+)\s*\|', numbers, re.M)
assert kpi, 'docs/Page1-Numbers.md has no KPI 1.2 Course items row to compare with the site'
assert number(kpi.group(1)) == total, (f'the docs say {kpi.group(1)} course items, the run\'s table holds {total:,}')
doc_share = re.search(r'^\|.*free share.*\|\s*([\d.]+)%\s*\|', numbers, re.M | re.I)
assert doc_share, 'docs/Page1-Numbers.md states no free share to compare with the site'
assert f'{float(doc_share.group(1)):.1f}%' == share, (f'the docs say {doc_share.group(1)}% free, the run\'s table gives '
                                                     f'{share}')

print(f'ok site free claim: {cards} cards read, {total:,} course items with {free:,} free ({share}) match the run\'s '
      f'table and the docs, and a count called free must be a free count')
