"""Tests for pipeline/warehouse/model_guard.py on scratch copies of the exports in model form. Run: python tests/test_model_guard.py
No warehouse needed. Each test breaks one thing in a copy and expects the guard to fail exactly that check."""
import sys, json, shutil, tempfile, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import model_guard


import os
import export_types
RENAME = {'mart_family_summary': {'all_jobs': 'jobs_all_sources', 'feed_jobs': 'jobs_unfiltered_feed', 'feed_share': 'share_of_unfiltered_feed',
                                  'himalayas_feed_jobs': 'jobs_himalayas_feed', 'himalayas_feed_share': 'share_of_himalayas_feed'},
          'mart_skill_gap': {'all_jobs': 'denominator_jobs', 'all_courses': 'denominator_courses'},
          'mart_country_summary': {'share_of_resolved': 'share_of_placed_jobs', 'share_of_current': 'share_of_all_jobs'},
          'mart_country_reach': {'listed_jobs': 'listed_country_mentions'}}


def model_form(dst):
    """The repo's published exports in the form Power BI loads (what the export step writes): export_types applied, description
    dropped, gate_results.source added, gap marts carry skill_id, columns renamed. Set MODEL_GUARD_ROOT to use a ready-made root."""
    src = ROOT / 'data' / 'exports'
    (dst / 'data' / 'exports').mkdir(parents=True)
    shutil.copytree(ROOT / 'reference', dst / 'reference')
    rd = lambda t: list(csv.reader(open(src / f'{t}.csv', newline='', encoding='utf-8')))
    srcs = {r[0] for r in rd('dim_source')[1:]}
    ids = {r[1]: r[0] for r in rd('dim_skill')[1:]}
    for f in sorted(src.glob('*.csv')):
        t = f.stem
        if t in ('model_verification', 'model_guard_report', 'fact_daily_snapshot', 'stg_job', 'fact_job_skill'):
            continue
        cols, rows = rd(t)[0], rd(t)[1:]
        if t == 'stg_course' and 'description' in cols:      # the export step drops it now; kept here so an older export still loads
            i = cols.index('description'); cols = cols[:i] + cols[i + 1:]; rows = [r[:i] + r[i + 1:] for r in rows]
        if t == 'gate_results':
            k = cols.index('scope'); cols = cols + ['source']; rows = [r + [r[k] if r[k] in srcs else ''] for r in rows]
        # these files are already the export's shape, so the raw columns the split needs are not expected here
        cols, rows = export_types.normalise(t, cols, rows, already_typed=True)
        if t in ('mart_family_skill_gap', 'mart_country_skill_gap'):
            k = cols.index('skill'); cols = cols[:k] + ['skill_id'] + cols[k:]; rows = [r[:k] + [ids[r[k]]] + r[k:] for r in rows]
            cols = [c for c in cols]
        cols = [RENAME.get(t, {}).get(c, c) for c in cols]
        w = csv.writer(open(dst / 'data' / 'exports' / f'{t}.csv', 'w', newline='', encoding='utf-8')); w.writerow(cols); w.writerows(rows)
    (dst / 'data' / 'exports' / 'stg_job.csv').unlink(missing_ok=True)
    (dst / 'data' / 'history').mkdir(parents=True)
    for f in sorted((ROOT / 'data' / 'history').glob('*.csv')):        # the history tables: skill_daily and one block of rows per run date
        shutil.copy(f, dst / 'data' / 'history' / f.name)


_BASE = []


def base():
    if not _BASE:
        _BASE.append(Path(os.environ['MODEL_GUARD_ROOT']) if os.environ.get('MODEL_GUARD_ROOT') else None)
        if _BASE[0] is None:
            d = Path(tempfile.mkdtemp()); model_form(d); _BASE[0] = d
    return _BASE[0]


def scratch():
    d = Path(tempfile.mkdtemp())
    shutil.copytree(base() / 'data', d / 'data')
    shutil.copytree(ROOT / 'reference', d / 'reference')
    return d


def edit(path, fn):
    rows = list(csv.reader(open(path, newline='', encoding='utf-8')))
    rows = fn(rows)
    csv.writer(open(path, 'w', newline='', encoding='utf-8')).writerows(rows)


def failed(d):
    return [r for r in model_guard.run(d) if r[2] == 'FAIL']


def tfile(d, t):
    """The file the contract says the model loads for this table: the export, or the history file for a history table."""
    return d / json.loads((d / 'reference' / 'model_contract.json').read_text())['tables'][t]['file']


def edit_newest(d, t, fn):
    """Edit the newest stored day of a history table (the guard checks that day), or the first data row of an export."""
    f = tfile(d, t)
    rows = list(csv.reader(open(f, newline='', encoding='utf-8')))
    if 'run_date' in rows[0]:
        newest = max(r[0] for r in rows[1:])
        i = next(j for j, r in enumerate(rows) if j and r[0] == newest)
    else:
        i = 1
    csv.writer(open(f, 'w', newline='', encoding='utf-8')).writerows(fn(rows, i, rows[0]))


def test_clean_exports_pass():
    assert not failed(base()), failed(base())


def test_course_export_carries_exactly_the_declared_columns():
    """description is catalogue text for the site, not a model column: the export form leaves it out, so the type check matches
    the contract instead of flagging an undeclared column (which is what the first run of the guard on real exports did)."""
    h = next(csv.reader(open(base() / 'data/exports/stg_course.csv', newline='', encoding='utf-8')))
    declared = json.loads((ROOT / 'reference/model_contract.json').read_text(encoding='utf-8'))['tables']['stg_course']['columns']
    assert 'description' not in h, h
    assert set(h) == set(declared), sorted(set(h) ^ set(declared))


def test_normalise_drops_the_course_description():
    # the raw columns the split needs are passed, because normalise now refuses a course table without them rather than
    # handing the rows back unchanged
    cols, rows = export_types.normalise('stg_course',
                                       ['course_key', 'title', 'description', 'is_free', 'popularity', 'year_taught',
                                        'source'],
                                       [['c1', 'T', 'long text', '1', '', '', 'mit_ocw']])
    # What this pins is the drop and the split, not a column count. It used to assert cols[:3] == ['course_key', 'title'],
    # which only held while the raw columns the split needs were not passed: 19ecec7 had to pass them (normalise refuses a
    # course table without them) and left the assertion behind, and it then failed the 17 December 2026 run's data tests,
    # the only place this file runs past its first test. Now it states the behaviour the split exists for.
    declared = json.loads((ROOT / 'reference/model_contract.json').read_text(encoding='utf-8'))['tables']['stg_course']['columns']
    assert cols[:2] == ['course_key', 'title'] and 'description' not in cols, cols
    assert 'popularity' not in cols and {'popularity_count', 'popularity_score'} <= set(cols), cols
    assert set(cols) <= set(declared), sorted(set(cols) - set(declared))
    assert rows[0][:3] == ['c1', 'T', '1'], rows


def test_a_course_table_without_its_raw_columns_is_refused():
    """The quiet pass that shipped 70 wrong teaching years: a column the split needs, missing, must raise."""
    try:
        export_types.normalise('stg_course', ['course_key', 'popularity_count', 'year_taught', 'source'],
                               [['c1', '', '2027', 'mitx_online']])
    except ValueError as refused:
        assert 'popularity' in str(refused), refused
        print('ok a course table without its raw columns is refused, not passed through')
        return
    raise AssertionError('a course table missing its raw columns was normalised silently')


def test_duplicate_one_side_key_fails():
    d = scratch()
    edit(d / 'data/exports/dim_skill.csv', lambda r: r + [r[1][:]])      # a second row with an existing skill_id
    f = failed(d)
    assert any('dim_skill.skill_id -> mart_skill_gap.skill_id' in x[1] and 'unique' in x[1] for x in f), f


def test_orphan_and_blank_key_fail():
    d = scratch()
    def f(r, i, h):
        k = h.index('course_key')
        r[i][k] = ''                                                       # blank course_key
        r[i + 1][k] = 'no-such-course'                                     # orphan course_key, same day
        return r
    edit_newest(d, 'fact_course_skill', f)
    got = failed(d)
    assert any('fact_course_skill.course_key' in x[1] for x in got), got


def test_total_off_by_one_fails():
    d = scratch()
    def f(r, i, h):
        r[i][-1] = str(int(r[i][-1]) + 1)
        return r
    edit_newest(d, 'mart_source_region', f)
    assert any(x[0] == 'Job totals' for x in failed(d))


def test_gap_index_tampering_fails():
    d = scratch()
    def f(r, i, h):
        r[i][-1] = '99.99'
        return r
    edit_newest(d, 'mart_skill_gap', f)
    assert any(x[0] == 'Gap index' for x in failed(d))


def test_slicer_with_no_relationship_fails():
    d = scratch()
    p = d / 'reference/model_contract.json'
    c = json.loads(p.read_text())
    c['declared_partial_reach']['dim_work_mode']['not_reached'].pop()      # a declared exception that is no longer true must fail
    p.write_text(json.dumps(c))
    assert any(x[0] == 'Slicers' and 'dim_work_mode' in x[1] for x in failed(d))


def test_type_drift_fails():
    d = scratch()
    def f(r, i, h):
        r[i][-1] = 'many'
        return r
    edit_newest(d, 'mart_skill_gap', f)
    assert any(x[0] == 'Data types' for x in failed(d))


def test_skill_daily_gap_and_orphan_fail():
    d = scratch(); f = d / 'data' / 'history' / 'skill_daily.csv'
    rows = list(csv.reader(open(f, newline='', encoding='utf-8')))
    rows = [r for r in rows if not (r[0] == rows[-1][0] and r[1] == rows[-1][1])]      # one skill missing on the latest day
    csv.writer(open(f, 'w', newline='', encoding='utf-8')).writerows(rows)
    bad = [r[1] for r in failed(d)]
    assert any('every run date lists every skill' in b for b in bad), bad


def _drop_a_course_only_an_older_block_names(d):
    """Remove from dim_course a key an older history block names, no newer block does, and no current snapshot holds.

    The precondition has three halves and today's exports only sometimes hold all three at once: on 23 December 2026 no
    course that had left the catalogue was named by an older block, so this helper asserted and the guard's own two tests
    failed without the guard being wrong. A fixture that depends on which courses the day happens to carry breaks on the
    day it changes, so the key is chosen from the real data where possible and written into an older block where it is
    not - the row it copies is a real row of that block, so nothing but the course key is invented."""
    rd = lambda t: list(csv.reader(open(tfile(d, t), newline='', encoding='utf-8')))
    stg = {r[0] for r in rd('stg_course')[1:]}
    rows = rd('dim_course')
    k = rows[0].index('course_key')
    gone = [r[k] for r in rows[1:] if r[k] not in stg]
    assert gone, 'the fixture holds no course that has left its catalogue'
    fs = rd('fact_course_skill')
    newest = max(r[0] for r in fs[1:])
    older = [r for r in fs[1:] if r[0] != newest]
    older_keys = {r[1] for r in older}
    newest_keys = {r[1] for r in fs[1:] if r[0] == newest}
    pick = next((c for c in gone if c in older_keys and c not in newest_keys), None)
    if pick is None:
        assert older, 'the fixture holds no older block to write into'
        pick = next(c for c in gone if c not in newest_keys)
        row = list(older[0])
        row[1] = pick
        edit(tfile(d, 'fact_course_skill'), lambda rs: rs + [row])
    fs = rd('fact_course_skill')                     # read it back: the synthesised row is in the file, not in the list
    assert pick in {r[1] for r in fs[1:] if r[0] != newest}, pick
    assert pick not in {r[1] for r in fs[1:] if r[0] == newest}, (
        'the key is in the newest block, so the newest-block check would catch it')
    edit(tfile(d, 'dim_course'), lambda rs: [rs[0]] + [r for r in rs[1:] if r[k] != pick])
    return pick


def test_an_orphan_in_an_older_history_block_fails():
    """The relationship check reads every stored day, not the newest block: a course only an older block names must fail."""
    d = scratch(); gone = _drop_a_course_only_an_older_block_names(d)
    got = [x[1] for x in failed(d)]
    assert any('dim_course.course_key -> fact_course_skill.course_key' in g for g in got), (gone, got)


def test_the_course_dimension_is_checked_against_every_stored_day():
    """The course check itself names the gap and how many stored days it read, so a failure is diagnosable from the log."""
    d = scratch(); gone = _drop_a_course_only_an_older_block_names(d)
    got = [x for x in failed(d) if x[1].startswith('every course key named by any stored day')]
    assert got and 'stored day' in got[0][3] and gone in got[0][3], (gone, got)



def test_a_day_index_one_rebuild_behind_is_not_stale():
    """course_day is written by the archive rebuild, which starts when this run finishes. On 19 December 2026 the 06:15
    run died at the stale-history check because the day's own row was not there yet, and a failing run never fires the
    rebuild that writes it: every fresh day would have failed the same way. One day behind is the rebuild still to come;
    two is a rebuild that has stopped. Asserted on the stale list itself, so this test does not depend on which day the
    checkout's exports happen to hold."""
    import datetime as dt

    def stale_detail(d):
        got = [x for x in model_guard.run(d) if 'history is not stale' in x[1]]
        assert got, 'the stale-history check did not run'
        return got[0][3]

    def stale_names(detail):
        """The tables the check names as stale, read from its own `stale: [...]` segment. The pass line also names
        course_day - as the one table it is letting through - so a substring test on the whole detail is wrong, and on 19
        December 2026 that wrong test failed a run whose check had passed."""
        import re
        m = re.search(r"stale: \[(.*?)\]", detail)
        return re.findall(r"'([^']+)'", m.group(1)) if m else []

    def set_last(d, day):
        f = d / 'data' / 'history' / 'course_day.csv'
        rows = list(csv.reader(open(f, newline='', encoding='utf-8')))
        csv.writer(open(f, 'w', newline='', encoding='utf-8')).writerows(
            [rows[0]] + [r for r in rows[1:] if r[0] <= day])

    # the exact line the 19 December run failed on: a pass that names course_day as the one table it lets through
    assert 'course_day' not in stale_names(
        "newest run 2026-12-19; every history table holds it, except ['course_day'], which the rebuild that follows "
        "this run writes"), 'the pass line is read as a failure'
    assert 'course_day' in stale_names("newest run 2026-12-19; stale: ['mart_family_summary', 'course_day']"), \
        'a stale list naming course_day is not read as one'

    d = scratch()
    rows = list(csv.reader(open(d / 'data' / 'exports' / 'pipeline_run.csv', newline='', encoding='utf-8')))
    newest_run = max(r[0] for r in rows[1:])
    day = dt.date.fromisoformat(newest_run)
    set_last(d, (day - dt.timedelta(days=1)).isoformat())
    detail = stale_detail(d)
    assert 'course_day' not in stale_names(detail), detail
    set_last(d, (day - dt.timedelta(days=2)).isoformat())
    detail = stale_detail(d)
    assert 'course_day' in stale_names(detail), detail


if __name__ == '__main__':
    # Every test runs, and every failure is printed, because stopping at the first one hid a real break for a day: on
    # 16 December 2026 the first test here failed on this checkout's stale exports, so nothing ever reached the course
    # test below it, and the break it carried was found by the daily run instead. A test file that stops at its first
    # failure cannot be read for what it did not reach.
    failures = []
    ran = 0
    for n, fn in list(globals().items()):
        if n.startswith('test_'):
            ran += 1
            try:
                fn()
            except Exception as error:
                failures.append(n)
                print(f'FAIL {n}: {type(error).__name__}: {error}'[:600])
            else:
                print('ok', n)
    if failures:
        print(f'{len(failures)} of {ran} failed: {", ".join(failures)}')
        sys.exit(1)
    print(f'{ran} tests passed')
