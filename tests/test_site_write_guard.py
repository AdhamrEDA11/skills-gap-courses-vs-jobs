"""No test may leave anything different in site/ inside the checkout: the commit step stages site/, so a stray write
from a test is published as if the pipeline wrote it.

Run 110 was dispatched on a patch whose only flaw was this. notify.main() started writing site/last_attempt.json, and
tests/test_notify.py calls main() in-process, so the step-14 loop left a record in the tree with no run id and an outcome
taken from the test's environment. The site commit would have published it, and the footer would have claimed a failed
refresh that never happened. The per-test fix (a temp record path in test_notify) stops that one; this stops the class.

The workflow takes a snapshot of site/ before the loop and this runs last in the loop, so what it compares is what the
tests did, not what the pipeline rebuilt earlier in the run:

    python tests/test_site_write_guard.py --start     # before the loop, in the same step
    python tests/test_site_write_guard.py             # last in the loop

Run: python tests/test_site_write_guard.py [--start]
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
KEY = hashlib.sha256(str(ROOT).encode()).hexdigest()[:12]
STATE = Path(tempfile.gettempdir()) / f'skills-gap-site-baseline-{KEY}.json'


def snapshot():
    """Every file under site/, by path, with the hash of its bytes. A tracked file the pipeline rebuilt shows here too,
    which is why the comparison is against the state the loop started in rather than against git HEAD."""
    return {str(p.relative_to(SITE)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(SITE.rglob('*')) if p.is_file()}


def diff(before, after):
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return added, removed, changed


def main():
    now = snapshot()
    if '--start' in sys.argv:
        STATE.write_text(json.dumps(now, sort_keys=True), encoding='utf-8')
        print(f'ok: site/ snapshot taken before the loop ({len(now)} files)')
        return
    assert STATE.is_file(), (
        f'no site/ snapshot at {STATE}: the workflow runs this with --start before the test loop, and a guard that '
        'cannot compare has not passed')
    before = json.loads(STATE.read_text(encoding='utf-8'))
    added, removed, changed = diff(before, now)
    assert not (added or removed or changed), (
        'the test loop left site/ different from the state it started in, and the commit step stages site/: '
        + '; '.join([f'new {a}' for a in added] + [f'deleted {r}' for r in removed] + [f'rewritten {c}' for c in changed]))
    print(f'ok: the loop left all {len(now)} files in site/ exactly as it found them')


if __name__ == '__main__':
    main()
