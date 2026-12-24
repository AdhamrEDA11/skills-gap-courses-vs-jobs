"""
The optional metadata block some ATS boards attach to a posting.

Greenhouse returns a `metadata` list with every posting, and the boards that fill it state things the posting's own
fields do not carry: the employment type ('Employment Type', 'Time Type'), the work mode ('Location Type': On-Site,
Remote), and a place string ('Job Posting Location') such as "Bengaluru, India". The block is optional and only some
boards fill it, so a posting from a board that does not is 'unknown', not an error.

Nothing read the block before 7 Dec 2026, so greenhouse postings were 'unknown' for employment type even where the
employer had stated one. These values are not new rules: they go through the closed-set rules in
pipeline/collect/normalise.py like any other source string ('Full time', 'Regular', 'Permanent' and 'Indefinite' land on
full_time, 'Intern' on internship, 'Contract' on contract).

The block is optional, so a board that stops sending it is not drift: schema_contract.OPTIONAL records that the
greenhouse parser reads it, and tests/test_ats_metadata.py fails if the parser and this module drift apart.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
EMPLOYMENT_KEYS = ('Employment Type', 'Time Type')
WORK_MODE_KEYS = ('Location Type',)
PLACE_KEYS = ('Job Posting Location',)


def values(meta):
    """{name: value} from a metadata list: a repeated name keeps its first non-empty value, a list value is joined."""
    out = {}
    for m in meta or []:
        if not isinstance(m, dict):
            continue
        name = str(m.get('name') or '').strip()
        v = m.get('value')
        if isinstance(v, list):
            v = ', '.join(str(x).strip() for x in v if str(x).strip())
        v = '' if v is None else str(v).strip()
        if name and v and name not in out:
            out[name] = v
    return out


def _first(meta, keys):
    got = values(meta)
    for k in keys:
        if got.get(k):
            return got[k]
    return None


def employment(meta):
    """The source's own employment string ('Full-time', 'Regular', 'Intern'), or None."""
    return _first(meta, EMPLOYMENT_KEYS)


def work_mode(meta):
    """The source's own work mode ('On-Site', 'Remote'), or None."""
    return _first(meta, WORK_MODE_KEYS)


def place(meta):
    """A place string to fall back on when the posting carries no location of its own, or None."""
    return _first(meta, PLACE_KEYS)
