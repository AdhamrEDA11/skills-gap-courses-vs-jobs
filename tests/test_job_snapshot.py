"""Tests for pipeline/collect/job_snapshot.py: the change log, the as-of query, and the snapshot fallback. No warehouse, no
network, no real postings: every row here is built in a temp dir. Run: python tests/test_job_snapshot.py"""
import sys, csv, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import job_snapshot as js
import duckdb

COLS = ['job_key'] + js.TRACK + ['collected_at', 'expires_at', 'is_active', 'is_duplicate', 'country_method']


def row(key, title='Data Analyst', salary='50000', collected='2026-12-04T01:20:00Z'):
    r = {'job_key': key, 'source': 'fixture', 'source_id': key.split(':')[-1], 'title': title,
         'company': 'Acme', 'posted_at': '2026-11-20', 'seniority': 'mid', 'employment_type_std': 'full_time',
         'work_mode': 'remote', 'region_group': 'Europe', 'country_iso2': 'DE', 'country': 'Germany',
         'role_family': 'Data & AI', 'is_data_job': '1', 'salary_min': salary, 'salary_max': salary,
         'currency': 'EUR', 'salary_period': 'year', 'source_url': 'https://example.invalid/' + key,
         'skill_count': '2', 'skill_ids': '1|2', 'collected_at': collected,
         'expires_at': '2027-01-01', 'is_active': '1', 'is_duplicate': '0', 'country_method': 'named'}
    return r


def write(day, path, skills=True):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader()
        for r in day:
            w.writerow(r)
    if skills:
        sp = Path(str(path).replace('.csv', '_skills.csv'))
        with open(sp, 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['job_key', 'skill_id'])
            for r in day:
                w.writerow([r['job_key'], 1]); w.writerow([r['job_key'], 2])
        return sp
    return None


def day(keys, **kw):
    return [row(k, **kw) for k in keys]


def store(tmp):
    return Path(tempfile.mkdtemp()) / 'store'


def run(src, store_path, date):
    skills = str(src).replace('.csv', '_skills.csv')
    js.write_raw(src, store_path / 'raw' / (date + '.parquet'), date, skills)
    change_path, current_path, conn, stats = js.replay(store_path, quiet=True)
    return change_path, current_path, conn, stats


def test_tracked_columns_exclude_the_fields_that_change_every_run():
    assert 'collected_at' not in js.TRACK and 'expires_at' not in js.TRACK
    assert 'description' not in js.TRACK and 'tags' not in js.TRACK
    assert 'title' in js.TRACK and 'salary_max' in js.TRACK and 'skill_ids' in js.TRACK


def test_first_day_is_all_new():
    s = store(1)
    src = Path(tempfile.mkdtemp()) / 'd1.csv'
    write(day(['a:1', 'a:2', 'a:3']), src)
    _c, _cur, conn, stats = run(src, s, '2026-12-04')
    assert stats[0]['new'] == 3 and stats[0]['changed'] == 0 and stats[0]['unchanged'] == 0, stats


def test_second_day_splits_new_changed_unchanged_gone():
    s = store(1)
    t = Path(tempfile.mkdtemp())
    write(day(['a:1', 'a:2', 'a:3']), t / 'd1.csv')
    # a:1 unchanged, a:2 title edited (changed), a:3 gone, a:4 new. collected_at moves on every row and must not count.
    d2 = day(['a:1', 'a:2', 'a:4'], collected='2026-12-05T01:20:00Z')
    d2[1]['title'] = 'Data Analyst (senior)'
    write(d2, t / 'd2.csv')
    run(t / 'd1.csv', s, '2026-12-04')
    change_path, _cur, conn, stats = run(t / 'd2.csv', s, '2026-12-05')
    last = stats[-1]
    assert (last['new'], last['changed'], last['unchanged'], last['gone']) == (1, 1, 1, 1), last
    # the changed job keeps both versions, the unchanged one keeps one, the gone one is closed on its last day
    q = lambda k: conn.execute(f"select valid_from, valid_to from read_parquet('{change_path}') "
                              f"where job_key='{k}' order by valid_from").fetchall()
    assert q('a:1') == [('2026-12-04', None)], q('a:1')
    assert q('a:2') == [('2026-12-04', '2026-12-04'), ('2026-12-05', None)], q('a:2')
    assert q('a:3') == [('2026-12-04', '2026-12-04')], q('a:3')
    assert q('a:4') == [('2026-12-05', None)], q('a:4')


def test_as_of_returns_the_postings_valid_on_that_date():
    s = store(1)
    t = Path(tempfile.mkdtemp())
    write(day(['a:1', 'a:2', 'a:3']), t / 'd1.csv')
    d2 = day(['a:1', 'a:4'])
    write(d2, t / 'd2.csv')
    run(t / 'd1.csv', s, '2026-12-04')
    change_path, _cur, conn, _st = run(t / 'd2.csv', s, '2026-12-05')
    asof = lambda d: conn.execute(f"select count(*) from read_parquet('{change_path}') "
                                  f"where valid_from <= '{d}' and (valid_to is null or valid_to >= '{d}')").fetchone()[0]
    assert asof('2026-12-04') == 3, asof('2026-12-04')
    assert asof('2026-12-05') == 2, asof('2026-12-05')
    assert asof('2026-11-01') == 0, asof('2026-11-01')


def test_rerunning_a_date_does_not_duplicate_it():
    s = store(1)
    t = Path(tempfile.mkdtemp())
    write(day(['a:1', 'a:2']), t / 'd1.csv')
    write(day(['a:1', 'a:2', 'a:3']), t / 'd2.csv')
    run(t / 'd1.csv', s, '2026-12-04')
    run(t / 'd2.csv', s, '2026-12-05')
    change_path, _cur, conn, stats = run(t / 'd2.csv', s, '2026-12-05')
    rows = conn.execute(f"select count(*) from read_parquet('{change_path}')").fetchone()[0]
    assert rows == 3, rows                       # 2 from the first day + 1 new, not 5
    assert stats[-1]['new'] == 1, stats


def test_nothing_to_read_and_the_sample_flag():
    s = store(1)
    missing = Path(tempfile.mkdtemp()) / 'nope.csv'
    assert js.main.__module__ == 'job_snapshot'   # the CLI below is exercised through subprocess-free calls
    src = Path(tempfile.mkdtemp()) / 'd1.csv'
    write(day(['a:1']), src)
    import subprocess
    base = [sys.executable, str(ROOT / 'pipeline' / 'collect/job_snapshot.py')]
    assert subprocess.run(base + ['--src', str(missing), '--store', str(s)]).returncode == 2
    assert subprocess.run(base + ['--src', str(src), '--store', str(s), '--sample', '1']).returncode == 3
    assert subprocess.run(base + ['--src', str(src), '--store', str(s), '--sample', '1', '--allow-sample']).returncode == 0


def test_snapshot_mode_still_writes_one_file_per_day():
    s = store(1)
    t = Path(tempfile.mkdtemp())
    src = t / 'd1.csv'
    write(day(['a:1', 'a:2']), src)
    rows, size = js.build_snapshot(src, s / '2026-12-04.parquet', '2026-12-04', str(src).replace('.csv', '_skills.csv'))
    assert rows == 2 and size > 0
    con = duckdb.connect()
    cols = [c[0] for c in con.execute(f"describe select * from read_parquet('{s / '2026-12-04.parquet'}')").fetchall()]
    assert 'run_date' in cols and 'collected_at' in cols and 'job_key' in cols


def test_both_store_folders_are_git_ignored():
    """Both writers keep posting-level rows: data/job_store (the change log) and data/job_history (--mode snapshot).
    A snapshot run used to leave a committable folder of postings behind."""
    import subprocess
    for folder in (js.STORE, js.SNAP):
        rel = folder.relative_to(ROOT)
        r = subprocess.run(['git', 'check-ignore', '-q', str(rel / '2026-12-06.parquet')], cwd=ROOT)
        assert r.returncode == 0, f'{rel} is not git-ignored'


if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1; print('ok', k)
    print(n, 'tests passed')
