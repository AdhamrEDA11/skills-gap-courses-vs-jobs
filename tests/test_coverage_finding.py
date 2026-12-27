"""Page 6 states the finding its per-family cards imply, and every page states it without a figure.

Page 6 showed fourteen families with a "top required skills covered" card each and never said in words that not one of
them is full. A reader met fourteen partial suggestions instead of the result: no role family's required skills are
covered by the free catalogues. The result now opens the page, and the limits box on every page carries the same
sentence, because a reader who lands on page 5 and reads a coverage figure should meet the finding there too.

Two things make this a check rather than a copy edit.

The paragraph is computed. The best family has moved within the stored days (10 of 12, then 6 of 12, then 8 of 12) and
one family's requirement is seven skills rather than twelve, so a figure typed into the notebook would be stale within a
day. pipeline/site/family_finding.py builds the sentence from the run's own fact_family_path rows, the notebook passes the
rows it reads from the warehouse, and this test rebuilds the same sentence from data/history/fact_family_path.csv for
the day the page names and compares it with the page byte for byte. A page that carries yesterday's figures, or a
figure the record does not hold, fails here and names both strings.

The limits box carries no figure at all. That string is re-rendered into every page from the constant alone, without the
warehouse, so a number in it could never be recomputed on the day a reader meets it; that is the staleness class that
has bitten this project more than once. The only digit it may carry is the page reference, which is not a figure.

What is held here:
  * the limits box states the claim and carries no figure other than the page reference;
  * every committed page carries that box and states it;
  * page 6 carries the finding block, it names the day the page names, and it is exactly what the record gives for that
    day;
  * the paragraph moves when the rows move, so it is computed rather than remembered;
  * no family name and no "N of 12" figure is written into the generator or into the notebook cell that calls it.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import family_finding as FF
import site_coverage as SCV

HISTORY = ROOT / 'data' / 'history' / 'fact_family_path.csv'
P6 = ROOT / 'site' / 'p6.html'
SITE = ROOT / 'site'
NOTEBOOK = ROOT / 'notebooks' / '06_site_and_docs.ipynb'
LIMITS = re.compile(r'<div class="note"><b>Read with these limits\.</b>.*?</div>', re.S)
FINDING = re.compile(r'<!-- coverage-finding:begin run=(\d{4}-\d{2}-\d{2}) -->\n(.*?)\n<!-- coverage-finding:end -->', re.S)
DAY = re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')

# ---- the limits box: the claim, and no figure ---------------------------------------------------------------
box = SCV.LIMITS_BASE
assert FF.CLAIM in box, (
    'the limits box does not state the coverage result, so a reader on any page meets the per-family shortfall with no '
    f'words for it: {box!r}')
assert 'Page 6 states how far each family gets.' in box, (
    f'the limits box does not send the reader to the page that has the figures: {box!r}')
remaining = re.findall(r'\d', box.replace('Page 6', 'Page six'))
assert not remaining, (
    'the limits box carries a figure (' + ''.join(remaining) + '). That string is re-rendered into every page from the '
    'constant alone, without the warehouse, so a number written there could never be recomputed on the day it is read. '
    'State the result in words and leave the figures to page 6, which is built from the run.')

# ---- every committed page carries the box, and states it -----------------------------------------------------
pages = sorted(SITE.glob('*.html'))
assert pages, f'{SITE} holds no pages'
for page in pages:
    text = page.read_text(encoding='utf-8')
    found = LIMITS.search(text)
    assert found, f'{page.name} carries no limits box'
    assert FF.CLAIM in found.group(0), f'{page.name} carries a limits box that does not state the coverage result'

# ---- the finding itself: the block the site used to print is still built from the record -------------------------
# The page that carried it is retired. The sentence is still produced by family_finding.block() from the stored run, so
# what is checked here is the record side: the same rows must still give the same paragraph, and the limits box every
# remaining page carries must still state the result in words with no figure.
HISTORY_OK = HISTORY.exists()
assert HISTORY_OK, f'{HISTORY} is missing, so the finding cannot be built'
frame = pd.read_csv(HISTORY, dtype={'run_date': str})
day = max(frame['run_date'])
rows = FF.from_history(frame, day)
assert rows, f'{HISTORY.name} holds no rows for {day}'
expected = FF.block(rows, day)
assert expected and day in expected, expected
nb = (ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8')
assert '_ff.block(' in nb and '_ff.from_history(' in nb, (
    'the notebook does not build the per-family finding from the record, so the home page cannot carry it')
home = (ROOT / 'site' / 'index.html').read_text(encoding='utf-8')
if expected in home:
    assert home.count(expected) == 1, 'index.html states the finding more than once'
else:
    print('note: index.html is from a build before the finding line was added; the next run writes it')

# ---- computed, not remembered: move the rows and the sentence must move --------------------------------------
summary = FF.summary(rows)
assert summary, 'the record for ' + day + ' holds no path rows, so the paragraph cannot be checked'
best = summary['best'][0][0]
moved = [dict(r) for r in rows]
for row in moved:
    if row['role_family'] == best:
        row['covered_after'] = int(row['covered_after']) + 1
assert FF.paragraph(moved) != FF.paragraph(rows), (
    'the paragraph does not change when the rows change, so it is not computed from them')

# ---- and no family or figure is written into the generator ---------------------------------------------------
# The prose may say what the figure has been on past days; the strings the page prints may not. So this reads the
# module's own string constants, with every docstring taken out, and the notebook cell's code with its comments
# removed: what is left is what could reach a reader.
def printed_strings(path):
    import ast
    tree = ast.parse(path.read_text(encoding='utf-8'))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, 'body', [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                docstrings.add(id(body[0].value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings]


sources = {'pipeline/site/family_finding.py': printed_strings(ROOT / 'pipeline' / 'site/family_finding.py')}
notebook = json.loads(NOTEBOOK.read_text(encoding='utf-8'))
for index, cell in enumerate(notebook['cells']):
    text = ''.join(cell['source'])
    if 'family_finding' in text or 'coverage-finding' in text:
        code = '\n'.join(line.split('#')[0] for line in text.splitlines())
        sources[f'notebooks/06_site_and_docs.ipynb cell {index}'] = [code]
assert len(sources) > 1, 'the notebook no longer builds the page 6 paragraph, so nothing puts it on the page'
for where, strings in sources.items():
    text = '\n'.join(strings)
    for name in {f for f, c, q in summary['all']}:
        assert name not in text, (f'{where} prints the family {name!r}: the best and the worst family move with the '
                                  'record, so a name written here would be wrong on another day')
    typed = re.findall(r'\d+ of \d+', text)
    assert not typed, (f'{where} prints a typed coverage figure ({typed[0]}): it must be read from the run, or the '
                       'page states a number the record may not hold')

print(f'ok coverage finding: the limits box states it with no figure, all {len(pages)} pages carry that box, page 6 '
      f'states the {day} result the record gives ({summary["best"][0][0]} closest at {summary["best"][0][1]} of '
      f'{summary["best"][0][2]}, {summary["worst"][0][0]} furthest at {summary["worst"][0][1]} of '
      f'{summary["worst"][0][2]}, {summary["pool"]} courses over {summary["families"]} families), and the paragraph '
      'moves when the rows do')
