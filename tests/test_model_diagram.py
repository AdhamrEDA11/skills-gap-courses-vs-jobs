"""Tests for pipeline/build_model_diagram.py: the picture must show the model the exports declare.
Run: python tests/test_model_diagram.py
No warehouse and no renderer: the tables, the boxes and the SVG are built in memory."""
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import build_model_diagram as bmd

C = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())


def drawn(t):
    return [c for c, _b in bmd.TABLES[t][2]]


def boxes():
    out = {}
    for t, (x, y) in bmd.POS.items():
        out[t] = (x, y, x + bmd.BOXW, y + bmd.box_h(t))
    for t, x, y in bmd.PANEL:
        out[t] = (x, y, x + bmd.BOXW, y + bmd.box_h(t))
    return out


def test_contract_tables_show_the_contract_columns():
    for t in bmd.TABLES:
        if t in C['tables']:
            assert drawn(t) == list(C['tables'][t]['columns']), t


def test_tables_outside_the_contract_are_listed_by_hand():
    for t in bmd.TABLES:
        if t not in C['tables']:
            assert t in bmd.HAND_COLS, t


def test_every_relationship_column_is_drawn():
    for kind, a, ac, b, bc, lane in bmd.RELS:
        assert ac in drawn(a), (a, ac)
        assert bc in drawn(b), (b, bc)


def test_keys_are_drawn_and_badged():
    for t, (_r, _g, cols, keys) in bmd.TABLES.items():
        names = [c for c, _ in cols]
        for k in keys:
            assert k in names, (t, k)
        for c, badge in cols:
            assert badge in ('', 'PK', 'FK'), (t, c, badge)


def test_every_table_is_placed():
    placed = set(bmd.POS) | {t for t, _x, _y in bmd.PANEL}
    assert placed == set(bmd.TABLES), (sorted(set(bmd.TABLES) - placed), sorted(placed - set(bmd.TABLES)))


def test_boxes_do_not_overlap():
    b = boxes()
    for t, r in b.items():
        for t2, r2 in b.items():
            if t2 <= t:
                continue
            assert not (r[0] < r2[2] and r2[0] < r[2] and r[1] < r2[3] and r2[1] < r[3]), (t, t2)


def test_boxes_fit_above_the_footer():
    for t, r in boxes().items():
        assert r[3] <= bmd.H - 82, (t, r[3], bmd.H - 82)     # the footer rule sits at H - 82
        assert r[2] <= bmd.W - 90, (t, r[2], bmd.W - 90)


def test_svg_carries_every_column_name():
    svg = bmd.build()
    for t in bmd.TABLES:
        for c in drawn(t):
            assert f'>{c}</text>' in svg or c in svg, (t, c)


if __name__ == '__main__':
    for n, fn in list(globals().items()):
        if n.startswith('test_'):
            fn(); print('ok', n)
