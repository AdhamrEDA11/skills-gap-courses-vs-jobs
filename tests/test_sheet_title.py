"""The Sheet title must be built from the history the sync wrote, the repo SHA and the run, never typed.
Run: python tests/test_sheet_title.py
No Google: a stand-in client holds the title in memory."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import sheet_title as T


class FakeClient:
    def __init__(self, title=''):
        self._t = title
        self.writes = []

    def title(self):
        return self._t

    def set_title(self, text):
        self._t = text
        self.writes.append(text)


def main():
    # the format, with the four fields in the order the title has always carried them
    want = ('Skills Gap exports (private, Power BI source) - history to 2026-12-07, 6 run dates - '
            'repo main adb1cb5, data run 2026-12-07')
    got = T.title_text('2026-12-07', 6, 'adb1cb5', '2026-12-07')
    assert got == want, got
    assert got.startswith(T.NAME) and 'None' not in got, got

    # every field moves with its own input: nothing comes from the clock or from a typed value
    moved = T.title_text('2026-12-08', 7, 'beef123', '2026-12-08')
    assert moved != got and 'beef123' in moved and '7 run dates' in moved and 'history to 2026-12-08' in moved, moved
    # the two dates are separate fields: a history that ends before the mirrored run keeps both
    split = T.title_text('2026-12-06', 5, 'abc1234', '2026-12-07')
    assert 'history to 2026-12-06' in split and 'data run 2026-12-07' in split, split

    # the span is read from the history files: newest day, and distinct days across files
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'a.csv').write_text('run_date,skill,jobs\n2026-12-05,x,1\n2026-12-06,x,2\n2026-12-07,x,3\n')
        (d / 'b.csv').write_text('run_date,country,jobs\n2026-12-06,EG,4\n2026-12-07,EG,5\n')
        assert T.history_span(d) == ('2026-12-07', 3), T.history_span(d)
        (d / 'c.csv').write_text('no_run_date\n1\n')
        assert T.history_span(d) == ('2026-12-07', 3), 'a file without run_date must not move the span'

    # an empty history stops the run rather than writing an empty title
    with tempfile.TemporaryDirectory() as d:
        try:
            T.history_span(Path(d))
        except SystemExit as e:
            assert 'no run dates' in str(e), e
        else:
            raise AssertionError('an empty history must stop the title')

    # a title that already says this is left alone; a stale one is rewritten
    c = FakeClient(want)
    old, changed = T.sync_title(c, want)
    assert (old, changed, c.writes) == (want, False, []), (old, changed, c.writes)
    stale = 'Skills Gap exports (private, Power BI source) - history to 2026-12-06, 5 run dates - repo main 907c0cb, data run 2026-12-06'
    c = FakeClient(stale)
    old, changed = T.sync_title(c, want)
    assert old == stale and changed and c.writes == [want], (old, changed, c.writes)

    print('OK: title built from the history files, the repo SHA and the run; a current title is not rewritten')
    return 0


if __name__ == '__main__':
    sys.exit(main())
