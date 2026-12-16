"""The archive limit is a computed line, not a typed one, and it moves when the archive grows.

Pages 1 and 4 are shown from 10 December 2026 because the raw snapshot did not exist before that day: those earlier days
were published from a landing store nobody kept, so nothing can recompute them from source. That is the one caveat the pack
still needs, and a typed date would go stale the first time an earlier day is rebuilt.

Run: python tests/test_archive_window.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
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


def main():
    for test in (the_line_names_the_gap_between_the_archive_and_the_warehouse, an_earlier_rebuilt_day_moves_the_line,
                 the_documents_have_one_call_for_it):
        test()
    print('3 tests passed')


if __name__ == '__main__':
    main()
