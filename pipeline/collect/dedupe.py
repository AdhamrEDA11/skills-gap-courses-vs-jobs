"""Duplicate detection for the staging load.

A posting is the same posting when company, title and country match; notebooks/02_clean_load.ipynb builds that key and
keeps the first row in source-priority order. One source can also return the same posting id twice with a changed title
or company. That second row used to start a second dedup_key, and the staging table's primary key (declared with
ignore_dup_key = on) dropped its insert without an error, so the key had no kept row and every later row with that key
became a duplicate pointing at nothing.

sighting() removes that class: a repeated id is the same posting, so the loader keeps the first sighting and drops the
repeat, and a key that only ever appeared on such a repeat belongs to that first sighting as well. Dropping the repeat
before the row is stored also keeps the job_country bridge in step with the rows that exist, which the second run of
4 December caught as 36 bridge rows with no posting. The set of kept keys is unchanged, so no published count moves.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)


def sighting(jsight, alias, job_key, dedup_key):
    """Return (dedup_key, repeated) for one row.

    jsight maps a job_key to the dedup_key of its first sighting. alias maps a key that only ever appeared on a repeat
    to the key of the first sighting it belongs to. Both dicts are carried across the rows of one load.
    """
    first = jsight.get(job_key)
    if first is None:
        key = alias.get(dedup_key, dedup_key)
        jsight[job_key] = key
        return key, False
    if dedup_key != first:
        alias.setdefault(dedup_key, first)
    return first, True
