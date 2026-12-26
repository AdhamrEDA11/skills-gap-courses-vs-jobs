"""A run may not push pages that disagree with the marts beside them, and the rebase is where that happens.

The site commit stages site/, rebases onto origin/main with `-X theirs`, and pushes. When another run has pushed its data
commit first, that rebase takes the remote's data/history and data/published while keeping our site/ wherever the remote
did not touch it, so the tree about to be pushed holds one run's pages beside another run's marts. The two page tests run
in the data tests step, before that rebase, so nothing looked at the bytes that actually shipped.

This test proves three things: the guard refuses a tree whose page and marts are two different days (a real copy of the
repo's own files, one figure changed), it passes the tree as it stands (so it is not a permanent red), and it cannot run
silently - a missing check is a problem, not a pass. The last part reads daily.yml, because a guard that is not in the
push path guards nothing.

On the commit before this one, the last part fails: the site commit rebased and pushed with no page-vs-mart check between
them.

Run: python tests/test_commit_order_guard.py
"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import check_commit_order as G  # noqa: E402

import json
from free_gap import COUNTS, ranking
import sqlite3

# One paid-only skill, one repeated link and one free item with no match.
with sqlite3.connect(':memory:') as db:
    db.executescript("""
        create table stg_course(course_key text, is_free int);
        create table fact_course_skill(course_key text, skill_id int);
        insert into stg_course values ('a',1),('b',1),('c',0);
        insert into fact_course_skill values ('a',1),('a',1),('c',1),('c',2);
    """)
    counts = dict(db.execute(COUNTS))
    assert counts == {1: 1}
    ranked = ranking([(1, 'mixed', 30, 100, 2), (2, 'paid only', 40, 100, 1)], counts, 2)
    assert ranked[0][4:] == (0, 0, 80)
    assert ranked[1][4:] == (1, .5, .6)
    try:
        ranking([], {}, 0)
    except ValueError:
        pass
    else:
        raise AssertionError('an empty free catalogue must stop the comparison')


WORKFLOW = ROOT / '.github' / 'workflows' / 'daily.yml'

# what the two page tests read, and nothing else: the checks themselves, the two pipeline modules they import, the day's
# marts and the page. Copied rather than written here, so this test cannot pass on a fixture that drifted from the repo.
COPIES = (
    'tests/test_site_course_commit.py',
    'data/published/manifest.json',
    'data/published/mart_course_provider.csv',
    'site/index.html',
    'site/p5.html',
    'pipeline/model/measure_values.py',
    'pipeline/warehouse/gate_tally.py',
    'pipeline/warehouse/csv_read.py',
    'tests/test_site_headline_is_the_model.py',
    'tests/test_site_sources_match_the_model.py',
    'data/history/mart_family_summary.csv',
    'data/history/mart_source_family.csv',
    'data/history/mart_source_region.csv',
    'data/history/pipeline_run.csv',
    'site/p1.html',
)


def fixture():
    root = Path(tempfile.mkdtemp())
    for rel in COPIES:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    # This test runs before publish.py. Even on a same-day rebuild the
    # provider file can still be the previous generation. Exercise fallback
    # here and use a matching synthetic provider below for the final check.
    manifest = root / 'data/published/manifest.json'
    info = json.loads(manifest.read_text(encoding='utf-8'))
    info['run_date'] = '2000-01-01'
    manifest.write_text(json.dumps(info), encoding='utf-8')
    return root


def page(root):
    # This test runs before publish.py. Even on a same-day rebuild the
    # provider file can still be the previous generation. Exercise fallback
    # here and use a matching synthetic provider below for the final check.
    manifest = root / 'data/published/manifest.json'
    info = json.loads(manifest.read_text(encoding='utf-8'))
    info['run_date'] = '2000-01-01'
    manifest.write_text(json.dumps(info), encoding='utf-8')
    return root / 'site' / 'p1.html'


CARD = r'<b>([\d,]+)</b><span>postings the employer still lists</span>'


# ---- the tree as it stands: the guard passes it ----------------------------------------------------------------
fx = fixture()
assert G.problems(fx) == [], f'the guard reds the tree the repository is in: {G.problems(fx)}'

# The card and the paid note must remain consistent even on a model fallback.
home = fx / 'site/index.html'
original = home.read_text(encoding='utf-8')
for pattern, replacement in [(r'course items, [\d.]+% free', 'course items, 101.0% free'),
                             (r'<b>[\d,]+</b><span>course items', '<b>0</b><span>course items')]:
    home.write_text(re.sub(pattern, replacement, original), encoding='utf-8')
    assert any('test_site_course_commit' in msg for msg in G.problems(fx))
home.write_text(original, encoding='utf-8')
gap = fx / 'site/p5.html'
before = gap.read_text(encoding='utf-8')
gap.write_text(before + '<h4>Recent postings</h4>', encoding='utf-8')
assert any('posting-level' in msg for msg in G.problems(fx))
gap.write_text(before.replace('data-free-items="', 'data-free-items="9'), encoding='utf-8')
assert any('free denominator' in msg for msg in G.problems(fx))
gap.write_text(before, encoding='utf-8')

published = fx / 'data/published'
manifest = published / 'manifest.json'
info = json.loads(manifest.read_text(encoding='utf-8'))
info['run_date'] = re.search(r'Data collected (\d{4}-\d\d-\d\d)', original)[1]
manifest.write_text(json.dumps(info), encoding='utf-8')
count = int(re.search(r'<b>([\d,]+)</b><span>course items', original)[1].replace(',', ''))
paid = int(re.search(r'([\d,]+) MITx Online courses are paid', original)[1].replace(',', ''))
provider = published / 'mart_course_provider.csv'
header = 'source,provider,courses,free_share\n'
provider.write_text(header + f'mitx_online,MITx Online,{count},{(count-paid)/count:.4f}\n', encoding='utf-8')
assert G.problems(fx) == []
provider.write_text(header + f'mitx_online,MITx Online,{count+1},1\n', encoding='utf-8')
assert any('provider mart counts' in msg for msg in G.problems(fx))
# Restore the fallback fixture for independent posting checks.
shutil.rmtree(fx)
fx = fixture()


# ---- one figure changed: the guard names it ---------------------------------------------------------------------
html = page(fx).read_text(encoding='utf-8')
m = re.search(CARD, html)
assert m, 'the posting card is not in site/p1.html: the fixture is not the page this guard was written for'
shown = int(m.group(1).replace(',', ''))
page(fx).write_text(html[:m.start(1)] + f'{shown + 1:,}' + html[m.end(1):], encoding='utf-8')
found = G.problems(fx)
assert len(found) == 1, found
assert 'test_site_headline_is_the_model.py' in found[0], found[0]
assert f'{shown + 1:,}' in found[0] and f'{shown:,}' in found[0], \
    f'the guard must name both figures so the two days are visible: {found[0]}'
assert 'test_site_sources_match_the_model.py' not in found[0], \
    'the per-source block still agrees, so it must not be named'

# ---- the page's day moved off the marts: both checks say so -----------------------------------------------------
fx2 = fixture()
html = page(fx2).read_text(encoding='utf-8')
day = re.search(r'Data collected (\d{4}-\d{2}-\d{2})', html).group(1)
page(fx2).write_text(html.replace(f'Data collected {day}', 'Data collected 2020-01-01'), encoding='utf-8')
found = G.problems(fx2)
assert len(found) == 3, found
assert all('2020-01-01' in f for f in found), found

# A paid count, denominator or row-level posting introduced after rebase must stop publication.
for target, old, new in [('index.html', ' MITx Online courses are paid', '0 MITx Online courses are paid'),
                          ('p5.html', 'data-free-items="', 'data-free-items="0'),
                          ('p5.html', '</body>', '<h4>Recent postings</h4></body>')]:
    tree = fixture()
    dst = tree / 'site' / target
    original = dst.read_text(encoding='utf-8')
    assert old in original
    dst.write_text(original.replace(old, new, 1), encoding='utf-8')
    assert any('test_site_course_commit.py' in f for f in G.problems(tree)), target

# ---- a check that is not there is a problem, never a pass -------------------------------------------------------
fx3 = fixture()
(fx3 / 'tests' / 'test_site_sources_match_the_model.py').unlink()
found = G.problems(fx3)
assert len(found) == 1 and 'not in this tree' in found[0], found

# ---- and the guard sits in the push path, between the rebase and the push ---------------------------------------
text = WORKFLOW.read_text(encoding='utf-8')


def step(name):
    """One step of the workflow, from its `- name:` to the next step at the same indentation."""
    start = text.index(f'      - name: {name}')
    nxt = re.search(r'\n      - (name|uses):', text[start + 10:])
    return text[start:start + 10 + (nxt.start() if nxt else len(text))]


site = step('Commit the site and notebooks every day, docs when they were rebuilt (after the data)')
loop = site.index('for i in 1 2 3 4 5 6 7 8; do')
end = site.index('done', loop)
body = site[loop:end]
assert 'git rebase' in body, 'the site commit no longer rebases: this guard reads the wrong step'
assert 'pipeline/ops/check_commit_order.py' in body, (
    'the site commit rebases onto origin/main and pushes without re-checking the pages against the marts, so a rebase '
    'can push one run\'s pages beside another run\'s marts - the 18 December 2026 page that said 23,302 beside a day '
    'every table said was 23,098')
assert body.index('git rebase') < body.index('pipeline/ops/check_commit_order.py') < body.index('git push'), (
    'the check must run after the rebase that can change the marts and before the push that ships the pages')

# the data commit does not stage site/, so it carries no pages and needs no guard
data = step("Commit the day's history first, with retries")
assert 'pipeline/ops/check_commit_order.py' not in data, 'the data commit stages no pages, so a page check there is noise'

print('ok commit order: the guard reds a tree whose page and marts are two days, passes the tree as it stands, treats a '
      'missing check as a problem, and runs in the site commit between the rebase and the push')
