"""A course's skill pairs are published for every provider; a course's own fields are not.

Run: python tests/test_course_keys.py

Why: on 8 December 2026 run 47980456824 stopped at the model guard because data/history/fact_course_skill.csv
had been put behind the provider switch: 121 of 181 skills no longer matched the courses counted in mart_skill_gap. The switch
is about what a provider's terms let us copy, and a pair of keys is not catalogue text. This test holds the line in both
directions: the keys-only table keeps every provider, and the tables that carry a title or a URL keep none of the off-switch
ones. It reads the committed history, so it fails before a run discovers the same thing in production.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history_tables
import publish

HISTORY = ROOT / 'data' / 'history'
KEYS = HISTORY / 'fact_course_skill.csv'


def blocks(path):
    """{run_date: {provider: rows}} for a history file whose course_key starts with the provider."""
    out = defaultdict(lambda: defaultdict(int))
    header = None
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        header = r.fieldnames
        for row in r:
            out[row['run_date']][(row['course_key'] or '').split(':')[0]] += 1
    return header, out


def off_switch():
    return {s for s, on in publish.PROVIDER_PUBLISH.items() if not on}


def test_the_keys_only_table_is_not_behind_the_switch():
    assert 'fact_course_skill' not in history_tables.COURSE_ROW_TABLES, \
        'fact_course_skill follows the provider switch again, which breaks the courses-per-skill identity'
    assert 'fact_family_path' in history_tables.COURSE_ROW_TABLES, \
        'fact_family_path carries a title and a source_url, so it must stay behind the switch'


def test_the_keys_only_table_carries_no_free_text():
    header, _ = blocks(KEYS)
    assert header == ['run_date', 'course_key', 'skill_id'], header


def test_an_off_switch_provider_keeps_its_pairs():
    header, b = blocks(KEYS)
    days = sorted(b)
    assert days, 'the committed history has no fact_course_skill block'
    newest = b[days[-1]]
    earlier = set()
    for d in days[:-1]:
        earlier |= set(b[d])
    dropped = earlier - set(newest)
    assert not dropped, f'providers dropped from the newest block: {sorted(dropped)}'
    off = off_switch()
    assert off & set(newest) or not off, f'no off-switch provider has pairs in the newest block: {sorted(newest)}'


# The day the switch reached the history files. Blocks stored before it were written with every provider in them; the
# three days that carry off-switch rows (2026-12-05 to 2026-12-07) are named in SOURCES-AND-TERMS.md rather than rewritten,
# because rewriting a published day is not how a past day is corrected. From this date on, the rule is absolute.
CUTOVER = '2026-12-08'


def test_a_table_with_a_title_keeps_none_of_the_off_switch_ones():
    off = off_switch()
    checked = 0
    for name in ('stg_course', 'dim_course', 'fact_family_path'):
        path = HISTORY / f'{name}.csv'
        if not path.exists():
            continue
        header, b = blocks(path)
        if 'course_key' not in (header or []):
            continue
        for day in sorted(b):
            if day < CUTOVER:
                continue
            leaked = off & set(b[day])
            assert not leaked, f'{name} carries {sorted(leaked)} rows on {day}, which is after the cut-over'
            checked += 1
    print(f'     {checked} block(s) at or after {CUTOVER} checked for off-switch rows in a title-bearing table')


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok  ', name)
            except AssertionError as e:
                fails += 1
                print('FAIL', name, e)
    print(f'{fails} failed')
    sys.exit(1 if fails else 0)
