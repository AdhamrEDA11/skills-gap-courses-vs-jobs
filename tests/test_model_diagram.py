"""Tests for pipeline/model/build_model_diagram.py: the picture must show the model the exports declare, and it must be readable.
Run: python tests/test_model_diagram.py
No warehouse and no renderer: the tables, the boxes, the routes and the SVG are built in memory."""
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import build_model_diagram as bmd

C = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())


def drawn(t):
    return [c for c, _b in bmd.TABLES[t][2]]


def boxes():
    out = {}
    for t, (x, y) in bmd.POS.items():
        out[t] = (x, y, x + bmd.BOXW, y + bmd.box_h(t))
    return out


def segments(kind, a, ac, b, bc, lane):
    pts = bmd.route(kind, a, ac, b, bc, lane)
    return list(zip(pts, pts[1:]))


def crosses(seg, box, eps=0.5):
    (x1, y1), (x2, y2) = seg
    bx0, by0, bx1, by1 = box
    if abs(y1 - y2) < eps:                                   # horizontal
        lo, hi = min(x1, x2), max(x1, x2)
        return by0 + eps < y1 < by1 - eps and max(lo, bx0) < min(hi, bx1) - eps
    lo, hi = min(y1, y2), max(y1, y2)                        # vertical
    return bx0 + eps < x1 < bx1 - eps and max(lo, by0) < min(hi, by1) - eps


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
    assert set(bmd.POS) == set(bmd.TABLES), (sorted(set(bmd.TABLES) - set(bmd.POS)), sorted(set(bmd.POS) - set(bmd.TABLES)))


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


def test_no_relationship_line_crosses_a_table():
    b = boxes()
    for kind, a, ac, bb, bc, lane in bmd.RELS:
        for seg in segments(kind, a, ac, bb, bc, lane):
            for t, box in b.items():
                if t in (a, bb):
                    continue
                assert not crosses(seg, box), (a, ac, bb, bc, t, seg)


def test_only_unconnected_tables_say_so():
    connected = {t for r in bmd.RELS for t in (r[1], r[3])}
    for t, meta in bmd.TABLES.items():
        sub = meta[1].lower()
        if t in connected:
            assert 'no relationship' not in sub, (t, sub)
        else:
            assert 'no relationship' in sub, (t, sub)
    svg = bmd.build()
    assert 'standalone' not in svg.lower(), 'a card still calls itself standalone'


def test_svg_carries_every_column_name():
    svg = bmd.build()
    for t in bmd.TABLES:
        for c in drawn(t):
            assert f'>{c}</text>' in svg or c in svg, (t, c)


if __name__ == '__main__':
    for n, fn in list(globals().items()):
        if n.startswith('test_'):
            fn(); print('ok', n)
