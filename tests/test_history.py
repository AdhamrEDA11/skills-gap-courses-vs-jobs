"""Tests for pipeline/warehouse/history.py, run.py's run date, and the committed history. No warehouse needed. Run: python tests/test_history.py"""
import sys, csv, tempfile, os, datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history as h
IDS = {'SQL': 1, 'Python': 2, 'Excel': 3}
NEW = [('SQL', 10, 100, .1, 1, 50, .02), ('Python', 20, 100, .2, 2, 50, .04), ('Excel', 5, 100, .05, 3, 50, .06)]


def tmp():
    return Path(tempfile.mkdtemp()) / 'skill_daily.csv'


def test_run_date_is_one_value():
    assert h.run_date({'RUN_DATE': '2026-12-05'}) == '2026-12-05'
    assert h.run_date({}) == datetime.datetime.now(datetime.timezone.utc).date().isoformat()   # UTC, never the local date


def test_run_py_sets_run_date_before_notebooks():
    src = (ROOT / 'pipeline' / 'ops/run.py').read_text()
    assert "os.environ['RUN_DATE']=run_date()" in src
    for nb in (ROOT / 'notebooks').glob('0[1-5]_*.ipynb'):
        t = nb.read_text()
        assert 'datetime.date.today()' not in t.replace('DeprecationWarning', ''), nb.name
        assert "environ.get('RUN_DATE')" in t, nb.name


def test_legacy_rows_get_ids_and_unknown_quality():
    p = tmp()
    with open(p, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(h.LEGACY_COLS); w.writerow(['2026-12-02', 'SQL', 1, 10, .1, 1, 5, .2])
    r = h.read_skill_history(p, IDS)
    assert r[0]['skill_id'] == '1' and r[0]['run_quality'] == 'unknown' and r[0]['skill'] == 'SQL'


def test_append_keeps_old_days_and_replaces_same_day():
    p = tmp()
    h.append_skill_day('2026-12-02', NEW, 'full', 8, 8, p, IDS)
    h.append_skill_day('2026-12-03', NEW, 'degraded', 7, 8, p, IDS)
    kept, n = h.append_skill_day('2026-12-03', NEW, 'full', 8, 8, p, IDS)     # rerun of the same date
    r = h.read_skill_history(p, IDS)
    assert kept == 1 and n == 3 and len(r) == 6
    assert {x['run_quality'] for x in r if x['run_date'] == '2026-12-03'} == {'full'}
    assert [x['skill_id'] for x in r[:3]] == ['1', '2', '3']


def test_quality_of():
    ok = [('a', 'job', 'ok', 5, 10), ('b', 'job', 'ok', 5, 10), ('c', 'course', 'error', 0, 0)]
    assert h.quality_of(ok) == ('full', 2, 2)
    bad = ok + [('d', 'job', 'error', 0, 0)]
    assert h.quality_of(bad) == ('degraded', 2, 3)
    assert h.quality_of([('a', 'job', 'ok, partial:429', 5, 10)])[0] == 'degraded'
    assert h.quality_of([('a', 'job', 'ok', 0, 0)])[0] == 'degraded'      # status ok with nothing pulled (the arbeitnow case)


def test_check_catches_reassigned_ids_and_warns_on_jumps():
    p = tmp()
    h.append_skill_day('2026-12-02', NEW, 'full', 8, 8, p, IDS)
    big = [(s, j, d * 3, a, c, e, f) for s, j, d, a, c, e, f in NEW]
    h.append_skill_day('2026-12-03', big, 'full', 8, 8, p, IDS)
    fail, warn = h.check(p, IDS)
    assert not fail and any('not comparable' in w for w in warn)
    shifted = {'Python': 1, 'SQL': 2, 'Excel': 3}                    # the dictionary was reordered
    fail, _ = h.check(p, shifted)
    assert fail and 'reassigned' in fail[0]


def test_check_catches_duplicates():
    p = tmp()
    h.append_skill_day('2026-12-02', NEW, 'full', 8, 8, p, IDS)
    with open(p, 'a', newline='') as f:
        csv.DictWriter(f, h.SKILL_COLS, lineterminator='\n').writerow(dict(zip(h.SKILL_COLS, ['2026-12-02', 1, 'SQL', 1, 1, .1, 1, 1, .1, 'full', 8, 8])))
    assert any('duplicate' in x for x in h.check(p, IDS)[0])


def test_dictionary_ids_are_permanent_and_match_history():
    ids = h.dictionary_ids()
    assert len(set(ids.values())) == len(ids) >= 181
    fail, warn = h.check(h.HISTORY, ids)
    assert not fail, fail


def test_floor_flags_a_source_far_below_its_median():
    p = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    for d, n in (('2026-12-01', 5000), ('2026-12-02', 5200), ('2026-12-03', 4800)):
        h.append_run_day(d, [('a', 'job', 'ok', 9, 9, n), ('b', 'job', 'ok', 9, 9, 100)], p)
    today = [('a', 'job', 'ok', 9, 9, 2000), ('b', 'job', 'ok', 9, 9, 95)]
    assert h.floor_flags(today, '2026-12-04', p) == ['a']             # 2000 < 60% of 5000; b is within range
    assert h.quality_of([(r[0], r[1], r[2], r[3], r[4]) for r in today], ['a'])[0] == 'degraded'
    assert h.floor_flags(today, '2026-12-02', p) == []                 # fewer than 3 earlier days: nothing flagged
    h.append_run_day('2026-12-04', today, p, flagged=['a'])
    assert [r['below_floor'] for r in csv.DictReader(open(p)) if r['run_date'] == '2026-12-04'] == ['1', '0']


def test_run_daily_replaces_a_rerun():
    p = Path(tempfile.mkdtemp()) / 'run_daily.csv'
    h.append_run_day('2026-12-02', [('a', 'job', 'ok', 1, 2, 3)], p)
    h.append_run_day('2026-12-03', [('a', 'job', 'ok', 1, 2, 3)], p)
    h.append_run_day('2026-12-03', [('a', 'job', 'error', 0, 0, 0)], p)
    rows = list(csv.DictReader(open(p)))
    assert len(rows) == 2 and rows[1]['status'] == 'error'



def test_a_denominator_jump_carries_its_recorded_reason():
    """A collector that starts covering more of a board raises the denominator: the warning has to say so, or the next
    reader goes hunting for a source that never changed."""
    p = tmp()
    h.append_skill_day('2026-12-02', NEW, 'full', 8, 8, p, IDS)
    big = [(s, j, d * 3, a, c, e, f) for s, j, d, a, c, e, f in NEW]
    h.append_skill_day('2026-12-07', big, 'full', 8, 8, p, IDS)
    why = Path(tempfile.mkdtemp()) / 'reasons.csv'
    why.write_text('run_date,reason\n2026-12-07,the collector now reads the whole board\n')
    f, w = h.check(p, IDS, why)
    jump = [x for x in w if 'job denominator' in x]
    assert jump and 'recorded reason: the collector now reads the whole board' in jump[0], w
    f, w = h.check(p, IDS, why.parent / 'absent.csv')      # nothing recorded: the warning stands on its own
    jump = [x for x in w if 'job denominator' in x]
    assert jump and 'recorded reason' not in jump[0], w


def test_the_committed_reasons_file_explains_every_day_it_names():
    import csv as _csv
    rows = list(_csv.DictReader(open(h.REASONS, newline='', encoding='utf-8')))
    assert rows, 'the reasons file is there once a collector change is recorded'
    for r in rows:
        assert len(r['run_date']) == 10 and len(r['reason']) > 40, r


def test_a_recorded_coverage_change_restarts_the_floor_series():
    """A board that stops publishing halves its source. The source is healthy, so the floor must not flag it for a week:
    the change is written down, and the series it is judged against starts again from that day."""
    d = Path(tempfile.mkdtemp()); p = d / 'run_daily.csv'
    with open(p, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(h.RUN_COLS)
        for day, clean in (('2026-12-07', 220), ('2026-12-08', 213), ('2026-12-09', 213)):
            w.writerow([day, 'lever', 'job', 'ok', 2, clean, clean, 0])
    today = [('lever', 'job', 'ok', 2, 111, 110)]
    assert h.floor_flags(today, '2026-12-10', p, changes={}) == ['lever']   # nothing recorded: 110 is under 60% of 213
    why = d / 'reasons.csv'
    why.write_text('run_date,source,reason\n2026-12-10,lever,the second board stopped answering with postings at all\n',
                   encoding='utf-8')
    ch = h.coverage_changes(why)
    assert ch == {'lever': '2026-12-10'}, ch
    assert h.previous_clean('2026-12-10', p, changes=ch) == {}   # the series restarts at the recorded change
    assert h.floor_flags(today, '2026-12-10', p, changes=ch) == []
    assert h.band_flags([('lever', 'job', 'ok', 2, 4000, 4000)], '2026-12-10', p, changes=ch) == []
    # a row with no source is a whole-run change and restarts nobody's series
    why.write_text('run_date,source,reason\n2026-12-10,,a collector started reading a whole board this day\n', encoding='utf-8')
    assert h.coverage_changes(why) == {} and h.floor_flags(today, '2026-12-10', p, changes={}) == ['lever']

if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1; print('ok', k)
    print(n, 'tests passed')
