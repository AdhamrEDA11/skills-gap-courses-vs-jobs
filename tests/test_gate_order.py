"""A table the dictionary describes must exist before gate G9 runs, or be deferred on purpose.

Run: python tests/test_gate_order.py

Why: the dictionary describes dim_course, and dim_course is built in notebook 05, after the gates in notebook 04. On
6 December that stopped a run at G9 with thirteen "unknown" columns (the gate prints the first five). Nothing local
noticed, because the mismatch only exists inside a run. This test reads the two lists that decide it, without a
warehouse: every table in reference/column_descriptions.csv must be created by a file under sql/ (which notebook 02 runs
before the gates) or named in the gate's own deferred list.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = ROOT / 'notebooks' / '04_quality_gates.ipynb'
DESC = ROOT / 'reference' / 'column_descriptions.csv'


def described_tables():
    with open(DESC, newline='', encoding='utf-8') as f:
        return {r['table'] for r in csv.DictReader(f)}


def created_by_sql():
    """Tables the schema files create: notebook 02 runs sql/schema/*.sql before the gates. sql/marts/*.sql runs later,
    in notebook 05, so a table created there is exactly the case this test exists to catch."""
    out = set()
    for p in sorted((ROOT / 'sql' / 'schema').glob('*.sql')):
        s = p.read_text(encoding='utf-8')
        out |= {m.group(1) for m in re.finditer(r'create\s+table\s+(\w+)', s, re.I)}
        out |= {m.group(1) for m in re.finditer(r'\binto\s+(\w+)\s*\n?\s*from', s, re.I)}
    return out


def deferred():
    """The gate's LATER set, read from the notebook that runs it, so the two cannot drift."""
    nb = json.loads(GATES.read_text(encoding='utf-8'))
    for c in nb['cells']:
        s = ''.join(c['source'])
        m = re.search(r'LATER=\{([^}]*)\}', s)
        if m:
            return {x.strip().strip('\'"') for x in m.group(1).split(',') if x.strip()}
    raise AssertionError('no LATER={...} in the gate notebook: the deferred list moved')


def test_every_described_table_exists_before_the_gates_or_is_deferred():
    early, later, desc = created_by_sql(), deferred(), described_tables()
    late = sorted(t for t in desc if t not in early and t not in later and not t.startswith('mart_'))
    assert not late, ('described in reference/column_descriptions.csv, but no sql/ file creates it before the gates and '
                      f'the gate does not defer it: {late}. Either create it earlier or add it to LATER in {GATES.name}')


def test_the_deferred_tables_are_ones_no_sql_file_creates():
    """A table on the deferred list that sql/ already creates is a lie: the gate would stop checking it."""
    early, later = created_by_sql(), deferred()
    wrong = sorted(t for t in later if t in early)
    assert not wrong, f'deferred but created by sql/ before the gates: {wrong}'


def test_the_deferred_tables_are_described():
    """A deferred table that the dictionary does not describe would drop out of the check entirely."""
    missing = sorted(deferred() - described_tables())
    assert not missing, f'deferred but not described in the dictionary: {missing}'


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
