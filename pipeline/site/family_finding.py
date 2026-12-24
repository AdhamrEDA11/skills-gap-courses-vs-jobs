"""The finding page 6 opens with, computed from the run's own fact_family_path.

Page 6 listed fourteen families with a "top required skills covered" card each (2/12, 8/12, 5/7) and left the reader to
notice that not one of them is full. The result was stated nowhere in words, so the page read as a set of partial
suggestions rather than as the finding it is.

The sentence that states it cannot be typed. The best family has moved: 10 of 12 on 5 to 7 December, 6 of 12 on the
9th, and eight of twelve from the 13th, and one family carries a seven-skill requirement rather than twelve, so a fixed
figure in the notebook would be wrong within a day and a fixed family name wrong the moment the pool changes. So the paragraph is
built here, from the rows the run holds, and the test that guards it recomputes the same paragraph from
data/history/fact_family_path.csv and fails when the page and the record disagree.

What the paragraph says, all of it computed:
  * whether any family covers every required skill (today none does, and the sentence says so as a result about the
    catalogues rather than a gap in the analysis);
  * the closest and the furthest family, with each family's own requirement as the denominator, naming every family
    that ties;
  * the number of selected courses, in courses and in families.

Rows are the run's fact_family_path: one row per (family, step) with the skills covered after that step and the
family's requirement. The last step is the coverage the path reaches.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import html

E = html.escape

BEGIN = '<!-- coverage-finding:begin run={run} -->'
END = '<!-- coverage-finding:end -->'

# One sentence, two homes: the page 6 paragraph and the limits box on every page. Kept here so a copy edit cannot make
# the box say something the page does not.
CLAIM = "Paths use a subset of the catalog entries and can leave skills uncovered."
RESULT = 'Coverage measures matches in the selected MIT listings only.'


def last_step(rows):
    """The row that carries the coverage each family's path reaches: its highest step."""
    reached = {}
    for row in rows:
        family = row['role_family']
        step = int(row.get('step') or 0)
        if family not in reached or step > int(reached[family].get('step') or 0):
            reached[family] = row
    return reached


def families(rows):
    """[(family, covered, required)] best first, then by name so a tie is stable."""
    found = [(f, int(r.get('covered_after') or 0), int(r.get('required') or 0)) for f, r in last_step(rows).items()]
    return sorted(found, key=lambda x: (-x[1], x[0]))


def pool(rows):
    """Courses in the set selected for the paths."""
    return len({r.get('course_key') for r in rows if r.get('course_key')})


def names(pairs):
    found = [f for f, c, q in pairs]
    if len(found) == 1:
        return found[0]
    return ', '.join(found[:-1]) + ' and ' + found[-1]


def figures(pairs):
    """One clause per denominator: families that tie on the same requirement share one clause."""
    by = {}
    for family, covered, required in pairs:
        by.setdefault((covered, required), []).append(family)
    parts = []
    for (covered, required), fams in sorted(by.items(), key=lambda kv: -kv[0][0]):
        parts.append(f'{names([(f, covered, required) for f in fams])} at {covered} of {required}')
    return ' and '.join(parts)


def summary(rows):
    found = families(rows)
    if not found:
        return {}
    top, bottom = found[0][1], found[-1][1]
    return {
        'families': len(found),
        'pool': pool(rows),
        'full': [x for x in found if x[1] >= x[2]],
        'best': [x for x in found if x[1] == top],
        'worst': [x for x in found if x[1] == bottom],
        'all': found,
    }


def paragraph(rows):
    """The finding, in words the run's own rows support. Empty when the run holds no path rows."""
    s = summary(rows)
    if not s:
        return ''
    n = s['families']
    if s['full']:
        lead = (f'<b>{E(names(s["full"]))} cover every required skill in their selected paths.</b> '
                f'The other {n - len(s["full"])} of the {n} families fall short of the skills their roles ask for.')
    else:
        lead = f'<b>No path covers every required skill.</b> All {n} families fall short of the skills their roles ask for.'
    closest = ('The closest is ' if len(s['best']) == 1 else 'The closest are ') + E(figures(s['best'])) + '.'
    furthest = ('The furthest is ' if len(s['worst']) == 1 else 'The furthest are ') + E(figures(s['worst'])) + '.'
    size = (f'The paths select {s["pool"]} courses across {n} families.')
    return ' '.join([lead, closest, furthest, size, RESULT])


def block(rows, run):
    """The paragraph wrapped in its markers, so the page can be checked against the record it was built from."""
    text = paragraph(rows)
    if not text:
        return ''
    return f'{BEGIN.format(run=E(str(run)))}\n<div class="note">{text}</div>\n{END}'


def from_history(frame, run):
    """Rows for one run out of the committed history table, in the shape paragraph() takes."""
    part = frame[frame['run_date'].astype(str) == str(run)]
    return [{'role_family': r.role_family, 'step': r.step, 'course_key': r.course_key,
             'covered_after': r.covered_after, 'required': r.required} for r in part.itertuples()]
