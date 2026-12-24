"""Required fields per source, checked before the cleaning notebook maps a record.

A source that renames or drops a field used to raise KeyError in notebook 02 and stop the whole day. Now each record is
checked first: a record missing a required field is skipped and counted; a source whose records are mostly missing a field
(or whose list of records has gone) is reported as schema drift with the field names, the other sources carry on, and the
run records the source as 'schema drift: <fields>' in pipeline_run (so run_quality is 'degraded' and the gates name it).
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from collections import Counter

# source -> list of (container key or None for a bare list, required fields). remoteok's first list element is a legal notice.
SPEC = {
    'himalayas': [('jobs', ('guid', 'title'))],
    'arbeitnow': [('data', ('slug', 'title', 'url'))],
    'jobicy': [('jobs', ('id', 'jobTitle', 'url'))],
    'remotive': [('jobs', ('id', 'title', 'url'))],
    'remoteok': [(None, ('id', 'position', 'url'))],
    'greenhouse': [('jobs', ('id', 'title', 'absolute_url'))],
    'lever': [(None, ('id', 'text', 'hostedUrl'))],
    'ashby': [('jobs', ('id', 'title'))],
    'mit_ocw': [('results', ('id', 'title'))],
    'mitx_online': [('results', ('id', 'title'))],
    'ms_learn': [(k, ('uid', 'title')) for k in ('modules', 'learningPaths', 'courses', 'certifications')],
}
# Optional blocks a parser reads when the source supplies them. Not required: a board that omits the block is not
# drift, so these never reach drift(). Declared here so the parser and the contract move together:
# tests/test_ats_metadata.py fails if the greenhouse cell stops reading the block or this list loses it.
OPTIONAL = {'greenhouse': ('metadata',)}

MAX_MISSING = 0.05      # more than 5% of a source's records missing a field is drift, not a stray bad record
MIN_RECORDS = 20


def new_stats():
    return {}


def _bad(r, fields):
    return not isinstance(r, dict) or [f for f in fields if r.get(f) in (None, '')]


def screen(src, page, stats=None):
    """Return the page with records that lack a required field removed. Counts into stats[src] when given."""
    spec = SPEC.get(src)
    if not spec:
        return page
    st = stats.setdefault(src, {'seen': 0, 'dropped': 0, 'missing': Counter(), 'no_container': 0}) if stats is not None else None
    for key, fields in spec:
        if key is None:
            if not isinstance(page, list):
                if st: st['no_container'] += 1
                return [] if src != 'remoteok' else [None]
            recs = page[1:] if src == 'remoteok' else page
            keep = []
            for r in recs:
                m = _bad(r, fields)
                if st is not None:
                    st['seen'] += 1
                    if m:
                        st['dropped'] += 1; st['missing'].update(m if isinstance(m, list) else ['<not an object>'])
                if not m: keep.append(r)
            return ([page[0]] if src == 'remoteok' and page else [None]) + keep if src == 'remoteok' else keep
        if not isinstance(page, dict) or not isinstance(page.get(key), list):
            if isinstance(page, dict) and key in page and not page[key]:
                continue
            if st: st['no_container'] += 1
            if isinstance(page, dict): page[key] = []
            continue
        keep = []
        for r in page[key]:
            m = _bad(r, fields)
            if st is not None:
                st['seen'] += 1
                if m:
                    st['dropped'] += 1; st['missing'].update(m if isinstance(m, list) else ['<not an object>'])
            if not m: keep.append(r)
        page[key] = keep
    return page


def drift(stats, min_records=MIN_RECORDS, ratio=MAX_MISSING):
    """{source: 'field names'} for sources whose records are mostly missing a field, or whose record list has gone."""
    out = {}
    for src, st in stats.items():
        bad = [f for f, n in st['missing'].items() if st['seen'] >= min_records and n / st['seen'] > ratio]
        if st['no_container'] and st['seen'] == 0:
            bad.append('record list missing')
        if bad:
            out[src] = ' / '.join(sorted(bad))
    return out
