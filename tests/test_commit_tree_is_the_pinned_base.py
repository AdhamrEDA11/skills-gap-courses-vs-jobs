"""The page and the day's data must be built from one commit, and the job has to prove which one.

The page is rendered at notebook 06 and the data is committed two steps later. If the tree under the run moves between
those two points, the commit carries a page rendered from one tree beside data from another: on 18 December 2026 the
served page said 23,302 postings beside a mart that said 23,098. The run now pins origin/main's tip at the top of the
job and everything after it - the render, the gate, the data commit - reads that same tree.

The property: the job pins one commit before it renders; the gate is told to judge that commit; and the data commit
refuses to commit a tree that is not the pinned one. check_commit_order.py stays where it is as the second line of
defence, on the tree that is actually pushed.

On a2e4b5b this fails: nothing pins a commit, the gate reads the working tree, and the data commit never asks which
tree it is committing.

Run: python tests/test_commit_tree_is_the_pinned_base.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')

PIPELINE = '\n      - name: Run notebooks 01 to 06'
GATE = 'A table that lost most of its rows stops the run here'
COMMIT = "Commit the day's history first, with retries"
SITE = 'Commit the site and notebooks every day, docs when they were rebuilt (after the data)'


def at(name):
    i = TEXT.find(name)
    assert i > 0, f'{name!r} is not in the workflow, so this test cannot judge it'
    return i


def step_body(name):
    start = at(name)
    end = TEXT.find('\n      - name:', start + 10)
    return TEXT[start:end if end > 0 else len(TEXT)]


def main():
    pin = TEXT.rfind('\n      - name:', 0, at(PIPELINE))
    assert at(PIPELINE) > 0
    assert pin > 0, 'there is no step before the pipeline, so nothing can pin the commit it renders on'
    pin_body = TEXT[pin:TEXT.find('\n      - name:', pin + 10)]
    assert 'git rev-parse origin/main' in pin_body, (
        'no step before the pipeline reads origin/main, so the job never decides which commit it works on')
    assert re.search(r'echo\s+"?base=', pin_body), 'the pinned commit is not recorded as an output the later steps can read'
    assert re.search(r'git (reset --hard|checkout)[^\n]*\$?\{?base', pin_body), (
        'the pinned commit is recorded but the tree is not moved onto it, so the pipeline renders from whatever the '
        'checkout happened to hold')
    assert 'id: base' in pin_body, 'the pin step has no id, so no later step can name the commit it pinned'

    gate = step_body(GATE)
    assert 'mart_floor.py --base' in gate and 'steps.base.outputs.base' in gate, (
        'the gate is not told which commit the page was rendered from, so it judges whatever data/history holds when '
        'it runs')

    commit = step_body(COMMIT)
    head_check = commit.find('git rev-parse HEAD')
    add = commit.find('git add data/history')
    made = commit.find('git commit -m "Daily data')
    assert head_check > 0, 'the data commit never asks which tree it is committing'
    assert add > head_check, 'the tree is staged before it is compared with the pinned base, so the check proves nothing'
    assert made > head_check, 'the commit is made before the tree is compared with the pinned base'
    assert 'steps.base.outputs.base' in commit, 'the data commit does not name the base the job pinned'

    site = step_body(SITE)
    assert 'check_commit_order.py' in site, (
        'the guard that re-runs the page tests on the tree actually pushed is gone: the pin is not a reason to drop it')

    print('the job pins one commit, the gate judges it, the data commit refuses any other tree, and the site commit '
          'keeps the post-rebase guard')


if __name__ == '__main__':
    main()
