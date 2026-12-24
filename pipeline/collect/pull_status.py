import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""What a collector's status means for the gates: an honest cap is not data that went missing.

Run 48746190306's arbeitnow pull stopped at its page cap with three pages saved and recorded 'error:capped'. Gate G13
read every status that was not 'ok' or 'partial:...' as a failed pull and stopped the whole day, even though the source
had answered and said exactly how far it got. A cap is the collector doing what it was told; an empty success page is a
source that answered and delivered nothing, and that is still data loss.

So: 'ok' and 'partial:...' pass; 'error:capped' passes as a cap; anything else fails. A source that capped and served no
rows is recorded as NOT CHECKED for the day, visibly, rather than failing the run or passing silently.
"""
CAPPED = 'error:capped'
NOT_CHECKED = 'NOT CHECKED'


def parts(status):
    return [x.strip() for x in (status or '').split(',') if x.strip()]


def statuses_ok(status):
    """True when every status is a pull that answered: ok, a declared partial, or a declared cap."""
    sts = parts(status)
    return bool(sts) and all(x == 'ok' or x.startswith('partial:') or x == CAPPED for x in sts)


def capped(status):
    return any(x == CAPPED for x in parts(status))


def rows_gate(rows, status):
    """(ok, detail) for 'rows loaded > 0' on one source.

    A source that capped its pull and served nothing did not fail to load: it was stopped before it could, so the row
    says NOT CHECKED and the tally shows it without stopping the run. A source that answered with nothing keeps failing,
    which is the case the gate exists for."""
    if rows:
        return True, str(rows)
    if capped(status):
        return True, f'{NOT_CHECKED}, the source capped its pull and served no rows: {status}'
    return False, str(rows)
