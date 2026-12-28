"""A published day gets its course tables rebuilt without anyone dispatching it.

What went wrong on 17 December: the daily run built the course tables from its own exports for its own build and never
kept them per day, and pipeline/warehouse/rebuild_archive.py only ever ran when a hand dispatched it. So the day the site was
serving had no rebuilt tables, and every course measure on pages 1 and 4 failed on it while nothing looked broken.

Two things are pinned here: which days the automatic run picks, and that the workflow actually fires itself.

Run: python tests/test_rebuild_archive_days.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import rebuild_archive as RA  # noqa: E402

WORKFLOW = ROOT / '.github' / 'workflows' / 'rebuild-archive.yml'
fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    # a picking check shows what it picked; a pin shows nothing, so a pass never reads as a complaint
    print(f'PASS | {name}' + (f' | {detail}' if detail.startswith('picked') else ''))


def built(out, day, table='mart_course_provider.csv'):
    d = Path(out) / day
    d.mkdir(parents=True, exist_ok=True)
    (d / table).write_text('source,courses\n', encoding='utf-8')


out = Path(tempfile.mkdtemp())
listed = [('2026-12-15', 'raw-2026-12-15-1'), ('2026-12-16', 'raw-2026-12-16-2'),
          ('2026-12-17', 'raw-2026-12-17-3')]
for day in ('2026-12-15', '2026-12-16'):
    built(out, day)

got = RA.days_to_rebuild(listed, out)
check('a day with no rebuilt tables is rebuilt', got == ['2026-12-17'], f'picked {got}')

# The newest day is rebuilt even when it already has tables: a later run of a date supersedes the earlier one, so the
# day's figures move and a skip would leave the earlier run's numbers standing as the day's.
built(out, '2026-12-17')
got = RA.days_to_rebuild(listed, out)
check('the newest day is rebuilt even when its tables exist', got == ['2026-12-17'], f'picked {got}')

# A directory without the table it needs is not a rebuilt day: a run that died after making the directory would
# otherwise be read as covered, which is the same silence the whole fix exists to end.
half = Path(tempfile.mkdtemp())
built(half, '2026-12-15')
(half / '2026-12-16').mkdir(parents=True)
(half / '2026-12-16' / 'mart_course_level.csv').write_text('source,level\n', encoding='utf-8')
got = RA.days_to_rebuild(listed, half)
check('a half-written day counts as missing', got == ['2026-12-16', '2026-12-17'], f'picked {got}')

check('an empty archive rebuilds nothing', RA.days_to_rebuild([], out) == [], 'picked something')

wf = WORKFLOW.read_text(encoding='utf-8')
on_block = wf.split('permissions:', 1)[0]
check('the rebuild fires when the daily refresh completes',
      'workflow_run:' in on_block and 'daily-refresh' in on_block and 'completed' in on_block, 'no completion trigger')
check('a schedule is the fallback for a dropped completion event', 'schedule:' in on_block and 'cron:' in on_block,
      'no fallback schedule')
check('a hand can still name days', 'workflow_dispatch:' in on_block, 'dispatch input gone')
# 28 December 2026: two failed daily runs each left a raw snapshot, and this workflow rebuilt them into
# data/history/course/ and course_day.csv, committing 2026-12-28 into history while the site still served the 27th. That
# moved the archive window the pages offer and reddened the date-window test, for a day nobody could read.
check('a failed daily run cannot commit a day into history',
      "github.event.workflow_run.conclusion == 'success'" in wf,
      'the rebuild fires on a failed daily run and commits a day the site never carried')
check('the schedule and a hand dispatch still rebuild',
      "github.event_name != 'workflow_run'" in wf, 'the condition gates the schedule and the dispatch too')
check('the automatic run asks for the days that need it, not every day',
      '--missing' in wf, 'the rebuild step does not use --missing')
check('the comparison reads what the rebuild wrote instead of downloading it twice',
      '--compare-only' in wf, 'the compare step still rebuilds')
check('naming days by hand still rebuilds exactly those',
      '--days ${DAYS}' in wf, 'the --days path is gone')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nall rebuild-archive checks passed')
