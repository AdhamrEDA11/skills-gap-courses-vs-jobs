"""Retry with capped backoff for throttled (HTTP 429) sources: checks on the code in notebooks/01_collect.ipynb.

Run: python tests/test_collect_retry.py   (no warehouse, no network: urllib.request.urlopen and time.sleep are faked)

The notebook's own setup and helper cells are executed in a scratch directory against a fake source, so the retry logic
tested here is the code the daily run executes.
"""
import json, os, sys, shutil, tempfile, time, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / 'notebooks' / '01_collect.ipynb'

_waits = []
_real_sleep = time.sleep


class _Resp:
    def __init__(self, payload):
        self._b = json.dumps(payload).encode()

    def read(self):
        return self._b


class Fake:
    """urlopen stand-in. plan: {url: [('429', retry_after or None) | ('403', None) | ('200', payload), ...]}

    A key ending in '*' matches every URL with that prefix, for collectors that build their own URLs.
    """
    def __init__(self, plan):
        self.plan = {k: list(v) for k, v in plan.items()}
        self.calls = []

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.calls.append(url)
        steps = self.plan.get(url)
        if steps is None:
            for k in self.plan:
                if k.endswith('*') and url.startswith(k[:-1]):
                    steps = self.plan[k]
                    break
        assert steps, 'unexpected request: %s' % url
        kind, val = steps.pop(0)
        if kind == 'timeout':
            raise urllib.error.URLError(TimeoutError('secret transit detail'))
        if kind != '200':
            hdrs = {'Retry-After': str(val)} if val is not None else {}
            raise urllib.error.HTTPError(url, int(kind), 'throttled' if kind == '429' else 'forbidden', hdrs, None)
        return _Resp(val)


def load_collect(tmp, fake, extra=()):
    """Executes the setup and helper cells of 01_collect.ipynb in tmp with the network faked. Returns the namespace.

    extra: markers of further notebook cells to execute, e.g. 'def arb(' for the job-board collectors.
    """
    import nbformat
    nb = nbformat.read(NB, as_version=4)
    code = [''.join(c['source']) for c in nb.cells if c['cell_type'] == 'code']
    setup = next(s for s in code if 'import sqlite3' in s)
    helpers = next(s for s in code if 'def polite_get' in s)
    (tmp / 'data').mkdir(exist_ok=True)
    (tmp / 'sql' / 'schema').mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / 'sql' / 'schema' / '00_raw.sql', tmp / 'sql' / 'schema' / '00_raw.sql')
    # the real layout, because the notebook puts the six pipeline folders on sys.path: a copy at pipeline/ alone would
    # let this test pass on a tree where the notebook cannot import the module at all (25 December 2026)
    (tmp / 'pipeline' / 'collect').mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / 'pipeline' / 'collect' / 'source_coverage.py', tmp / 'pipeline' / 'collect' / 'source_coverage.py')
    shutil.copy(ROOT / 'pipeline' / 'collect' / 'freecodecamp.py', tmp / 'pipeline' / 'collect' / 'freecodecamp.py')
    cwd = os.getcwd()
    ns = {}
    os.chdir(tmp)
    try:
        exec(setup, ns)
        exec(helpers, ns)
        for marker in extra:
            exec(next(s for s in code if marker in s), ns)
    finally:
        os.chdir(cwd)
    ns['urllib'].request.urlopen = fake
    return ns


def fresh(fake, extra=()):
    """A clean notebook namespace in a scratch root, with the run-wide retry budget reset."""
    _waits.clear()
    time.sleep = lambda s: _waits.append(s)
    tmp = Path(tempfile.mkdtemp(prefix='collect-retry-'))
    ns = load_collect(tmp, fake, extra)
    ns['SPENT']['run'] = 0.0
    return ns, tmp


def status_of(ns, src):
    return ns['db'].execute('select status, requests, records, note from pull_log where source=? order by id desc', (src,)).fetchone()


def added(ns):
    return ns['SPENT']['source']


# ---- a short throttle no longer ends the pull ----
def test_429_then_200_finishes_the_pull():
    url = 'https://fake.test/feed?page=1'
    fake = Fake({url: [('429', None), ('200', {'jobs': [{'id': 1}, {'id': 2}]})]})
    ns, _ = fresh(fake)

    def pull():
        d = ns['get'](url)
        ns['save']('fake', 'p1', url, d)
        return 1, len(d['jobs']), 'one page'

    ns['run']('fake_source', pull)
    st, req, rec, note = status_of(ns, 'fake_source')
    assert st == 'ok', st                                  # the pull completed: no partial status
    assert req == 1 and rec == 2, (req, rec)
    assert len(fake.calls) == 2, fake.calls                # the throttled try and the retry
    assert _waits[-1] == ns['RETRY_BASE'], _waits           # first backoff is the base wait
    assert added(ns) == ns['RETRY_BASE'], added(ns)
    assert 'stopped' not in note and '1 retries after HTTP 429 added 10s' in note, note


def test_retry_after_header_is_honoured_and_capped():
    u1, u2 = 'https://fake.test/ra', 'https://fake.test/ra-big'
    fake = Fake({u1: [('429', 7), ('200', {'jobs': []})], u2: [('429', 999), ('200', {'jobs': []})]})
    ns, _ = fresh(fake)
    ns['run']('ra', lambda: (1, 0, '') if ns['get'](u1) is not None else (0, 0, ''))
    assert _waits[-1] == 7, _waits                          # the source's own Retry-After wins
    ns['run']('ra2', lambda: (1, 0, '') if ns['get'](u2) is not None else (0, 0, ''))
    assert _waits[-1] == ns['RETRY_WAIT_CAP'], _waits        # a long Retry-After is capped


# ---- an always-throttled source still stops, with the same status and notice ----
def test_always_429_stops_partial_429():
    url = 'https://fake.test/blocked?page=1'
    fake = Fake({url: [('429', None)] * 10})
    ns, _ = fresh(fake)

    def pull():
        for p in range(1, 60):
            try:
                ns['get']('https://fake.test/blocked?page=%d' % p)
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    return 0, 0, 'stopped on HTTP %d' % e.code
                raise
        return 59, 0, 'all pages'

    ns['run']('blocked_source', pull)
    st, req, rec, note = status_of(ns, 'blocked_source')
    assert st == 'partial:429', st                          # exactly the status the notice reads
    assert note.startswith('stopped on HTTP 429'), note      # the pull notice still applies
    assert len(fake.calls) == ns['RETRY_ATTEMPTS'], fake.calls   # attempts are capped
    assert ns['SPENT']['retries'] == ns['RETRY_ATTEMPTS'] - 1, ns['SPENT']
    assert added(ns) <= ns['RETRY_SOURCE_CAP'], added(ns)
    assert added(ns) == 10 + 20 + 40, added(ns)              # 10, then 20, then 40: doubling, no further try


def test_attempt_cap_is_the_number_of_tries():
    url = 'https://fake.test/cap'
    fake = Fake({url: [('429', None)] * 10})
    ns, _ = fresh(fake)
    try:
        ns['get'](url)
    except urllib.error.HTTPError as e:
        assert e.code == 429
    else:
        raise AssertionError('a throttled request must raise once the attempts are used')
    assert len(fake.calls) == ns['RETRY_ATTEMPTS'] == 4, (len(fake.calls), ns['RETRY_ATTEMPTS'])


# ---- the time cap, not the attempt cap, ends a long throttled pull ----
def test_source_time_cap_bounds_the_added_wait():
    pages = ['https://fake.test/slow?page=%d' % p for p in range(1, 41)]
    plan = {u: [('429', None), ('200', {'jobs': []})] for u in pages}
    fake = Fake(plan)
    ns, _ = fresh(fake)

    def pull():
        done = 0
        for u in pages:
            try:
                ns['save']('slow_source', 'p%d' % done, u, ns['get'](u))
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    return done, 0, 'stopped on HTTP %d' % e.code
                raise
            done += 1
        return done, 0, 'all pages'

    ns['run']('slow_source', pull)
    st, req, rec, note = status_of(ns, 'slow_source')
    assert added(ns) <= ns['RETRY_SOURCE_CAP'], added(ns)          # never more than the source allowance
    assert st == 'partial:429' and note.startswith('stopped on HTTP 429'), (st, note)
    assert 0 < req < len(pages), req                                 # it stopped partway, as a capped pull does
    assert ns['db'].execute('select count(*) from raw where source=?', ('slow_source',)).fetchone()[0] == req


def test_run_time_cap_bounds_the_whole_run():
    ns, _ = fresh(Fake({}))
    spent = []
    for i in range(6):                                              # more sources than the run allowance can cover
        pages = ['https://fake.test/r%d?page=%d' % (i, p) for p in range(1, 41)]
        ns['urllib'].request.urlopen = Fake({u: [('429', None), ('200', {'jobs': []})] for u in pages})

        def pull(pages=pages):
            for u in pages:
                try:
                    ns['get'](u)
                except urllib.error.HTTPError as e:
                    if e.code in (403, 429):
                        return 0, 0, 'stopped on HTTP %d' % e.code
                    raise
            return len(pages), 0, 'all pages'

        ns['run']('run_cap_%d' % i, pull)
        spent.append(ns['SPENT']['run'])
    assert max(spent) <= ns['RETRY_RUN_CAP'], spent                  # the run as a whole never exceeds its allowance
    assert spent[0] <= ns['RETRY_SOURCE_CAP'] and spent[-1] > spent[0], spent
    st = ns['db'].execute('select status from pull_log where source=?', ('run_cap_5',)).fetchone()[0]
    assert st == 'partial:429', st


# ---- a refusal is not a throttle ----
def test_403_is_not_retried():
    url = 'https://fake.test/forbidden'
    fake = Fake({url: [('403', None), ('200', {'jobs': []})]})
    ns, _ = fresh(fake)

    def pull():
        try:
            ns['get'](url)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                return 0, 0, 'stopped on HTTP %d' % e.code
            raise
        return 1, 0, 'ok'

    ns['run']('refused_source', pull)
    st, req, rec, note = status_of(ns, 'refused_source')
    assert st == 'partial:403', st
    assert len(fake.calls) == 1 and ns['SPENT']['retries'] == 0, (fake.calls, ns['SPENT'])
    assert added(ns) == 0


# ---- the real collectors keep their behaviour: a short throttle is survived, a long one still stops ----
def test_arbeitnow_collector_carries_on_after_a_short_throttle():
    base = 'https://www.arbeitnow.com/api/job-board-api?page='
    plan = {base + '1': [('200', {'data': [{'slug': 'a'}]})],
            base + '2': [('429', None), ('200', {'data': [{'slug': 'b'}]})],
            base + '3': [('200', {'data': [{'slug': 'c'}]})],
            base + '4': [('200', {'data': []})]}
    fake = Fake(plan)
    ns, _ = fresh(fake, extra=('def arb(',))
    ns['run']('arbeitnow', ns['arb'])
    st, req, rec, note = status_of(ns, 'arbeitnow')
    assert st == 'ok', (st, note)                        # the throttle cleared: the day is whole, not partial
    assert (req, rec) == (4, 3), (req, rec)              # every page after the throttle was fetched
    assert '1 retries after HTTP 429 added 10s' in note, note


def test_himalayas_collector_still_stops_when_the_throttle_persists():
    fake = Fake({'https://himalayas.app/jobs/api/search?*': [('429', None)] * 50})
    ns, _ = fresh(fake, extra=('def himm(',))
    ns['run']('himalayas_queries', ns['himm'])
    st, req, rec, note = status_of(ns, 'himalayas_queries')
    assert st == 'partial:429', (st, note)                # the same status the notice reads
    assert note.startswith('stopped on HTTP 429'), note
    assert len(fake.calls) == ns['RETRY_ATTEMPTS'], fake.calls
    assert added(ns) <= ns['RETRY_SOURCE_CAP'], added(ns)


# ---- the notice the site shows still reads the status the retry path produces ----
def test_pull_notice_still_applies():
    for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
        _p = str(ROOT / 'pipeline' / _d)
        if _p not in sys.path:
            sys.path.insert(0, _p)
    import notices
    html = notices.pull_notice([('himalayas', 'partial:429')], {'himalayas': 'Himalayas'})
    assert 'Partial pull in the latest run' in html and 'Himalayas' in html and '429' in html
    assert notices.pull_notice([('himalayas', 'ok')], {'himalayas': 'Himalayas'}) == ''


# ---- the caps are the ones the run can afford ----
def test_caps_fit_inside_the_job_timeout():
    ns, _ = fresh(Fake({}))
    assert ns['RETRY_ATTEMPTS'] >= 2 and ns['RETRY_BASE'] > 0
    assert ns['RETRY_WAIT_CAP'] <= ns['RETRY_SOURCE_CAP']
    assert ns['RETRY_SOURCE_CAP'] * 13 >= ns['RETRY_RUN_CAP']       # the run cap is the binding one across sources
    assert ns['RETRY_RUN_CAP'] <= 900                               # 15 minutes, well inside the 150-minute job


# ---- api.github.com: the token goes there and nowhere else, and a rate limit says so in one look ----
class FakeRateLimited(Fake):
    """403 carrying x-ratelimit-remaining: 0, the way api.github.com answers once the hour is spent."""

    def __call__(self, req, timeout=None):
        self.calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 403, 'rate limit exceeded', {'x-ratelimit-remaining': '0'}, None)


def fcc_fixture(authenticated=True):
    """Pin a small two-format catalogue with the same Git file identities as the API."""
    import base64
    import hashlib
    api = 'https://api.github.com/repos/freeCodeCamp/freeCodeCamp'
    rev = 'a' * 40
    root = api + '/contents/curriculum/structure/'
    ref = '?ref=' + rev
    entries = []
    plan = {api + '/git/ref/heads/main': [('200', {'object': {'sha': rev}})],
            root + 'superblocks' + ref: [('200', entries)]}

    def file(name, payload):
        path = 'curriculum/structure/' + name
        body = json.dumps(payload).encode()
        sha = hashlib.sha1(f'blob {len(body)}\0'.encode() + body, usedforsecurity=False).hexdigest()
        if name.startswith('superblocks/'):
            entries.append({'type': 'file', 'name': name.split('/')[-1], 'sha': sha})
        if authenticated:
            url = root + name + ref
            response = dict(sha=sha, path=path, size=len(body), encoding='base64',
                            content=base64.encodebytes(body).decode())
        else:
            url = f'https://raw.githubusercontent.com/freeCodeCamp/freeCodeCamp/{rev}/{path}'
            response = payload
        plan[url] = [('200', response)]
        return url

    file('curriculum.json', {'superblocks': ['a', 'b']})
    file('superblocks/a.json', {'blocks': ['x', 'y']})
    last = file('superblocks/b.json', {'chapters': [{'modules': [{'blocks': ['z']}]}]})
    return plan, last, entries


def fcc_run(plan, authenticated=True):
    fake = Fake(plan)
    ns, _ = fresh(fake, extra=('def fcc(',))
    ns['GH_TOKEN'] = 'fixture' if authenticated else ''
    ns['run']('freecodecamp', ns['fcc'])
    return ns, fake


def test_fcc_retries_one_transient_file_and_commits_a_whole_revision():
    for auth in (True, False):
        plan, last, entries = fcc_fixture(auth)
        plan[last][:0] = [('502', None), ('timeout', None)]
        ns, fake = fcc_run(plan, auth)
        assert status_of(ns, 'freecodecamp')[:3] == ('ok', 5, 2)
        assert fake.calls.count(last) == 3 and added(ns) == 30
        pages = dict(ns['db'].execute("select page_key, body from raw where source='freecodecamp'"))
        assert set(pages) == {'curriculum', 'sb_a.json', 'sb_b.json'}
        assert 'chapters' in json.loads(pages['sb_b.json'])
        assert ns['COVERAGE'][-1]['coverage'] == 'full'


def test_fcc_incomplete_corrupt_or_refused_pull_is_never_staged():
    for reason in ('missing', 'duplicate', 'changed', 'truncated', '403', '429', '503'):
        plan, last, entries = fcc_fixture()
        if reason == 'missing':
            entries.pop()
        elif reason == 'duplicate':
            entries.append(entries[0])
        elif reason == 'changed':
            entries[1]['sha'] = '0' * 40
        elif reason == 'truncated':
            plan[last][0][1]['content'] = ''
        else:
            plan[last] = [(reason, None)] * 6
        ns, fake = fcc_run(plan)
        assert status_of(ns, 'freecodecamp')[0] == 'error', reason
        assert ns['db'].execute("select count(*) from raw where source='freecodecamp'").fetchone()[0] == 0
        assert ns['COVERAGE'][-1]['coverage'] == 'partial'
        if reason in ('403', '429'):
            assert fake.calls.count(last) == 1
        if reason == '503':
            assert fake.calls.count(last) == ns['RETRY_ATTEMPTS'] and added(ns) == 70


def test_token_is_sent_only_to_the_github_api():
    ns, _ = fresh(Fake({}))
    ns['GH_TOKEN'] = 'ghp_SECRETVALUE'
    assert ns['_headers']('https://api.github.com/repos/a/b/contents/c').get('Authorization') == 'Bearer ghp_SECRETVALUE'
    for url in ('https://raw.githubusercontent.com/a/b/main/x.json', 'https://api.learn.mit.edu/api/v1/learning_resources/',
                'https://himalayas.app/jobs/api/search', 'https://www.arbeitnow.com/api/job-board-api'):
        assert 'Authorization' not in ns['_headers'](url), url


def test_the_token_is_never_printed():
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ns, _ = fresh(Fake({}))
        ns['GH_TOKEN'] = 'ghp_SECRETVALUE'
        ns['_headers']('https://api.github.com/x')
        ns['run']('token_source', lambda: (0, 0, 'nothing'))
    assert 'ghp_SECRETVALUE' not in buf.getvalue(), buf.getvalue()


def test_no_token_says_it_is_on_the_unauthenticated_limit():
    import contextlib, io
    saved = os.environ.pop('GITHUB_TOKEN', None)
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ns, _ = fresh(Fake({}))
    finally:
        if saved is not None:
            os.environ['GITHUB_TOKEN'] = saved
    assert 'unauthenticated limit' in buf.getvalue(), buf.getvalue()
    assert 'Authorization' not in ns['_headers']('https://api.github.com/x')


def test_github_rate_limit_gets_its_own_status_and_names_the_cause():
    url = 'https://api.github.com/repos/freeCodeCamp/freeCodeCamp/contents/curriculum/structure/superblocks'
    ns, _ = fresh(FakeRateLimited({}))
    ns['GH_TOKEN'] = 'ghp_SECRETVALUE'
    ns['run']('freecodecamp', lambda: (1, 0, ns['get'](url, 0)))
    st, req, rec, note = status_of(ns, 'freecodecamp')
    assert st == 'error:github-ratelimit', st
    assert 'rate limit' in note and '1,000' in note, note
    assert 'ghp_SECRETVALUE' not in note, note


def test_github_403_without_the_rate_limit_header_is_not_called_a_rate_limit():
    url = 'https://api.github.com/repos/x/contents/y'
    ns, _ = fresh(Fake({url: [('403', None)]}))
    ns['run']('gh_refused', lambda: (1, 0, ns['get'](url, 0)))
    st, req, rec, note = status_of(ns, 'gh_refused')
    assert st == 'error', st
    assert 'not a rate limit' in note, note



# ---- a board is read to its end; a pull that hits the page bound fails instead of passing as whole ----
def test_arbeitnow_reads_the_board_to_its_end():
    page = lambda k: ('200', {'data': [{'slug': 'j%d' % i} for i in range(k)]})
    fake = Fake({'https://www.arbeitnow.com/api/job-board-api*': [page(3), page(3), ('200', {'data': []})]})
    ns, _ = fresh(fake, extra=('def arb(',))
    ns['run']('arbeitnow', ns['arb'])
    st, req, rec, note = status_of(ns, 'arbeitnow')
    assert st == 'ok', st
    assert req == 3 and rec == 6, (req, rec)          # the empty page is a request, not a row
    assert 'paged to the end of the board' in note, note


def test_a_pull_that_hits_the_page_bound_fails():
    fake = Fake({'https://www.arbeitnow.com/api/job-board-api*': [('200', {'data': [{'slug': 'j'}]})] * 10})
    ns, _ = fresh(fake, extra=('def arb(',))
    ns['PAGE_CAP'] = 3
    ns['run']('arbeitnow', ns['arb'])
    st, req, rec, note = status_of(ns, 'arbeitnow')
    assert st == 'error:capped', st                   # a short sample never passes as a whole one
    assert req == 3, req                              # the pages it did save are counted, not hidden
    assert 'Capped' in note and 'still more pages after 3' in note, note
    assert ns['db'].execute('select count(*) from raw where source=?', ('arbeitnow',)).fetchone()[0] == 3


def test_jobicy_follows_the_cursor_to_the_end():
    def page(cur, more):
        return ('200', {'jobs': [{'id': i} for i in range(50)], 'hasMore': more, 'nextCursor': cur})
    fake = Fake({'https://jobicy.com/api/v2/remote-jobs*': [page('c2', True), page('c3', True), page(None, False)]})
    ns, _ = fresh(fake, extra=('def jobi(',))
    ns['run']('jobicy', ns['jobi'])
    st, req, rec, note = status_of(ns, 'jobicy')
    assert st == 'ok', st
    assert req == 3 and rec == 150, (req, rec)        # 10 pages of 50 was the cap this replaces
    assert 'cursor paged to the end' in note, note


def test_mit_transient_http_and_timeout_recover_with_existing_budget():
    url='https://api.learn.mit.edu/api/v1/learning_resources/?secret=never-print'
    fake=Fake({url:[('502',None),('timeout',None),('200',{'results':[]})]})
    ns,_=fresh(fake)
    assert ns['get'](url)=={'results':[]}
    assert len(fake.calls)==3 and _waits[-2:]==[10,20]
    assert ns['_safe_failure'](urllib.error.URLError('hidden detail'))=='URLError (transport)'


def test_mit_persistent_error_is_sanitized_and_records_failed_source():
    url='https://api.learn.mit.edu/api/v1/learning_resources/?token=secret-value'
    fake=Fake({url:[('502',None)]*4})
    ns,tmp=fresh(fake)
    saved={k:os.environ.get(k) for k in ('GITHUB_STEP_SUMMARY','GITHUB_OUTPUT')}
    try:
        for k in saved:os.environ[k]=str(tmp/k)
        ns['run']('mit_ocw',lambda:ns['get'](url))
        assert len(fake.calls)==4 and status_of(ns,'mit_ocw')[0]=='error'
        summary=(tmp/'GITHUB_STEP_SUMMARY').read_text()
        assert 'mit_ocw failed: HTTP 502' in summary and 'secret-value' not in summary
        assert (tmp/'GITHUB_OUTPUT').read_text()=='failed_sources=mit_ocw\n'
    finally:
        for k,v in saved.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v


def test_collector_coverage_names_match_daily_sources():
    import ast
    import csv
    import nbformat
    from unittest.mock import patch

    def cell(path, marker):
        nb = nbformat.read(ROOT / 'notebooks' / path, as_version=4)
        return next(c.source for c in nb.cells if c.cell_type == 'code' and marker in c.source)

    # Use the staging source names and the exact collector dispatch/finalize cell. Inject fixture pulls, not coverage rows.
    # The register moved out of the notebook into pipeline/collect/source_register.py when the course cleaning was lifted, so
    # this reads it there: one list, and the coverage names are held to the same one the run inserts into dim_source.
    staging = ast.parse((ROOT / 'pipeline' / 'collect/source_register.py').read_text(encoding='utf-8'))
    src = ast.literal_eval(next(n.value for n in staging.body if isinstance(n, ast.Assign)
                               and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'SOURCES'))
    orchestration = cell('01_collect.ipynb', 'COLLECTORS={')
    names = ast.parse(orchestration).body[0].value.values
    ns, tmp = fresh(Fake({}))
    ns['REPORTED'].update(himalayas_feed=100, himalayas_queries=3)
    for entry in names:
        alias = entry.elts[1].id
        ns[alias] = lambda: (1, 2, 'fixture')
    path = tmp / 'data' / 'history' / 'source_coverage.csv'
    module = ns['SCOV']
    append = module.append
    with patch.object(module, 'append', lambda rows: append(rows, path)), patch.dict(os.environ, SOURCES=''):
        exec(orchestration, ns)
    with path.open(newline='') as f:
        written = list(csv.DictReader(f))
    expected = {row[0] for row in src}
    actual = {r['source'] for r in written}
    assert actual == expected and len(written) == len(expected), (expected - actual, actual - expected)
    him = next(r for r in written if r['source'] == 'himalayas')
    assert (him['reported_total'], him['records_read'], him['coverage'], him['share']) == ('100', '4', 'sampled', '0.04'), him
    assert status_of(ns, 'himalayas_feed')[1:3] == (1, 2)
    assert status_of(ns, 'himalayas_queries')[1:3] == (1, 2)
    query_only = module.combine_himalayas([dict(run_date='2026-12-13', source='himalayas_queries',
                                                reported_total=3, records_read=2, note='fixture')])[0]
    assert query_only['reported_total'] is None and query_only['coverage'] == 'unknown', query_only


if __name__ == '__main__':
    try:
        for k, v in list(globals().items()):
            if k.startswith('test_'):
                v()
                print('ok', k)
    finally:
        time.sleep = _real_sleep
