"""Tests for pipeline/warehouse/schema_contract.py and its use in notebook 02 and 04. No warehouse needed. Run: python tests/test_schema_contract.py"""
import re
import sys, json, sqlite3, re, datetime, html
from html.parser import HTMLParser
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import schema_contract as SC
import gate_tally as gt      # notebook 04 imports it as gt in its setup cell; the slice this file runs needs it in scope


def cell(nb, needle):
    for c in json.load(open(ROOT / 'notebooks' / nb))['cells']:
        s = ''.join(c['source'])
        if c['cell_type'] == 'code' and needle in s:
            return s
    raise AssertionError(needle)


def test_missing_field_skips_the_record_not_the_run():
    st = {}
    page = SC.screen('himalayas', {'jobs': [{'guid': 'a', 'title': 'x'}, {'title': 'no guid'}]}, st)
    assert [r['guid'] for r in page['jobs']] == ['a'] and st['himalayas']['dropped'] == 1


def test_renamed_field_is_named_as_drift():
    st = {}
    for _ in range(3):
        SC.screen('jobicy', {'jobs': [{'id': i, 'jobTitle': 't', 'link': 'u'} for i in range(10)]}, st)   # 'url' renamed to 'link'
    assert SC.drift(st) == {'jobicy': 'url'}


def test_one_bad_record_in_many_is_not_drift():
    st = {}
    SC.screen('remotive', {'jobs': [{'id': i, 'title': 't', 'url': 'u'} for i in range(99)] + [{'id': 100}]}, st)
    assert SC.drift(st) == {}


def test_record_list_gone_is_drift_but_an_empty_last_page_is_not():
    st = {}
    SC.screen('arbeitnow', {'results': [1]}, st)
    assert SC.drift(st) == {'arbeitnow': 'record list missing'}
    st = {}
    SC.screen('arbeitnow', {'data': []}, st)
    assert SC.drift(st) == {}


def test_remoteok_keeps_its_legal_notice_and_lever_is_a_bare_list():
    out = SC.screen('remoteok', [{'legal': 'x'}, {'id': 1, 'position': 'p', 'url': 'u'}, {'id': 2}])
    assert len(out) == 2 and out[0] == {'legal': 'x'}
    assert SC.screen('lever', [{'id': '1', 'text': 't', 'hostedUrl': 'u'}, {'id': '2'}]) == [{'id': '1', 'text': 't', 'hostedUrl': 'u'}]


def test_notebook_02_reader_screens_every_page():
    """Run notebook 02's real L() on a scratch raw store with a drifted page."""
    class T(HTMLParser): pass
    raw = sqlite3.connect(':memory:'); raw.execute('create table raw(source,page_key,run_date,body)')
    raw.execute('insert into raw values(?,?,?,?)', ('himalayas', 'p1', '2026-12-10', json.dumps({'jobs': [{'guid': 'a', 'title': 't'}, {'title': 'x'}]})))
    raw.execute('insert into raw values(?,?,?,?)', ('himalayas', 'p0', '2026-12-09', json.dumps({'jobs': [{'guid': 'old', 'title': 't'}]})))
    g = dict(RUN='2026-12-10', raw=raw, json=json, SC=SC, STATS={}, re=re, datetime=datetime, html=html, HTMLParser=HTMLParser, __import__=__import__)
    src = cell('02_clean_load.ipynb', 'def L(src):')
    exec(src.split('def iso')[0].split('def L(src):')[1].join(['def L(src):', '']), g)
    pages = list(g['L']('himalayas'))
    assert len(pages) == 1, 'notebook read a page from a different run date'
    assert [r['guid'] for r in pages[0]['jobs']] == ['a'] and g['STATS']['himalayas']['dropped'] == 1


def test_every_json_load_of_raw_in_notebook_02_goes_through_screen():
    s = cell('02_clean_load.ipynb', "addj('greenhouse'")
    for src in ('remotive', 'greenhouse', 'lever', 'ashby'):
        i = s.index(f"where source='{src}'"); j = s.index('json.loads(b)', i)
        k = s[:j].rfind('SC.screen(')          # the nearest screen call before this load, whatever the spacing
        assert k > i, src
        assert re.sub(r'\s+', '', s[k:j]).startswith(f"SC.screen('{src}',"), src


def test_gate_exempts_only_a_drifted_source():
    s = cell('04_quality_gates.ipynb', 'def gate(g,scope,ok,det=')
    assert "status like 'schema drift:%'" in s and 'scope in DRIFT' in s
    g = {}; inserted = []
    class W:
        def execute(self, q, a=()):
            if q.startswith('insert'): inserted.append(a)
            return [('jobicy',)]
    g.update(w=W(), RUN='2026-12-04', SRC_IDS={'jobicy', 'remotive'}, gt=gt)
    lines = s.split('\n'); i = next(k for k, l in enumerate(lines) if l.startswith('DRIFT='))
    j = next(k for k, l in enumerate(lines) if 'insert into gate_results' in l)
    exec('\n'.join(lines[i:j + 1]), g)
    g['gate']('G1', 'jobicy', False, 'x'); g['gate']('G1', 'remotive', False, 'y'); g['gate']('G1', 'jobicy', True, 'ran')
    # an EXEMPT row is a gate that did not run: it says so in the detail and it is not stored as a pass, which is how
    # the site counts it (gate_tally.tally counts EXEMPT and NOT CHECKED as not checked, neither passed nor failed)
    assert inserted[0][3] == 0 and inserted[0][4].startswith('EXEMPT'), inserted[0]
    # a gate that ran and failed on a source that is not drifted is a failure
    assert inserted[1][3] == 0 and not inserted[1][4].startswith('EXEMPT'), inserted[1]
    # a gate that ran and passed is the only row stored as a pass
    assert inserted[2][3] == 1, inserted[2]


def test_notebook_02_scopes_every_raw_body_query_to_the_run():
    cells=json.loads((ROOT/'notebooks'/'02_clean_load.ipynb').read_text())['cells']
    reads=[line for c in cells if c['cell_type']=='code' for line in c['source']
           if 'raw.execute(' in line and 'from raw where' in line]
    assert len(reads)>=2 and all('run_date=?' in line and re.search(r'\bRUN,?\)',line) for line in reads), reads


if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1; print('ok', k)
    print(n, 'tests passed')
