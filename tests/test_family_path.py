"""The coverage path must keep the coverage it was rebuilt to reach (notebooks/05_marts.ipynb cell 11).

The builder used to take a step only when its course brought two uncovered target skills. Greedy took the largest gain
first, which left only single-skill gains behind and then refused them, so the table covered 45 of 162 required skills in
19 steps while 714 eligible courses sat unused. Relaxing the stop rule to one skill covers 109 of 162 in 83 steps and
leaves none unused, and the exact search under the same rule adds nothing but two rows' saving (reference/path_rules.md).

This pins that: the rule in the cell, the coverage the rule reaches from the committed inputs, and the fact that no
family falls short of what the rules allow. A change that quietly drops coverage fails here.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from path_integrity import check, validate
import os

cell = ''.join(json.loads((ROOT / 'notebooks/05_marts.ipynb').read_text())['cells'][11]['source'])
flat=''.join(cell.split())
assert 'len(cs[best]-cov)<1' in flat, 'the path builder must accept a one-skill gain'
# the ordering the replay has to match: a 4-place decimal comparison at the 8% cutoff, and an ordinal skill-name
# tie-break (BIN2), not the server's default case-insensitive collation and not the numeric skill id
assert 'cast(demand_shareasdecimal(9,4))>=0.08' in flat, 'the target cutoff is not the stored 4-place share'
assert 'orderbycast(demand_shareasdecimal(9,4))desc,skillCOLLATELatin1_General_100_BIN2' in flat, \
    'the target order is not demand then ordinal skill name' 
base=[dict(role_family='Test',step=1,covered_after=1,required=3),
      dict(role_family='Test',step=2,covered_after=2,required=3)]
assert not validate(base,{'Test':{'1':2,'2':None}})
assert any('invalid covered_after' in e for e in validate([dict(base[0],covered_after=4),base[1]],{'Test':{'1':2,'2':None}}))
assert any('missing referenced step' in e for e in validate(base,{'Test':{'1':3,'2':None}}))
assert any('cycle' in e for e in validate(base,{'Test':{'1':2,'2':1}}))
assert any('absent from manifest' in e for e in validate(base,{'Test':{'1':None}}))
assert any('absent from export' in e for e in validate(base[:1],{'Test':{'1':2,'2':None}}))
if os.environ.get('GITHUB_ACTIONS')=='true' or (ROOT/'data/exports/family_path_plan.json').exists():
    faults=check(ROOT)
    assert not faults, '\n'.join(faults)
print('ok: coverage overflow, missing steps, orphan IDs, and cycles are rejected')


# page 6 must never print a sum over courses that state no duration as if it were 0.0 h, or a total over a partial set
import json as _json
_nb6 = ''.join(''.join(c['source']) for c in _json.load(open(ROOT / 'notebooks' / '06_site_and_docs.ipynb'))['cells'])
_flat = ''.join(_nb6.split())
assert 'Durationunavailable' in _flat, 'page 6 lost its "Duration unavailable" state'
assert 'or0forsinsteps' not in _flat and 'or0forxinsteps' not in _flat, 'page 6 sums missing durations as zero again'
assert 'noCollectedcourse'.lower() not in _flat.lower().replace('nocollectedcourseteaches', ''), 'page 6 says the whole collected catalogue was tested'
print('ok: page 6 shows "Duration unavailable" when no course states hours, and no total over a partial set')
