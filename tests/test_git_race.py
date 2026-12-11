"""The workflows must never push from a tree a pull has broken, and a documents failure must alert by itself.

Run 47997442013 on 8 December 2026: `git pull --rebase --autostash -X theirs` could not reapply its stash, left three
unmerged paths, pushed the data commit anyway and exited 0. The site commit that followed refused the whole tree, so the
day's data landed and its pages did not. A push that succeeds while the tree is broken is worse than a failed push, and
that failure was silent for exactly one reason: the check for it was never written down.
Run: python tests/test_git_race.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / '.github' / 'workflows'


def block(text, start):
    """The lines of one workflow step, from the line holding `start` to the next step at the same indent."""
    lines = text.splitlines()
    i = next(n for n, l in enumerate(lines) if start in l)
    out = []
    for l in lines[i:]:
        if out and l.startswith('      - name:'):
            break
        out.append(l)
    return '\n'.join(out)


def test_every_commit_fetches_and_rebases_before_it_pushes():
    """A rejected push means the remote moved, not that the commit is wrong.

    Run 117 lost the day's data to this: the data commit lost five pushes in a row to other runs and the step exited 1,
    so a good day was never published. Each attempt now fetches the remote tip and rebases onto it before pushing, and a
    rejection backs off instead of ending the run."""
    text = (WF / 'daily.yml').read_text()
    for start in ("Commit the day's history first", 'Commit the site and notebooks every day'):
        step = block(text, start)
        assert 'git fetch --quiet origin main' in step, f'{start}: the step pushes without fetching the remote tip'
        assert 'git rebase origin/main' in step, f'{start}: the step does not rebase onto the remote tip before pushing'
        assert 'sleep $((i*10))' in step, f'{start}: a rejected push is not retried with a backoff'
        assert 'for i in 1 2 3 4 5 6 7 8; do' in step, f'{start}: the retry loop has no room for a busy remote'


def test_no_workflow_autostashes_a_pull():
    """A stash reapply is a merge with no strategy and no conflict resolution: nothing in these workflows can fix one."""
    for p in sorted(WF.glob('*.yml')):
        t = p.read_text()
        assert '--autostash' not in t, f'{p.name} still autostashes a pull; a conflicting reapply is left in the tree'


def test_every_push_step_clears_the_tree_and_fails_on_unmerged_paths():
    for name, step in (('daily.yml', "Commit the day's history first"),
                       ('daily.yml', 'Commit the site and notebooks every day'),
                       ('daily.yml', 'Commit the poster'),
                       ('docs.yml', 'Commit the PDFs')):
        b = block((WF / name).read_text(), step)
        assert 'git stash push' in b, f'{step} pulls over a tree it never cleared'
        assert 'pushed=0' in b and 'pushed" != 1' in b, f'{step} can exit 0 without a push having landed'
        assert 'git ls-files -u' in b, f'{step} does not check for unmerged paths after the pull'


def test_the_documents_step_alerts_with_the_failing_command():
    b = block((WF / 'daily.yml').read_text(), 'Documents and the model diagram')
    assert 'notify.py --docs-stale' in b, 'the documents step does not raise the stale-docs alert itself'
    assert 'DOCUMENTS STALE' in b, 'a builder failure is not named in the log'
    assert '\n          false\n' not in b, 'the sentinel false is still in the workflow'


def test_the_docs_workflow_stays_out_while_a_refresh_is_in_flight():
    b = block((WF / 'docs.yml').read_text(), 'Commit the PDFs')
    assert 'daily.yml/runs?status=in_progress' in b, 'the docs workflow can still push during a refresh run'


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
