"""Every count in reference/model_contract.json is the count of what it names (pipeline/warehouse/model_guard.py).

On 11 December 2026 docs/DAX-Measures.md said "The model has 28 tables and 28 relationships" about a model of 35 tables
and 49 relationships. Both numbers were real: 28 is what data/exports holds, 35 is what the .bim contains. Nothing tied
either to what it counted, so the sentence could say one and mean the other. This proves each count is checked against
the thing it names, that the export pair cannot stand in for the model pair, and that the .bim is checked against both.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import model_guard as G
import model_rels as M

contract = json.loads((ROOT / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))
rels, agg_rels, calc_rels = M.RELS, M.AGG_RELS, M.CALC_RELS

# the contract as committed agrees with everything it names, and with the .bim the run builds
bim = G._bim_counts(ROOT)
assert bim[0] and bim[1], f'no .bim counts: {bim}'
assert G.count_conflicts(contract, rels, agg_rels, calc_rels, *bim) == [], \
    G.count_conflicts(contract, rels, agg_rels, calc_rels, *bim)

# the export pair is not the model's: taking one for the other is caught, which is the sentence that was wrong
bad = dict(contract, model_tables=contract['expected_tables'])
assert any('model_tables' in c for c in G.count_conflicts(bad, rels, agg_rels, calc_rels)), \
    'model_tables must be checked against the tables the model has'
bad = dict(contract, expected_relationships=contract['model_relationships'])
assert any('expected_relationships' in c for c in G.count_conflicts(bad, rels, agg_rels, calc_rels)), \
    'expected_relationships must be checked against the relationships model_rels.py declares'

# and the built model is checked against both, so a table or a relationship added without the contract is named
assert any('.bim table count' in c for c in G.count_conflicts(contract, rels, agg_rels, calc_rels, bim[0] + 1, bim[1])), \
    'a table added to the .bim without the contract must be named'
assert any('.bim relationship count' in c for c in G.count_conflicts(contract, rels, agg_rels, calc_rels, bim[0], bim[1] + 1)), \
    'a relationship added to the .bim without the contract must be named'

# a model with no .bim yet is not a conflict: the counts are checked against what they name, and the .bim when there is one
assert G.count_conflicts(contract, rels, agg_rels, calc_rels, None, None) == [], 'an unbuilt .bim is not a conflict'

print(f'ok: the contract counts what it names ({contract["expected_tables"]} export tables and their '
      f'{contract["expected_relationships"]} relationships, {contract["model_tables"]} model tables and their '
      f'{contract["model_relationships"]} relationships, {bim[0]} tables and {bim[1]} relationships in the .bim), the '
      'export pair cannot stand in for the model pair, and a table or relationship added without the contract is named')
