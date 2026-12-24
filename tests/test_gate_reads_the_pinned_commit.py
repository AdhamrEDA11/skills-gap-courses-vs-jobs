"""The gate must judge the pull the page was rendered from, not whatever the working tree holds when it runs.

The page is rendered at notebook 06 from the day's warehouse; mart_floor then compares the day's row counts with the
median of the days before it. Both read `data/history`, and nothing pinned that tree to one commit: a row that exists
only in the working tree - a partial write from this run, another run's leftover, a hand edit - moved the median the
day was judged against. A day could then be stopped, or let through, by history that was never published.

The run pins one commit at the top of the job and renders the page on it. The gate reads every earlier day from that
same commit; only the day under test comes from the working tree, because the run writes it after the pin.

On a2e4b5b this fails: there is no pinned tree to read, so the working-tree rows set the median and the day is called
blocking (25% of a median of 400) when the pinned tree says it is whole (100% of 100).

Run: python tests/test_gate_reads_the_pinned_commit.py
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mart_floor as MF  # noqa: E402

RUN = '2026-12-15'
EARLIER = ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14']
TABLE = 'mart_x.csv'


def write_history(path, per_day):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run_date', 'key'])
        for day, rows in per_day.items():
            for i in range(rows):
                w.writerow([day, f'{day}-{i}'])


def git(repo, *args):
    subprocess.run(['git', '-C', str(repo)] + list(args), check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def verdicts(history, pinned=None):
    """{table: verdict}, with the pinned tree when the gate has one and the working tree alone when it does not."""
    try:
        rows = MF.judge(RUN, path=history, changes={}, failed={}, pinned=pinned)
    except TypeError:
        # the previous signature: one tree, whatever the working tree holds at gate time
        rows = MF.judge(RUN, path=history, changes={}, failed={})
    return {table: verdict for table, n, med, share, verdict in rows}


def main():
    tmp = Path(tempfile.mkdtemp(prefix='mart-floor-test-'))
    repo = tmp / 'repo'
    repo.mkdir()
    hist = repo / 'data' / 'history'
    # the published history: five whole days of 100 rows
    write_history(hist / TABLE, {day: 100 for day in EARLIER})
    git(repo, 'init', '--quiet')
    git(repo, 'config', 'user.email', 'test@example.com')
    git(repo, 'config', 'user.name', 'test')
    git(repo, 'add', '-A')
    git(repo, 'commit', '--quiet', '-m', 'the published history')
    commit = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], check=True,
                            stdout=subprocess.PIPE, text=True).stdout.strip()

    # the working tree as the gate would find it: the day under test, plus rows for three earlier days that were never
    # published - a partial write, not history - which quadruple those days and move the median from 100 to 400
    working = {day: 100 for day in EARLIER}
    for day in ('2026-12-12', '2026-12-13', '2026-12-14'):
        working[day] = 400
    working[RUN] = 100
    write_history(hist / TABLE, working)

    blind = verdicts(hist)
    try:
        pinned_dir = MF.pinned_history(commit, root=repo)
    except AttributeError:
        # the previous code has no pinned tree at all: it reads the working tree for every day, which is the fault
        pinned_dir = None
    pinned = verdicts(hist, pinned=pinned_dir) if pinned_dir else blind

    print(f'working tree alone: {blind}')
    print(f'pinned at {commit[:7]}: {pinned}')

    assert blind.get('mart_x') == 'blocking', (
        f'the control is wrong: without a pinned tree the unpublished rows should make the day look blocking, '
        f'and it read {blind.get("mart_x")!r}')
    assert pinned.get('mart_x') == 'ok', (
        f'the gate read history the page was not rendered from: {pinned.get("mart_x")!r} for a day that is whole in '
        f'the pinned tree. Rows that exist only in the working tree must not move the median the day is judged against')
    print('the gate judged the day on the pinned commit, and the working-tree rows did not move the verdict')


if __name__ == '__main__':
    main()
