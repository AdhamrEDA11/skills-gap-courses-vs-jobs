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


def test_an_untracked_file_the_remote_carries_does_not_block_the_pull():
    """Run 117's real fault: a deterministic collision, not a race.

    The run wrote docs/run_stamp.json, the documents were not staged, so the stamp stayed untracked while origin/main
    already carried that path. Every pull attempt died on "untracked working tree files would be overwritten by
    checkout", then "could not detach HEAD", and the day's data was never published. No amount of retrying clears that,
    so the step deletes the untracked files the remote carries before it pulls, and nothing else."""
    import subprocess
    import tempfile
    root = Path(tempfile.mkdtemp())
    origin, work, other = root / 'origin.git', root / 'work', root / 'other'
    subprocess.run(['git', 'init', '--bare', '-q', str(origin)], check=True)
    subprocess.run(['git', 'clone', '-q', str(origin), str(work)], check=True)
    env = dict(subprocess.os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t',
               GIT_COMMITTER_EMAIL='t@t')

    def run(args, cwd=work):
        return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, env=env)

    (work / 'README.md').write_text('first', encoding='utf-8')
    assert run(['add', '.']).returncode == 0
    assert run(['commit', '-qm', 'first']).returncode == 0
    assert run(['push', '-q', 'origin', 'HEAD:main']).returncode == 0

    # the remote gains the stamp from another run, so this checkout does not track it
    subprocess.run(['git', 'clone', '-q', '-b', 'main', str(origin), str(other)], check=True)
    (other / 'docs').mkdir()
    (other / 'docs' / 'run_stamp.json').write_text('{"run_date": "2026-12-11", "run_ts": "x"}', encoding='utf-8')
    assert run(['add', '.'], cwd=other).returncode == 0
    assert run(['commit', '-qam', 'second'], cwd=other).returncode == 0
    assert run(['push', '-q', 'origin', 'HEAD:main'], cwd=other).returncode == 0

    # the run's tree holds an untracked copy of a path the remote carries, which is what blocked 117
    (work / 'docs').mkdir()
    (work / 'docs' / 'run_stamp.json').write_text('{"run_date": "2026-12-11", "local": true}', encoding='utf-8')
    blocked = run(['pull', '--rebase', 'origin', 'main'])
    assert blocked.returncode != 0, 'the collision did not reproduce, so this test proves nothing'
    assert 'untracked' in (blocked.stdout + blocked.stderr).lower(), blocked.stdout + blocked.stderr

    # the clearing the step runs, taken from the workflow itself
    text = (WF / 'daily.yml').read_text()
    step = block(text, "Commit the day's history first")
    start = step.index('clear_untracked_carried_by_remote() {')
    end = step.index('          }', start) + len('          }')
    script = step[start:end] + '\nclear_untracked_carried_by_remote\n'
    (work / 'docs' / 'local_only.txt').write_text('not on the remote', encoding='utf-8')
    cleared = subprocess.run(['bash', '-c', script], cwd=work, capture_output=True, text=True, env=env)
    assert cleared.returncode == 0, cleared.stdout + cleared.stderr
    assert not (work / 'docs' / 'run_stamp.json').exists(), 'the blocking untracked file was left in place'
    assert (work / 'docs' / 'local_only.txt').exists(), 'a file the remote does not carry was deleted'

    pulled = run(['pull', '--rebase', 'origin', 'main'])
    assert pulled.returncode == 0, pulled.stdout + pulled.stderr
    assert 'run_ts' in (work / 'docs' / 'run_stamp.json').read_text(encoding='utf-8'), 'the pull did not restore it'


def test_every_commit_fetches_and_rebases_before_it_pushes():
    """A rejected push means the remote moved, not that the commit is wrong.

    Run 117 lost the day's data to this: the data commit lost five pushes in a row to other runs and the step exited 1,
    so a good day was never published. Each attempt now fetches the remote tip and rebases onto it before pushing, and a
    rejection backs off instead of ending the run."""
    text = (WF / 'daily.yml').read_text()
    for start in ("Commit the day's history first", 'Commit the site and notebooks every day'):
        step = block(text, start)
        assert 'git fetch --quiet origin main' in step, f'{start}: the step pushes without fetching the remote tip'
        # -X theirs: the commit being replayed is this run's own work, and two overlapping runs write the same generated
        # files. On 12 December 2026 a watchdog run's commit landed while a dispatched run was building and eight
        # rebases failed on the ten page files, so the day was never pushed.
        assert 'git rebase -X theirs origin/main' in step, (
            f'{start}: the step does not rebase onto the remote tip before pushing, or cannot resolve a file both runs '
            'wrote')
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
                       ('daily.yml', 'Commit the poster')):
        b = block((WF / name).read_text(), step)
        assert 'git stash push' in b, f'{step} pulls over a tree it never cleared'
        assert 'pushed=0' in b and 'pushed" != 1' in b, f'{step} can exit 0 without a push having landed'
        assert 'git ls-files -u' in b, f'{step} does not check for unmerged paths after the pull'


def test_the_documents_step_alerts_with_the_failing_command():
    b = block((WF / 'daily.yml').read_text(), 'Documents and the model diagram')
    assert 'notify.py --docs-stale' in b, 'the documents step does not raise the stale-docs alert itself'
    assert 'DOCUMENTS STALE' in b, 'a builder failure is not named in the log'
    assert '\n          false\n' not in b, 'the sentinel false is still in the workflow'


def test_the_docs_workflow_cannot_push_over_a_refresh():
    """docs.yml has nothing to push: since 7f31ac6 the PDFs are release assets, not repository files, so the step that
    committed docs/pdf and had to wait for a refresh is gone. The guard is now the absence of a push rather than a
    check that one is safe, and this holds it to that."""
    t = (WF / 'docs.yml').read_text()
    assert 'git push' not in t and 'git commit' not in t, 'the docs workflow can push during a refresh run again'
    assert 'gh release upload' in t, 'the docs workflow no longer publishes the PDFs anywhere'


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
