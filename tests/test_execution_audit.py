"""Tests for pipeline/model/execution_audit.py: the audit passes the real exports and fails on every planted break.

Run: python tests/test_execution_audit.py   (needs data/exports, which the pipeline has written by the time the tests run)
A planted break that survives means the audit is blind to that class of mistake, so this test fails with it."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import execution_audit


def main():
    rows = execution_audit.run(ROOT)
    assert rows, 'the audit produced no rows'
    bad = [r for r in rows if r[1] == 'FAIL']
    assert not bad, 'audit failed on the real exports: ' + '; '.join(f'{m} {d}' for m, _, d in bad)
    skipped = [r[0] for r in rows if r[1] == 'SKIP']
    for name, measure in execution_audit.BREAKS:
        caught = [r[0] for r in execution_audit.run(ROOT, broken=(name,)) if r[1] == 'FAIL']
        assert measure in caught, f'planted break {name} was not caught on {measure} (failed: {caught})'
    print(f'execution audit: {len(rows)} measures pass on the real exports, '
          f'{len(execution_audit.BREAKS)} planted breaks all caught'
          + (f', skipped: {", ".join(skipped)}' if skipped else ''))


if __name__ == '__main__':
    main()
