"""Build the public import model and validate its pbi-tools round trip."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys, json, re, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_files
from star_files import build, check


def check_tmdl(folder, root=ROOT):
    """The pbi-tools round trip: the TMDL it writes from dashboard/model.bim must hold every table, relationship and measure.
    A model that parses but loses a measure on the way through is still a broken definition, so this counts them again."""
    folder = Path(folder)
    tables = sorted((folder / 'tables').glob('*.tmdl')) if (folder / 'tables').exists() else []
    expected = build(root)['model']
    want_tables = len(expected['tables'])
    want_rels = len(expected['relationships'])
    want_measures = sum(len(t.get('measures', [])) for t in expected['tables'])
    rels_text = (folder / 'relationships.tmdl').read_text(encoding='utf-8-sig') if (folder / 'relationships.tmdl').exists() else ''
    meas_text = (folder / 'tables' / (star_files.HOME + '.tmdl')).read_text(encoding='utf-8-sig') if (folder / 'tables' / (star_files.HOME + '.tmdl')).exists() else ''
    got = {'tables': len(tables), 'relationships': len(re.findall(r'^relationship ', rels_text, re.M)),
           'measures': len(re.findall(r'^\s*measure ', meas_text, re.M))}
    want = {'tables': want_tables, 'relationships': want_rels, 'measures': want_measures}
    bad = [f'{k}: {got[k]} in the TMDL, {want[k]} expected' for k in want if got[k] != want[k]]
    print(f'pbi-tools TMDL: {got["tables"]} tables, {got["relationships"]} relationships, {got["measures"]} measures')
    if bad:
        for b in bad:
            print(f'FAIL | {b}')
        return 1
    print('PASS | the TMDL pbi-tools wrote from the definition holds every table, relationship and measure')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--check', nargs='?', const='', default=None)
    ap.add_argument('--check-tmdl', default=None, metavar='DIR')
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.check_tmdl:
        return check_tmdl(a.check_tmdl, root)
    if a.check is not None:
        return check(Path(a.check) if a.check else root / 'dashboard' / 'model.bim', root)
    out = root / 'dashboard' / 'model.bim'
    star_files.write(root)
    print(f'wrote {out} ({out.stat().st_size:,} bytes)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
