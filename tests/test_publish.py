"""Tests for pipeline/warehouse/publish.py: the folder holds the table allowlist and nothing else, every column of every published
table is either published or excluded with a reason, no content column or content-shaped cell can reach a published file or
a history file the manifest points at, and no row from a provider that may not be published can get through.
No network, no warehouse. Run: python tests/test_publish.py"""
import csv, json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import publish

MIT = {'source': 'mit_ocw', 'provider': 'MIT OpenCourseWare'}
MITX = {'source': 'mitx_online', 'provider': 'MITx Online'}
MS = {'source': 'ms_learn', 'provider': 'Microsoft Learn (module)'}
FCC = {'source': 'freecodecamp', 'provider': 'freeCodeCamp'}


def dictionary():
    """{table: [column]} as reference/column_descriptions.csv documents the warehouse."""
    cols = {}
    with open(ROOT / 'reference' / 'column_descriptions.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            cols.setdefault(r['table'], []).append(r['column'])
    return cols


def course_row(src, key, **over):
    r = {c: '' for c in publish.COLUMNS['stg_course']}
    r.update({'course_key': key, 'source': src['source'], 'provider': src['provider'], 'title': f'Course {key}',
              'level': 'Beginner', 'duration_hours': '3.0', 'is_free': '1', 'certificate': 'Certificate',
              'last_modified': '2026-11-01', 'source_url': f'https://example.org/{key}'})
    r.update(over)
    return r


def fake_exports():
    """A full day's exports: every published table, plus posting-level tables that must never be copied."""
    d = Path(tempfile.mkdtemp())
    for name in publish.PUBLISHED:
        if name in publish.DERIVED or name in ('dim_course', 'stg_course'):
            continue
        head = list(publish.COLUMNS[name])
        with open(d / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(head)
            w.writerow([f'{c}1' for c in head])
            w.writerow([f'{c}2' for c in head])
    sc_head = list(publish.COLUMNS['stg_course']) + ['instructors', 'topics']
    sc_rows = [course_row(MIT, 'mit-1'), course_row(MIT, 'mit-2'), course_row(MITX, 'mitx-1'),
               course_row(MS, 'ms-1'), course_row(MS, 'ms-2'), course_row(FCC, 'fcc-1')]
    with open(d / 'stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, sc_head, lineterminator='\n')
        w.writeheader()
        for r in sc_rows:
            w.writerow({k: r.get(k, '') for k in sc_head})
    dc_head = list(publish.COLUMNS['dim_course'])
    with open(d / 'dim_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, dc_head, lineterminator='\n')
        w.writeheader()
        for r in sc_rows:
            w.writerow({k: r.get(k, '') for k in dc_head})
    with open(d / 'fact_course_skill.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['course_key', 'skill_id'])
        for key in ('mit-1', 'mit-2', 'mitx-1', 'ms-1', 'ms-2', 'fcc-1'):
            w.writerow([key, '7'])
            w.writerow([key, '9'])
    for name, text in (('stg_job.csv', 'job_key,title,description\n1,x,y\n'),
                       ('fact_job_skill.csv', 'job_key,skill_id\n1,2\n'),
                       ('job_country.csv', 'job_key,country_iso2\n1,EG\n')):
        (d / name).write_text(text, encoding='utf-8')
    return d


def fake_root(with_history=True):
    """A repository root holding data/history for the manifest to point at."""
    root = Path(tempfile.mkdtemp())
    (root / 'data' / 'history').mkdir(parents=True)
    if with_history:
        for rel in publish.HISTORY_PUBLISHED.values():
            head = 'run_date,gate,scope,passed' if rel.endswith('gate_results.csv') else 'run_date,course_key,skill_id'
            (root / rel).write_text(head + '\n2026-12-07,a,b,1\n', encoding='utf-8')
    return root


def built():
    ex, root = fake_exports(), fake_root()
    out = root / 'data' / 'published'
    tables, problems = publish.build(exports=ex, out=out, run='2026-12-07', root=root)
    return tables, problems, out, root, ex


def test_the_lists_agree_with_each_other():
    assert not (set(publish.PUBLISHED) & set(publish.NOT_PUBLISHED)), 'a table is published and refused'
    assert not (set(publish.PUBLISHED) & set(publish.HISTORY_PUBLISHED)), 'a table is published and pointed at'
    assert set(publish.COLUMNS) == set(publish.PUBLISHED), \
        f'column lists and published list disagree: {sorted(set(publish.COLUMNS) ^ set(publish.PUBLISHED))}'
    assert set(publish.DERIVED) <= set(publish.PUBLISHED), 'a derived table is not on the published list'
    assert set(publish.PER_COURSE) <= set(publish.PUBLISHED), 'a per-course table is not on the published list'
    assert len(set(publish.PUBLISHED)) == len(publish.PUBLISHED), 'a table is listed twice'


def test_every_name_is_a_real_table():
    cols = dictionary()
    unknown = [n for n in (*publish.PUBLISHED, *publish.NOT_PUBLISHED, *publish.HISTORY_PUBLISHED)
               if n not in cols and n not in publish.DERIVED and n not in publish.HISTORY_ONLY]
    assert not unknown, f'names that are not tables: {unknown}'


def test_every_documented_column_is_published_or_excluded_with_a_reason():
    cols = dictionary()
    for name in publish.PUBLISHED:
        if name in publish.DERIVED:
            continue
        allowed, excluded = set(publish.COLUMNS[name]), set(publish.EXCLUDED_COLS.get(name, {}))
        assert not (allowed & excluded), f'{name}: {sorted(allowed & excluded)} is both published and excluded'
        assert not (allowed | excluded) - set(cols.get(name, [])), \
            f'{name}: {sorted((allowed | excluded) - set(cols[name]))} are not columns of the table'
        assert not set(cols.get(name, [])) - allowed - excluded, \
            f'{name}: {sorted(set(cols[name]) - allowed - excluded)} is neither published nor excluded with a reason'
        for c, why in publish.EXCLUDED_COLS.get(name, {}).items():
            assert why and len(why) > 20, f'{name}.{c}: the exclusion has no reason'


def test_no_content_column_is_on_an_allowlist():
    leaked = {n: sorted(set(publish.COLUMNS[n]) & publish.CONTENT_COLS) for n in publish.PUBLISHED}
    leaked = {k: v for k, v in leaked.items() if v}
    assert not leaked, f'content columns on a published table: {leaked}'


def test_the_switch_fails_closed_and_keeps_ms_learn_off():
    assert publish.PROVIDER_PUBLISH.get('ms_learn') is False, 'MS Learn may not publish per-course rows'
    assert publish.PROVIDER_PUBLISH.get('freecodecamp') is False, 'freeCodeCamp is off by decision'
    assert publish.PROVIDER_PUBLISH.get('mit_ocw') is True and publish.PROVIDER_PUBLISH.get('mitx_online') is True


def test_build_publishes_the_allowlist_without_ms_learn_rows():
    tables, problems, out, root, ex = built()
    assert not problems, problems
    assert {p.stem for p in out.glob('*.csv')} == set(publish.PUBLISHED), \
        sorted({p.stem for p in out.glob('*.csv')} ^ set(publish.PUBLISHED))
    assert not (out / 'stg_job.csv').exists(), 'a posting-level table was copied'
    sc = list(csv.DictReader(open(out / 'stg_course.csv', newline='', encoding='utf-8')))
    assert {r['source'] for r in sc} == {'mit_ocw', 'mitx_online'}, {r['source'] for r in sc}
    assert len(sc) == 3, len(sc)
    assert 'instructors' not in sc[0] and 'topics' not in sc[0], 'an excluded column reached the published file'
    dc = list(csv.DictReader(open(out / 'dim_course.csv', newline='', encoding='utf-8')))
    assert {r['source'] for r in dc} == {'mit_ocw', 'mitx_online', 'ms_learn', 'freecodecamp'}, \
        'the dimension must hold every course key or the facts that name one orphan'
    off = [r for r in dc if r['source'] in ('ms_learn', 'freecodecamp')]
    assert off, 'the fixture carries no off-switch course, so this proves nothing'
    assert all(r['metadata_published'] == '0' for r in off), 'an off-switch row is flagged as published'
    assert all(not r['title'] and not r['source_url'] and not r['level'] for r in off), \
        'an off-switch row carries attributes'
    assert all(r['metadata_published'] == '1' for r in dc if r['source'] in ('mit_ocw', 'mitx_online')), \
        'a publishable row is not flagged'
    prov = list(csv.DictReader(open(out / 'mart_course_provider.csv', newline='', encoding='utf-8')))
    assert {r['source'] for r in prov} == {'mit_ocw', 'mitx_online', 'ms_learn', 'freecodecamp'}, \
        'the aggregates must cover every source, including the one whose rows may not be published'
    psk = list(csv.DictReader(open(out / 'mart_course_provider_skill.csv', newline='', encoding='utf-8')))
    assert len(psk) == 8, len(psk)          # 4 providers x 2 skills
    m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    assert set(m) == {'run_date', 'generated_at', 'tables', 'history'}, sorted(m)
    assert m['run_date'] == '2026-12-07' and set(m['tables']) == set(publish.PUBLISHED)
    assert set(m['tables']['dim_skill']) == {'rows', 'sha256'}, sorted(m['tables']['dim_skill'])
    assert set(m['history']) == set(publish.HISTORY_PUBLISHED), 'the manifest must point at every history file'
    assert m['history']['gate_results']['path'] == 'data/history/gate_results.csv'
    assert publish.check(out, root=root, run='2026-12-07') == [], publish.check(out, root=root, run='2026-12-07')


def test_a_source_with_no_publish_decision_refuses_the_table():
    ex, root = fake_exports(), fake_root()
    rows = list(csv.DictReader(open(ex / 'stg_course.csv', newline='', encoding='utf-8')))
    head = list(rows[0])
    rows.append(dict(rows[0], course_key='new-1', source='some_new_catalogue'))
    with open(ex / 'stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, head, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    tables, problems = publish.build(exports=ex, out=root / 'data' / 'published', run='2026-12-07', root=root)
    assert problems and 'some_new_catalogue' in problems[0], problems
    assert not (root / 'data' / 'published').exists(), 'a refused build wrote the folder anyway'


def test_a_cell_that_is_content_rather_than_a_label_is_refused():
    assert publish.bad_cell('title', 'x' * (publish.MAX_CELL + 1)), 'a cell over the limit passed'
    assert publish.bad_cell('title', 'Data science <b>for</b> everyone'), 'HTML passed'
    assert publish.bad_cell('title', 'This course introduces the main ideas of the field and how they are applied.'), \
        'prose passed'
    assert publish.bad_cell('title', 'A course about data. It covers the basics. It ends with a project and a review of '
                                      'what was learned.'), 'prose passed'
    # real catalogue titles carry subtitles and abbreviations, and must not be refused as prose
    assert publish.bad_cell('title', 'Gendering U.S. Immigration Policy: Sociopolitical, Theological and Feminist '
                                     'Perspectives') is None, 'a real title with abbreviations was refused'
    assert publish.bad_cell('title', 'Studies in Poetry: 20th Century Irish Poetry: The Shadow of W. B. Yeats') is None
    assert publish.bad_cell('title', 'Where Are We Stuck with Fossil Fuels, Why, and What Can We Do About It?') is None, \
        'a title that asks a question was refused'
    assert publish.bad_cell('source_url', 'https://example.org/' + 'a' * 120) is None, 'a long URL was refused'
    assert publish.bad_cell('title', 'Introduction to Computer Science and Programming in Python') is None, \
        'a long but real title was refused'
    ex, root = fake_exports(), fake_root()
    rows = list(csv.DictReader(open(ex / 'stg_course.csv', newline='', encoding='utf-8')))
    rows[0]['title'] = 'A' * 260
    with open(ex / 'stg_course.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    tables, problems = publish.build(exports=ex, out=root / 'data' / 'published', run='2026-12-07', root=root)
    assert problems and 'title' in problems[0], problems


def test_a_history_file_with_content_in_it_fails_the_check():
    tables, problems, out, root, ex = built()
    assert publish.check(out, root=root, run='2026-12-07') == [], publish.check(out, root=root, run='2026-12-07')
    p = root / publish.HISTORY_PUBLISHED['gate_results']
    p.write_text('run_date,gate,description\n2026-12-07,g1,the catalogue wrote this about the course\n', encoding='utf-8')
    problems = publish.check(out, root=root, run='2026-12-07')
    assert any('gate_results' in x for x in problems), problems


def test_check_catches_a_stray_file_an_edited_file_and_a_foreign_row():
    tables, problems, out, root, ex = built()
    (out / 'stg_job.csv').write_text('job_key\n1\n', encoding='utf-8')
    assert any('stg_job.csv' in p for p in publish.check(out, root=root, run='2026-12-07')), publish.check(out, root=root, run='2026-12-07')
    (out / 'stg_job.csv').unlink()
    (out / 'dim_skill.csv').write_text('skill_id,skill\n1,a\n2,b\n3,c\n', encoding='utf-8')
    assert any('dim_skill.csv' in p for p in publish.check(out, root=root, run='2026-12-07')), publish.check(out, root=root, run='2026-12-07')


def test_a_manifest_from_another_day_cannot_pass_the_check():
    """Power BI reads manifest.json, so a manifest that names a different day than the folder it sits in is worse than no
    manifest: every other check compares it with the files beside it, and a whole folder from an older run agrees with
    itself. This is the check that a stale folder cannot pass as this run's."""
    tables, problems, out, root, ex = built()
    assert publish.check(out, root=root, run='2026-12-07') == [], publish.check(out, root=root, run='2026-12-07')
    problems = publish.check(out, root=root, run='2026-12-11')
    assert any('2026-12-07' in p and '2026-12-11' in p for p in problems), problems


def test_a_hand_written_manifest_cannot_cover_a_missing_table():
    """A manifest is a claim about the whole set. One written by hand to match a folder someone deleted a table from
    agrees with everything that is left, so the allowlist has to be checked against the folder, not only the folder
    against the manifest."""
    tables, problems, out, root, ex = built()
    assert publish.check(out, root=root, run='2026-12-07') == [], publish.check(out, root=root, run='2026-12-07')
    gone = 'dim_work_mode'
    (out / f'{gone}.csv').unlink()
    m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    del m['tables'][gone]
    (out / 'manifest.json').write_text(json.dumps(m, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    problems = publish.check(out, root=root, run='2026-12-07')
    assert any(gone in p and 'missing' in p for p in problems), problems


def test_a_hand_written_manifest_with_a_fabricated_hash_cannot_pass():
    tables, problems, out, root, ex = built()
    m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    m['tables']['dim_skill']['sha256'] = '0' * 64
    m['tables']['dim_skill']['rows'] = 1
    (out / 'manifest.json').write_text(json.dumps(m, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    problems = publish.check(out, root=root, run='2026-12-07')
    assert any('dim_skill.csv does not match the sha256' in p for p in problems), problems
    assert any('dim_skill.csv holds' in p for p in problems), problems


def test_a_table_dropped_from_the_list_is_removed_by_the_next_build():
    tables, problems, out, root, ex = built()
    keep = publish.PUBLISHED
    publish.PUBLISHED = tuple(n for n in keep if n != 'dim_source_region')
    old_root = publish.ROOT
    publish.ROOT = root
    try:
        publish.build(exports=ex, out=out, run='2026-12-08')
        assert not (out / 'dim_source_region.csv').exists(), 'a dropped table stayed in the published folder'
        assert publish.check(out, root=root, run='2026-12-08') == [], publish.check(out, root=root, run='2026-12-08')
    finally:
        publish.PUBLISHED = keep
        publish.ROOT = old_root


def test_the_folder_this_run_builds_matches_its_manifest():
    """The folder and its manifest are one product of one run, so the pair is checked together, built from this run's
    exports and the history files this run wrote. Reading the committed data/published instead was circular: it is written
    by the publish step, which only runs once these tests pass, so on 2026-12-08 every run from 11:53 on failed here on a
    folder one code change behind, while the day's data was fine."""
    out, problems = publish.built_now(root=ROOT)
    if out is None:
        print('  (no data/exports in this tree: no folder was built, so there is nothing to check)')
        return
    assert not problems, problems
    assert publish.check(out, root=ROOT) == [], publish.check(out, root=ROOT)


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
