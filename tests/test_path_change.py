"""The Paths page must say when its step count falls, and stay silent when it does not.

The evidence rule that landed on 11 December removes path steps that a single ordinary word in a course description used
to justify. The page carried 109 step-to-skill pairs for the 10 December run. A reader who saw that number and then sees
a smaller one has no way to tell a correction from a broken pipeline unless the page says which it is.

Run: python tests/test_path_change.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import path_change


import re

# fact_family_path is the current-state mart and has no run_date column; only the history file carries one. This finds a
# filter on that column anywhere near the table name, in any case, through an alias, and across a line break - and it
# leaves the history CSV read alone, because that is the correct way to reach the column.
TABLE = re.compile(r'fact_family_path\b', re.I)
COLUMN = re.compile(r'\brun_date', re.I)


def offences(text):
    """Snippets that name run_date within 80 characters of fact_family_path, in either order.

    Either order because a subquery can put the column before the table. A .csv path is a file read, not a filter, so
    the history file the note is supposed to use is not flagged."""
    # a comment explaining the fault names both words and is not a query
    text = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))
    out = []
    for m in TABLE.finditer(text):
        window = text[max(0, m.start() - 80):m.end() + 80]
        if '.csv' in window.lower():
            continue
        if COLUMN.search(window):
            out.append(window.strip())
    return out


def main():
    fell = path_change.note(70, 109, '2026-12-10')
    assert fell, 'a fall from 109 to 70 is material and the page says nothing'
    assert '109' in fell and '70' in fell and '2026-12-10' in fell, fell
    assert 'Description mentions no longer qualify' in fell, fell

    assert path_change.note(106, 109, '2026-12-10') == '', 'a 3% wobble is not material and must not be explained'
    assert path_change.note(120, 109, '2026-12-10') == '', 'a rise is not a fall'
    assert path_change.note(70, 0, '2026-12-10') == '', 'with no earlier count there is nothing to compare against'
    assert path_change.note(70, 109, '') == '', 'a count with no date cannot be attributed to a run'
    assert path_change.note(None, 109, '2026-12-10') == '', 'a missing count is not a fall'

    # the threshold is a parameter, so a caller can be stricter without a second implementation
    assert path_change.note(95, 109, '2026-12-10'), 'a 13% fall is over the default 10% and must be explained'
    assert path_change.note(95, 109, '2026-12-10', drop=0.20) == '', '13% is under a 20% threshold'
    # the counts must come from the history file: fact_family_path is the current-state mart and carries no run_date.
    # Run 114 failed inside notebook 06 with "Invalid column name 'run_date'" because the note queried it there.
    #
    # The guard is proven against the shapes that would slip past a naive one - a plain filter, an uppercase WHERE, an
    # aliased column, and a subquery with the table on a different line - and against the two shapes that are fine: a
    # read of the history CSV, and a query on the table that does not touch run_date.
    cases = {
        'plain': ("select count(*) from fact_family_path where run_date=?", True),
        'uppercase WHERE': ("select count(*) from fact_family_path WHERE run_date=?", True),
        'aliased table': ("select count(*) from fact_family_path f where f.run_date=?", True),
        'subquery across lines': ("select * from (\n  select run_date, course_key\n  from fact_family_path\n) x", True),
        'history csv read': ("pd.read_csv(ROOT/'data'/'history'/'fact_family_path.csv', dtype={'run_date': str})", False),
        'table without run_date': ("select count(*) from fact_family_path", False),
        'a comment about the fault': ("# fact_family_path carries no run_date\nselect 1", False),
    }
    for label, (text, expected) in cases.items():
        caught = bool(offences(text))
        assert caught == expected, (
            f'the guard {"misses" if expected else "wrongly flags"} the {label} shape: {text!r}')

    import json as _json
    bad = []
    for nb_path in sorted((ROOT / 'notebooks').glob('*.ipynb')):
        nb = _json.loads(nb_path.read_text(encoding='utf-8'))
        src = '\n'.join(''.join(c['source']) for c in nb['cells'] if c.get('cell_type') == 'code')
        bad += [f'{nb_path.name}: {hit!r}' for hit in offences(src)]
    assert not bad, ('a notebook filters run_date on fact_family_path, which has no such column: the counts must come '
                     'from data/history/fact_family_path.csv. ' + '; '.join(bad[:3]))
    nb = _json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))
    src = '\n'.join(''.join(c['source']) for c in nb['cells'])
    assert "_hfp=pd.read_csv(ROOT/'data'/'history'/'fact_family_path.csv'" in src, (
        'the p6 note no longer counts steps from data/history/fact_family_path.csv, so it is reading a table that has no '
        'run_date')
    print('ok: the page says how many steps it lost and why, and stays silent on a wobble, a rise or no earlier count')


if __name__ == '__main__':
    main()
