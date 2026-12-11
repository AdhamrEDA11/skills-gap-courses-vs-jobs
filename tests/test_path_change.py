"""The Paths page must say when its step count falls, and stay silent when it does not.

The evidence rule that landed on 11 December removes path steps that a single ordinary word in a course description used
to justify. The page carried 109 step-to-skill pairs for the 10 December run. A reader who saw that number and then sees
a smaller one has no way to tell a correction from a broken pipeline unless the page says which it is.

Run: python tests/test_path_change.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import path_change


def main():
    fell = path_change.note(70, 109, '2026-12-10')
    assert fell, 'a fall from 109 to 70 is material and the page says nothing'
    assert '109' in fell and '70' in fell and '2026-12-10' in fell, fell
    assert 'correction, not a regression' in fell, fell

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
    import json as _json
    import re as _re
    nb = _json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))
    src = '\n'.join(''.join(c['source']) for c in nb['cells'])
    assert "_hfp=pd.read_csv(ROOT/'data'/'history'/'fact_family_path.csv'" in src, (
        'the p6 note no longer counts steps from data/history/fact_family_path.csv, so it is reading a table that has no '
        'run_date')
    assert not _re.search(r"fact_family_path\s+where\s+run_date", src), (
        'a notebook filters run_date on fact_family_path, which has no such column: the counts must come from the history '
        'file')
    print('ok: the page says how many steps it lost and why, and stays silent on a wobble, a rise or no earlier count')


if __name__ == '__main__':
    main()
