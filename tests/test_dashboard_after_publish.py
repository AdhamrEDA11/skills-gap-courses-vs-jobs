"""The dashboard-day check runs after the run has published the day it checks.

On 28 December 2026 run 52235474256 failed "Tests (the data)" with

    FAIL | the dashboard publishes the day the marts hold | dashboard 2026-12-27 against marts 2026-12-28

and the day was never published: the check lived in tests/test_site_sources_match_the_model.py, which runs before the
publish step, and the dashboard feed is built from data/published/manifest.json. Before the publish that file still names
the previous run's day, so on the first run of a day the two could not agree and no run could ever publish a new day.

The property, not the step that happens to implement it: the check that the dashboard carries the day the marts hold runs
in a step after the publish and after the run's own manifest is written, and nothing before the publish reads the feed.

On c30a5f3 this fails: the check is in the pre-publish list and no step runs tests/test_dashboard_day.py.

Run: python tests/test_dashboard_after_publish.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
PUBLISH = 'publish'
MANIFEST = 'manifest'
FEED_TEST = 'tests/test_dashboard_day.py'
PRE_PUBLISH = ROOT / 'tests' / 'test_site_sources_match_the_model.py'

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}')


sys.path.insert(0, str(ROOT / 'pipeline' / 'ops'))
import workflow_steps as WF  # noqa: E402
STEPS = WF.load('daily.yml')


def at(sid):
    """Where the step with this id starts."""
    return WF.by_id(STEPS, sid)['start']


def step_holding(marker):
    """Where the step that runs this file starts, or -1."""
    for s in STEPS:
        if marker in s['body']:
            return s['start']
    return -1


publish_step = WF.by_id(STEPS, PUBLISH)['text']
check('a failed Power BI publication stops the refresh', 'continue-on-error:' not in publish_step,
      'the day could advance without replacing the files Power BI reads')
check('the Power BI export is checked before committing it',
      'python pipeline/warehouse/publish.py --check' in publish_step and at(PUBLISH) < at('history'),
      'verify the public model before committing the day')

publish = at(PUBLISH)
manifest = at(MANIFEST)
feed = step_holding(FEED_TEST)

check('the workflow has the publish step this is ordered against', publish >= 0, 'no publish step in daily.yml')
check('the workflow has the step that writes the run manifest', manifest >= 0, 'no manifest step in daily.yml')
check('some step runs the dashboard-day check', feed >= 0, f'no step names {FEED_TEST}')
check('the dashboard-day check runs after the publish', 0 <= publish < feed,
      'it runs before the day it checks has been published')
check('the dashboard-day check runs after the run manifest is written', 0 <= manifest < feed,
      'it runs before the run manifest it reads has been written')

# Nothing before the publish may read the feed: that is what made the old check impossible to pass.
pre = PRE_PUBLISH.read_text(encoding='utf-8')
check('the pre-publish data test does not read the dashboard feed', 'live.json' not in pre,
      'tests/test_site_sources_match_the_model.py still reads the feed before the publish')

loop = re.search(r'for t in ([^;]+);\s*do python tests/\$t\.py', TEXT)
names = set(loop.group(1).split()) if loop else set()
check('the pre-publish data list does not carry the dashboard-day check', 'test_dashboard_day' not in names,
      'test_dashboard_day is in the list that runs before the publish')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nthe dashboard-day check runs after the publish, and nothing before it reads the feed')
