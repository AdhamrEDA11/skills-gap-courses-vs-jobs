"""An honest cap is not data that went missing, and an empty success page still is.

Run 48746190306 recorded arbeitnow as 'error:capped' after three pages and gate G13 stopped the day, because every
status that was not 'ok' or 'partial:...' counted as a failed pull. The source had answered and said how far it got.

This proves the rule the gates now read: ok and a declared partial pass, a declared cap passes, a source that capped
with nothing served is recorded NOT CHECKED rather than failing the run, and a source that answered with an empty page
still fails the row gate, which is the case the gate exists for.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import pull_status as PS


# G13: which statuses count as a pull that answered
assert PS.statuses_ok('ok')
assert PS.statuses_ok('ok,ok')                      # a source that collects two kinds
assert PS.statuses_ok('partial: capped at 3 pages')
assert PS.statuses_ok('error:capped'), 'a declared cap is a pull that answered'
assert PS.statuses_ok('ok,error:capped')
assert not PS.statuses_ok('error'), 'a 502 did not answer'
assert not PS.statuses_ok('error:github-ratelimit')
assert not PS.statuses_ok(''), 'no status at all is not a pass'

# G1: rows loaded, with the cap recorded rather than hidden
assert PS.rows_gate(3, 'error:capped') == (True, '3')
ok, det = PS.rows_gate(0, 'error:capped')
assert ok and det.startswith('NOT CHECKED'), (ok, det)
assert det.startswith('NOT CHECKED') and 'capped' in det

# the case the gate exists for: a source that answered and served nothing
assert PS.rows_gate(0, 'ok') == (False, '0')
assert PS.rows_gate(0, '') == (False, '0')

print('ok: a capped pull passes and is recorded as not checked when it served nothing, an empty success page still fails')
