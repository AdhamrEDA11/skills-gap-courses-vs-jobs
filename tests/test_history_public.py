"""No history file, and nothing the site renders, may carry a course's own fields (a title, a link) for a provider whose
terms do not allow publishing its data. The switch is publish.PROVIDER_PUBLISH, one place for both data/published/ and
data/history. Days before PUBLISH_FROM are disclosed in SOURCES-AND-TERMS.md rather than rewritten.
Run: python tests/test_history_public.py"""
import csv, json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import history_tables, publish

PUBLISH_FROM = '2026-12-08'      # the first run written through the switch; what came before is disclosed, not rewritten
COURSE_FIELDS = {'title', 'source_url'}


def history_files():
    for f in sorted((ROOT / 'data' / 'history').glob('*.csv')):
        with open(f, newline='', encoding='utf-8') as fh:
            yield f, next(csv.reader(fh), [])


def test_no_history_file_carries_a_content_column():
    bad = [(f.name, c) for f, head in history_files() for c in head if c in publish.CONTENT_COLS]
    assert not bad, f'history files carrying a content column: {bad}'


def test_rows_written_after_the_switch_are_only_from_providers_on_it():
    allowed = {s for s, on in publish.PROVIDER_PUBLISH.items() if on}
    problems = []
    for f, head in history_files():
        if 'course_key' not in head or not (COURSE_FIELDS & set(head)):
            continue
        with open(f, newline='', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                if (r.get('run_date') or '') < PUBLISH_FROM:
                    continue
                src = (r.get('course_key') or '').split(':')[0]
                if src not in allowed:
                    problems.append((f.name, r.get('run_date'), src))
    assert not problems, f'rows from a provider that may not be published: {problems[:5]}'


def test_the_switch_drops_a_provider_that_is_off_and_refuses_one_with_no_decision():
    head = ['run_date', 'course_key', 'title', 'source_url']
    body = [['2026-12-08', 'ms_learn:x', 't', 'u'], ['2026-12-08', 'mit_ocw:y', 't', 'u'],
            ['2026-12-08', 'newcat:q', 't', 'u']]
    kept, dropped, refused = history_tables.course_rows(head, body)
    assert kept == [body[1]], kept
    assert dropped == {'ms_learn': 1}, dropped
    assert refused == ['newcat'], refused


def test_appending_a_day_writes_no_row_from_a_provider_off_the_switch():
    ex, dest = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    (ex / 'fact_family_path.csv').write_text(
        'run_date,role_family,step,course_key,title,provider,level,level_raw,hours,new_skills,covered_after,required,'
        'source_url\n'
        '2026-12-08,f,1,ms_learn:x,MS title,Microsoft Learn (module),Beginner,beginner,1,a,1,2,'
        'https://learn.microsoft.com/en-us/training/modules/x\n'
        '2026-12-08,f,2,mit_ocw:y,MIT title,MIT OpenCourseWare,Beginner,beginner,1,a,2,2,https://ocw.mit.edu/y\n',
        encoding='utf-8')
    history_tables.append_tables(run='2026-12-08', exports=ex, dest=dest, tables=['fact_family_path'])
    text = (dest / 'fact_family_path.csv').read_text(encoding='utf-8')
    assert 'learn.microsoft.com' not in text and 'ms_learn' not in text, text
    assert 'mit_ocw:y' in text, text


def test_the_site_queries_keep_the_switch_filter():
    """The two pages that list course rows for a skill and for a path: losing the filter there would put Microsoft Learn
    titles and links back on the public site without touching any data file."""
    nb = json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))
    src = '\n'.join(''.join(c['source']) for c in nb['cells'])
    assert "c.course_key like 'mit_%'" in src, 'the course list on page 5 lost its source filter'
    assert "from fact_family_path where role_family=? and course_key like 'mit_%'" in src, \
        'the coverage path on page 6 lost its source filter'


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
