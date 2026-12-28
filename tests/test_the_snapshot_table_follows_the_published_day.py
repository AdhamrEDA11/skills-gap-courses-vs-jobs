"""The model's Snapshot table names the day the published set carries, not a day somebody typed once.

On 28 December 2026 the report's Snapshot card read "Snapshot 26 Dec 2026" while the repository published 2026-12-27.
The table was a literal: twenty-two rows gzipped and base64'd inside pipeline/model/helper_tables.json, ending at the
26th, so no rebuild could move it and nothing said so. The data was right and the model called it a day old.

It is generated now from the published manifest's own run_date and the run log, capped at that day, the way dim_date is
generated from the tables beside it. Three things are held here: the generator follows the data, the model the repository
ships is the one the generator builds, and the literal in the helper file cannot become the value again.

On 5946ac1 this fails: the shipped model's Snapshot ends at 2026-12-26 and the published set carries 2026-12-27.

Run: python tests/test_the_snapshot_table_follows_the_published_day.py
"""
import base64
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import star_files as SF  # noqa: E402

fails = []


def check(name, ok, detail=''):
    if not ok:
        fails.append(f'{name}: {detail}' if detail else name)
        print(f'FAIL | {name}' + (f' | {detail}' if detail else ''))
        return
    print(f'PASS | {name}' + (f' | {detail}' if detail and name.startswith('the snapshot') else ''))


def snapshot_of(model):
    for t in model['model']['tables']:
        if t.get('name') == 'Snapshot':
            expr = t['partitions'][0]['source']['expression']
            blob = re.search(r'"([A-Za-z0-9+/=]{40,})"', '\n'.join(expr)).group(1)
            rows = gzip.decompress(base64.b64decode(blob)).decode('utf-8').strip().splitlines()
            return [r.split(',')[0] for r in rows[1:]]
    raise AssertionError('the model has no Snapshot table')


published = json.loads((ROOT / 'data' / 'published' / 'manifest.json').read_text(encoding='utf-8'))['run_date']
days = SF.snapshot_days(ROOT)
check('the generator ends on the published day', days and days[-1] == published, f'{days[-1] if days else None} against {published}')
check('the generator holds every day the run log has, up to the published day', len(days) > 1, days[:2])

built = snapshot_of(SF.build(ROOT))
check('the model it builds ends on the published day', built and built[-1] == published,
      f'the built model ends at {built[-1] if built else None}, the published set carries {published}')
check('the built table is the generated one', built == days, f'{len(built)} rows against {len(days)}')

shipped = snapshot_of(json.loads((ROOT / 'dashboard' / 'model.bim').read_text(encoding='utf-8')))
check('the model the repository ships ends on the published day', shipped and shipped[-1] == published,
      f'the shipped model ends at {shipped[-1] if shipped else None}, the published set carries {published}')
check('the shipped model is the one this tree builds', shipped == built,
      'dashboard/model.bim is stale: rebuild it with pipeline/model/build_bim.py')

# The literal in helper_tables.json is the shape, never the value. If it ever equals what the builder emits, either the
# data has not moved or the file has quietly become the source again.
literal = [t for t in SF.helper_tables() if t.get('name') == 'Snapshot'][0]['partitions'][0]['source']['expression']
generated = [t for t in SF.helper_tables(ROOT) if t.get('name') == 'Snapshot'][0]['partitions'][0]['source']['expression']
check('the helper file does not decide the table', literal != generated,
      'helper_tables.json still carries the value the model uses, so a stale constant would be shipped as data')

if fails:
    print(f'\nFAILED ({len(fails)}):')
    for f in fails:
        print('  ' + f)
    sys.exit(1)
print('\nthe snapshot table ends on the published day, in the generator and in the shipped model')
