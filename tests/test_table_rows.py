"""The row counts a document may quote come from a declared set, not from whatever is on disk (run_manifest.table_rows).

On 11 December 2026 data/history/board_volume.csv appeared, written by the run itself, and the count of every file on that
path was quotable because table_rows globbed the folders. That is how a number with no owner happens: nothing decided it
should be a figure. This proves the set comes from reference/model_contract.json, that a declared table with no file stops
the run by name, that a file nobody declared is not counted, and that a publisher-built aggregate is expected-absent
rather than missing.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_manifest as RM


def fixture(tables=('alpha', 'beta'), aggregates=(), files=('alpha', 'beta'), history=(), published=()):
    root = Path(tempfile.mkdtemp())
    (root / 'reference').mkdir(parents=True)
    (root / 'reference' / 'model_contract.json').write_text(
        json.dumps({'tables': {t: {'columns': {}} for t in tables}, 'published_aggregates': list(aggregates)}),
        encoding='utf-8')
    for folder in ('exports', 'history', 'published'):
        (root / 'data' / folder).mkdir(parents=True)
    for name in files:
        (root / 'data' / 'exports' / f'{name}.csv').write_text('k,v\n1,a\n2,b\n', encoding='utf-8')
    for name in history:
        (root / 'data' / 'history' / f'{name}.csv').write_text('k\n1\n', encoding='utf-8')
    for name in published:
        (root / 'data' / 'published' / f'{name}.csv').write_text('k\n1\n2\n3\n', encoding='utf-8')
    return root


rows = RM.table_rows(fixture())
assert rows == {'alpha': 2, 'beta': 2}, rows

try:
    RM.table_rows(fixture(files=('alpha',)))
except SystemExit as exc:
    assert 'beta' in str(exc) and 'data/exports/beta.csv' in str(exc), exc
else:
    raise AssertionError('a declared table with no file must stop the run, not be left out')

root = fixture(history=('stray',), published=('stray',))
rows = RM.table_rows(root)
assert rows == {'alpha': 2, 'beta': 2}, rows
(root / 'data' / 'exports' / 'stray.csv').write_text('k\n1\n', encoding='utf-8')
assert RM.table_rows(root) == {'alpha': 2, 'beta': 2}, 'an undeclared export must not join the set'

root = fixture(aggregates=('agg',))
assert RM.table_rows(root) == {'alpha': 2, 'beta': 2}, 'an aggregate with no published file is expected-absent'
root = fixture(aggregates=('agg',), published=('agg',))
assert RM.table_rows(root) == {'alpha': 2, 'beta': 2, 'agg': 3}, RM.table_rows(root)

print('ok: the counts come from the declared contract, a missing declared table stops the run by name, an undeclared file '
      'is never counted, and a publisher-built aggregate is expected-absent until its file exists')
