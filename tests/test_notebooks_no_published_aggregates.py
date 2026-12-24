"""A notebook must not query a published aggregate: that table does not exist until publish.py runs.

Run 48751731857 (11 December 2026) stopped inside notebook 06 on "Invalid object name 'mart_course_level'". The chart
read one of the four course aggregates, which pipeline/warehouse/publish.py writes as exports in a later workflow step, so the
warehouse never holds it while the notebooks run. This checks every notebook cell against that list, so the mistake
fails a test instead of a thirty-minute run.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import publish as PUBLISH

NAMES = sorted(PUBLISH.DERIVED)
offenders = []
for nb_path in sorted((ROOT / 'notebooks').glob('*.ipynb')):
    nb = json.loads(nb_path.read_text(encoding='utf-8'))
    for i, cell in enumerate(nb.get('cells', [])):
        if cell.get('cell_type') != 'code':
            continue
        # comments are prose about the table, not a query of it: the fix for this very fault names the table in a
        # comment, and a check that cannot tell code from prose would fail on its own explanation
        src = '\n'.join(line.split('#', 1)[0] for line in ''.join(cell.get('source', [])).splitlines())
        for name in NAMES:
            if name in src:
                offenders.append(f'{nb_path.name} cell {i} reads {name}')

assert not offenders, ('a notebook queries a published aggregate, which does not exist while the notebooks run '
                       f'(pipeline/warehouse/publish.py writes it later): {offenders}')
print(f'ok: no notebook queries any of the {len(NAMES)} published aggregates')
