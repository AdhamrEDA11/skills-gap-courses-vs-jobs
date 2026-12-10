"""The learning path must keep the coverage it was rebuilt to reach (notebooks/05_marts.ipynb cell 11).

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
sys.path.insert(0, str(ROOT / 'pipeline'))
import path_replay as PR

EXPECT_COVERED = 109        # of the 162 required target skills, from the MIT-publishable pool
EXPECT_ROWS = 83
EXPECT_REQUIRED = 162

# the cell applies a one-skill stop rule; the two-skill rule is the defect this pins
cell = ''.join(json.loads((ROOT / 'notebooks' / '05_marts.ipynb').read_text())['cells'][11]['source'])
assert 'len(cs[best]-cov)<1' in cell, 'the path builder is back to a two-skill stop rule'
assert 'len(cs[best]-cov)<2' not in cell, 'the two-skill stop rule is still in the cell'

run = PR.run_date()
fams, want, skills, hours, provider = PR.snapshot(run)
mit = {k for k in skills if PR.PUBLISH.PROVIDER_PUBLISH.get(provider.get(k, ''), False)}
covered = rows = required = 0
short = []
for fam in fams:
    c, steps, path, why = PR.builder(want[fam], skills, hours, mit, 1)
    covered += c
    rows += steps
    required += len(want[fam])
    opt_c, opt_s, _ = PR.search(want[fam], skills, mit, 1)
    if c < opt_c:
        short.append((fam, c, opt_c))

assert required == EXPECT_REQUIRED, f'{required} required target skills, expected {EXPECT_REQUIRED}'
assert covered == EXPECT_COVERED, f'the one-skill rule covers {covered} of {required}, expected {EXPECT_COVERED}'
assert rows == EXPECT_ROWS, f'the one-skill rule takes {rows} steps, expected {EXPECT_ROWS}'
assert not short, f'families below what the rules allow: {short}'

# the 53 skills no path can reach have no eligible course at all: that is the pool, not the builder
shortfall = 0
unreachable = set()
for fam in fams:
    c, steps, path, why = PR.builder(want[fam], skills, hours, mit, 1)
    got = set()
    for k in path:
        got |= skills[k] & want[fam]
    shortfall += len(want[fam] - got)          # per family: the same skill can be short in several families
    unreachable |= want[fam] - got             # distinct skills no path reaches at all
    assert 'no eligible course' in why or c >= len(want[fam]), f'{fam} stopped with work left: {why}'
assert shortfall == required - covered, f'{shortfall} unreachable family-skill pairs, expected {required - covered}'

print(f'ok: the cell applies a one-skill stop rule; from the committed inputs it covers {covered} of {required} required '
      f'skills in {rows} steps, no family is below the {EXPECT_COVERED} the rules allow, and the {len(unreachable)} '
      'skills left over have no eligible course in the pool')
