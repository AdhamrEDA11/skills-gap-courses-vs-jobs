"""Tests for pipeline/publish.py: the folder holds the table allowlist and nothing else, every column of every published
table is either published or excluded with a reason, and no content column can reach it. No network, no warehouse.
Run: python tests/test_publish.py"""
import csv, json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import publish


def dictionary():
    """{table: [column]} as reference/column_descriptions.csv documents the warehouse."""
    cols = {}
    with open(ROOT / 'reference' / 'column_descriptions.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            cols.setdefault(r['table'], []).append(r['column'])
    return cols


def fake_exports(extra=None):
    """Every published table as a CSV whose header is its full documented shape, excluded columns included."""
    d = Path(tempfile.mkdtemp())
    for name in publish.PUBLISHED:
        head = list(publish.COLUMNS[name]) + list(publish.EXCLUDED_COLS.get(name, {}))
        rows = [head, [f'{c}1' for c in head], [f'{c}2' for c in head]]
        with open(d / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
            csv.writer(f, lineterminator='\n').writerows(rows)
    for name, text in (extra or {}).items():
        (d / name).write_text(text, encoding='utf-8')
    return d


def test_the_list_never_holds_a_table_it_refuses():
    both = set(publish.PUBLISHED) & set(publish.NOT_PUBLISHED)
    assert not both, f'published and refused at once: {sorted(both)}'
    assert len(set(publish.PUBLISHED)) == len(publish.PUBLISHED), 'a table is listed twice'
    assert set(publish.COLUMNS) == set(publish.PUBLISHED), \
        f'column lists and published list disagree: {sorted(set(publish.COLUMNS) ^ set(publish.PUBLISHED))}'


def test_every_name_is_a_real_table():
    cols = dictionary()
    unknown = [n for n in (*publish.PUBLISHED, *publish.NOT_PUBLISHED) if n not in cols]
    assert not unknown, f'names that are not tables: {unknown}'


def test_every_documented_column_is_published_or_excluded_with_a_reason():
    cols = dictionary()
    for name in publish.PUBLISHED:
        allowed, excluded = set(publish.COLUMNS[name]), set(publish.EXCLUDED_COLS.get(name, {}))
        assert not (allowed & excluded), f'{name}: {sorted(allowed & excluded)} is both published and excluded'
        assert not (allowed | excluded) - set(cols.get(name, [])), \
            f'{name}: {sorted((allowed | excluded) - set(cols[name]))} are not columns of the table'
        undecided = set(cols.get(name, [])) - allowed - excluded
        assert not undecided, f'{name}: {sorted(undecided)} is neither published nor excluded with a reason'
        for c, why in publish.EXCLUDED_COLS.get(name, {}).items():
            assert why and len(why) > 20, f'{name}.{c}: the exclusion has no reason'


def test_no_content_column_is_on_any_allowlist():
    leaked = {n: sorted(set(publish.COLUMNS[n]) & publish.CONTENT_COLS) for n in publish.PUBLISHED}
    leaked = {k: v for k, v in leaked.items() if v}
    assert not leaked, f'content columns on a published table: {leaked}'
    assert not (set(publish.PUBLISHED) & set(publish.NOT_PUBLISHED)), 'a table is published and refused'


def test_build_publishes_the_allowlist_and_drops_the_excluded_columns():
    ex = fake_exports({'stg_job.csv': 'job_key,title,description\n1,x,y\n', 'job_country.csv': 'job_key\n1\n'})
    out = Path(tempfile.mkdtemp()) / 'published'
    tables, problems = publish.build(exports=ex, out=out, run='2026-12-07')
    assert not problems, problems
    assert {p.stem for p in out.glob('*.csv')} == set(publish.PUBLISHED), \
        sorted({p.stem for p in out.glob('*.csv')} ^ set(publish.PUBLISHED))
    assert not (out / 'stg_job.csv').exists(), 'a posting-level table was copied'
    assert not (out / 'job_country.csv').exists(), 'a posting-level table was copied'
    head = publish.header(out / 'stg_course.csv')
    assert set(head) == set(publish.COLUMNS['stg_course']), sorted(set(head) ^ set(publish.COLUMNS['stg_course']))
    for c in ('description', 'instructors', 'topics'):
        assert c not in head, f'{c} reached the published course table'
    m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    assert set(m) == {'run_date', 'generated_at', 'tables'}, sorted(m)
    assert m['run_date'] == '2026-12-07' and set(m['tables']) == set(publish.PUBLISHED)
    assert set(m['tables']['dim_skill']) == {'rows', 'sha256'}, sorted(m['tables']['dim_skill'])
    assert m['tables']['dim_skill']['rows'] == 2 and len(m['tables']['dim_skill']['sha256']) == 64
    assert publish.check(out) == [], publish.check(out)


def test_a_column_nobody_decided_about_stops_that_table():
    ex = fake_exports()
    with open(ex / 'mart_skill_gap.csv', 'a', encoding='utf-8') as f:
        pass
    head = publish.header(ex / 'mart_skill_gap.csv') + ['brand_new_column']
    with open(ex / 'mart_skill_gap.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f, lineterminator='\n').writerow(head)
        csv.writer(f, lineterminator='\n').writerow(['x'] * len(head))
    out = Path(tempfile.mkdtemp()) / 'published'
    tables, problems = publish.build(exports=ex, out=out, run='2026-12-07')
    assert problems and 'brand_new_column' in problems[0], problems
    assert not out.exists(), 'a refused build wrote the folder anyway'


def test_a_missing_table_leaves_the_last_complete_day_dated_as_it_was():
    ex = fake_exports()
    out = Path(tempfile.mkdtemp()) / 'published'
    publish.build(exports=ex, out=out, run='2026-12-06')
    (ex / 'dim_skill.csv').unlink()
    tables, problems = publish.build(exports=ex, out=out, run='2026-12-07')
    assert problems and 'dim_skill' in problems[0], problems
    m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    assert m['run_date'] == '2026-12-06', m['run_date']


def test_check_catches_a_stray_file_an_edited_file_and_a_content_column():
    ex = fake_exports()
    out = Path(tempfile.mkdtemp()) / 'published'
    publish.build(exports=ex, out=out, run='2026-12-07')
    (out / 'stg_job.csv').write_text('job_key\n1\n', encoding='utf-8')
    assert any('stg_job.csv' in p for p in publish.check(out)), publish.check(out)
    (out / 'stg_job.csv').unlink()
    (out / 'dim_skill.csv').write_text('skill_id,skill\n1,a\n2,b\n3,c\n', encoding='utf-8')
    assert any('dim_skill.csv' in p for p in publish.check(out)), publish.check(out)


def test_a_table_dropped_from_the_list_is_removed_by_the_next_build():
    ex = fake_exports()
    out = Path(tempfile.mkdtemp()) / 'published'
    publish.build(exports=ex, out=out, run='2026-12-07')
    keep = publish.PUBLISHED
    publish.PUBLISHED = tuple(n for n in keep if n != 'mart_source_country')
    try:
        publish.build(exports=ex, out=out, run='2026-12-08')
        assert not (out / 'mart_source_country.csv').exists(), 'a dropped table stayed in the published folder'
        assert publish.check(out) == [], publish.check(out)
    finally:
        publish.PUBLISHED = keep


def test_the_committed_folder_matches_its_manifest():
    out = ROOT / 'data' / 'published'
    if not out.exists():
        print('  (no data/published yet: the first run writes it)')
        return
    assert publish.check(out) == [], publish.check(out)


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok  ', name)
            except AssertionError as e:
                fails += 1
                print('FAIL', name, e)
    print(f'{fails} failed')
    sys.exit(1 if fails else 0)
