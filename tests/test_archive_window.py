"""The archive limit is a computed line, not a typed one, and it moves when the archive grows.

Pages 1 and 4 are shown from 10 December 2026 because the raw snapshot did not exist before that day: those earlier days
were published from a landing store nobody kept, so nothing can recompute them from source. That is the one caveat the pack
still needs, and a typed date would go stale the first time an earlier day is rebuilt.

Run: python tests/test_archive_window.py
"""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import archive_window as AW  # noqa: E402
import measure_values as MV  # noqa: E402


def tree(days, stored):
    root = Path(tempfile.mkdtemp())
    for day in days:
        d = root / 'data' / 'history' / 'course' / day
        d.mkdir(parents=True)
        (d / 'stg_course_published.csv').write_text('course_key,source\nmit_ocw:1,mit_ocw\n', encoding='utf-8')
    hist = root / 'data' / 'history'
    (hist / 'pipeline_run.csv').write_text('run_date,source\n' + ''.join(f'{d},greenhouse\n' for d in stored),
                                           encoding='utf-8')
    return root


def the_line_names_the_gap_between_the_archive_and_the_warehouse():
    line = AW.sentence()
    assert line.startswith('Course figures are shown from 2026-12-10'), line
    assert '2026-12-02 to 2026-12-09' in line, line
    assert 'cannot be recomputed from source' in line, line
    print(f'ok {line}')


def an_earlier_rebuilt_day_moves_the_line():
    """The point of computing it: the sentence follows the archive instead of being typed once and going stale."""
    root = tree(['2026-12-08', '2026-12-09', '2026-12-10'], ['2026-12-02', '2026-12-10'])
    line = AW.sentence(root=root)
    assert 'shown from 2026-12-08' in line, line
    assert '2026-12-02 to 2026-12-07' in line, line
    root2 = tree(['2026-12-02', '2026-12-10'], ['2026-12-02', '2026-12-10'])
    assert AW.sentence(root=root2) == '', 'a fully covered archive still states a limit'
    print('ok an earlier rebuilt day moves the line, and a full archive states no limit')


def the_documents_have_one_call_for_it():
    """The generators import measure_values, so that is where the line comes from: one source, no second copy."""
    line = MV.archive_window()
    assert line == AW.sentence(), (line, AW.sentence())
    assert '2026-12-10' in line, line
    print('ok measure_values.archive_window() is the call the documents use')


def the_pages_that_read_the_archive_state_the_limit():
    """Pages 1 and 4 read course figures out of the rebuilt archive, so they carry the line; no other page does.

    A reader on page 1 meets a course count from 10 December and nothing that says why it starts there. The line now
    sits directly above the limits box on both pages, and on no page that reads no course figures: a limit stated where
    it does not apply teaches a reader to skip limits.
    """
    line = MV.archive_window()
    assert line, 'the archive limit is empty today, so this check would hold nothing'
    for name in ('p1.html', 'p4.html'):
        text = (ROOT / 'site' / name).read_text(encoding='utf-8')
        assert line in text, f'{name} does not state the archive limit: {line}'
        assert text.count(line) == 1, f'{name} states the archive limit more than once'
    for page in sorted((ROOT / 'site').glob('*.html')):
        if page.name in ('p1.html', 'p4.html'):
            continue
        assert line not in page.read_text(encoding='utf-8'), (
            f'{page.name} states a limit about the course archive, and it reads no course figures')
    print('ok pages 1 and 4 state the archive limit, and no page that reads no course figures does')


def the_notebook_asks_for_the_line_instead_of_writing_it():
    """The dates belong to the generator: a typed day goes stale the first time an earlier one is rebuilt."""
    notebook = json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))
    text = '\n'.join(''.join(cell['source']) for cell in notebook['cells'])
    assert 'archive_window()' in text, 'the notebook never asks the generator for the line'
    assert 'Course figures are shown from' not in text, 'the notebook types the sentence instead of asking for it'
    for day in re.findall(r'\d{4}-\d{2}-\d{2}', MV.archive_window()):
        assert day not in text, (f'the notebook types {day}, a date the archive owns: rebuild an earlier day and the '
                                 'typed date is wrong on the page')
    print('ok the notebook asks for the line and types neither the sentence nor its dates')


def main():
    for test in (the_line_names_the_gap_between_the_archive_and_the_warehouse, an_earlier_rebuilt_day_moves_the_line,
                 the_documents_have_one_call_for_it, the_pages_that_read_the_archive_state_the_limit,
                 the_notebook_asks_for_the_line_instead_of_writing_it):
        test()
    print('5 tests passed')


if __name__ == '__main__':
    main()
