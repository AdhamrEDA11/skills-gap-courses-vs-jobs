"""A diagram may not state a row count from memory (render_model_full had '36 rows' for a table that held 83).

Row counts come from the run's exports through headline.row_label; the diagram source holds 'N rows' only, and with no
export to count the label carries no count at all."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import headline as H

for name in ('render_model_full.py', 'render_model1.py', 'render_model_mock.py'):
    src = (ROOT / 'pipeline' / GROUP[name]).read_text() if False else next((ROOT / 'pipeline' / d / name).read_text() for d in ('collect','warehouse','model','docs','site','ops') if (ROOT / 'pipeline' / d / name).exists())
    typed = re.findall(r"'\d[\d,]* rows?\b[^']*'", src)
    assert not typed, f'{name} types a row count into a diagram label: {typed[:3]}'

assert H.row_label('no_such_table_anywhere', 'N rows · coverage path') == 'coverage path'
assert H.row_label('no_such_table_anywhere', '36 rows · coverage path') == 'coverage path'
print('ok: no diagram source types a row count, and a table with no export is labelled without one')
