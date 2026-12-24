"""The sentence the Paths page carries when its step count falls, so a reader who saw the old figure is not left guessing.

The evidence rule that landed on 11 December requires a course's own text to support the skill a path step credits it
with. On 10 December the page carried 109 step-to-skill pairs; under the rule at least 10 of them could not stand under
any reading, and more fall away with the ones that only an ordinary word in a description had justified. The drop is the
correction, not a regression, but a number that moves without a word beside it reads as a fault. So the page says it, in
the page's own text, with both numbers and the date the earlier one was published.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)


def note(current, previous, previous_date, drop=0.10):
    """'' unless the path lost at least `drop` of its steps against the previous published run.

    current and previous are step counts; previous_date is the run date the earlier count belongs to. Nothing is said
    when there is no earlier count to compare with, when the count held, or when it rose: only a material fall needs
    explaining, and a page that explains noise is worse than a silent one."""
    if current is None or previous is None:
        return ''
    try:
        current, previous = int(current), int(previous)
    except (TypeError, ValueError):
        return ''
    if not previous or not previous_date or current >= previous:
        return ''
    if current > previous * (1 - drop):
        return ''
    lost = previous - current
    # counted in the unit a reader can count on the page: one numbered row is one step, and each family's card totals
    # those rows. The step-to-skill pairs inside the "Adds skills" column are a different number, and a note that quoted
    # them would not match what the table shows.
    return (f'This page carried {previous:,} path steps for the {previous_date} run and carries {current:,} now, '
            f'{lost:,} fewer. One numbered row is one step. The path builder no longer counts a course for a skill '
            'unless the title supports it or the documented exact-topic exception applies. Description mentions no '
            'longer qualify. Fewer steps may reflect stricter evidence or a change in catalogue or demand.')
