"""Validate the exported coverage path against the notebook's emitted step graph."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
import json
from collections import defaultdict
from pathlib import Path


def validate(rows, graph):
    by = defaultdict(dict)
    faults = []
    for r in rows:
        family, step = r['role_family'], int(r['step'])
        if step in by[family]:
            faults.append(f'{family} step {step}: duplicate step ID')
        by[family][step] = r
    for family in sorted(set(by) | set(graph)):
        actual = by[family]
        planned = {int(k): v for k, v in graph.get(family, {}).items()}
        if actual.keys() != planned.keys():
            faults.append(f'{family}: step IDs absent from export {sorted(planned.keys()-actual.keys())}; '
                          f'absent from manifest {sorted(actual.keys()-planned.keys())}')
        visited = set()
        k, last, total = 1 if planned else None, 0, None
        while k is not None:
            if k in visited or k not in planned or k not in actual:
                faults.append(f'{family} step {k}: cycle or missing referenced step')
                break
            visited.add(k)
            r = actual[k]
            covered, required = int(r['covered_after']), int(r['required'])
            gap = required - covered
            if required < 0 or covered < 0 or gap < 0 or covered <= last or (total is not None and required != total):
                faults.append(f'{family} step {k}: invalid covered_after={covered}, required={required}, gap={gap}, previous={last}')
            last, total = covered, required
            k = planned[k]
        if visited != planned.keys():
            faults.append(f'{family}: unreachable manifest steps {sorted(planned.keys()-visited)}')
    return faults


def check(root):
    path = Path(root) / 'data/exports/family_path_plan.json'
    plan = json.loads(path.read_text(encoding='utf-8'))
    with (Path(root)/'data/history/fact_family_path.csv').open(newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['run_date'] == plan['run_date']]
    return validate(rows, plan['steps'])
