"""The optional metadata block some ATS boards attach to a posting.

Greenhouse returns a `metadata` list with every posting, and the boards that fill it state things the posting's own
fields do not carry: 'Employment Type' on 1,113 postings and 'Time Type' on 575 give the employment type, 'Location
Type' gives the work mode (On-Site 582, Remote 18), and 'Job Posting Location' gives a place string such as
"Bengaluru, India". Measured on the 67 curated boards on 7 Dec 2026; 12 of them fill the block.

Nothing read the block before 7 Dec 2026, so all 9,495 greenhouse postings were 'unknown' for employment type even
where the employer had stated one. These values are not new rules: they go through the closed-set rules in
pipeline/normalise.py like any other source string ('Full time', 'Regular', 'Permanent' and 'Indefinite' land on
full_time, 'Intern' on internship, 'Contract' on contract).

The block is optional, so a board that stops sending it is not drift: schema_contract.OPTIONAL records that the
greenhouse parser reads it, and tests/test_ats_metadata.py fails if the parser and this module drift apart.
"""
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
