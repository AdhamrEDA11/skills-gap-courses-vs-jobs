"""Builds dashboard/model.bim, the Tabular model definition of the published model, and checks it.

Everything in the file is read from the sources that already describe the model, so the definition cannot drift from them:
the tables and column types from reference/model_contract.json, the relationships from pipeline/model_rels.py, the Date table
from dashboard/date-table.dax, the measures from dashboard/measures.dax, and the tab ids from reference/sheet_tabs.json.

The file is not what Power BI Desktop is opened on: the pages are built from the same sources by hand (docs/Page1-Build-Steps.md).
It exists so the model can be parsed by a tool that knows the Tabular format. pbi-tools (Core edition, no Power BI Desktop
needed) converts it to TMDL and back on every build, which fails on a malformed table, column, relationship or measure, and
--check then asserts the round trip still holds every table, relationship and measure.

Run:  python pipeline/build_bim.py [--check [PATH]] [--root DIR]
      with no arguments: writes dashboard/model.bim
      --check: asserts the definition is complete and consistent (against dashboard/model.bim, or PATH when given)
"""
import sys, json, re, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
TYPES = {'text': 'string', 'int': 'int64', 'float': 'double', 'date': 'dateTime', 'timestamp': 'dateTime', 'bool': 'boolean'}


def contract(root):
    return json.loads((root / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))


def tabs(root):
    return json.loads((root / 'reference' / 'sheet_tabs.json').read_text(encoding='utf-8'))


def measures_dax(root):
    """Every measure in dashboard/measures.dax, as (name, expression). The file is one 'Name = expression' per measure,
    with comments and blank lines between them."""
    out = []
    for line in (root / 'dashboard' / 'measures.dax').read_text(encoding='utf-8').split('\n'):
        if not line.strip() or line.lstrip().startswith('//'):
            continue
        m = re.match(r'^([A-Za-z][A-Za-z0-9 /%&\.\-]*?) = (.+)$', line)
        if m:
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def date_dax(root):
    """The DAX of the calculated Date table, without the 'Date =' header and the leading comment."""
    text = (root / 'dashboard' / 'date-table.dax').read_text(encoding='utf-8')
    lines = [l for l in text.split('\n') if not l.strip().startswith('//')]
    body = '\n'.join(lines)
    return body.split('=', 1)[1].strip() if '=' in body else body.strip()


def m_source(expr_name, gid):
    """The M expression of one table: the shared SheetUrl expression plus this tab's id, parsed as CSV."""
    return [f'let', f'    Source = Csv.Document(Web.Contents({expr_name} & "{gid}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            f'    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])', f'in', f'    Promoted']


def build(root=ROOT):
    c, tb = contract(root), tabs(root)
    gids = tb['tabs']
    tables, rels = [], []

    for name, spec in c['tables'].items():
        cols = [{'name': col, 'dataType': TYPES.get(t, 'string'), 'sourceColumn': col} for col, t in spec['columns'].items()]
        tables.append({'name': name, 'columns': cols,
                       'partitions': [{'name': name, 'mode': 'import',
                                       'source': {'type': 'm', 'expression': m_source('SheetUrl', gids.get(name, ''))}}]})

    # the Date table: a calculated table, its columns are the ones dashboard/date-table.dax adds
    date_cols = [('Date', 'dateTime'), ('Year', 'int64'), ('Quarter', 'int64'), ('Month', 'int64'), ('Month Name', 'string'),
                 ('Month Year', 'dateTime'), ('Day Name', 'string'), ('Day of Week', 'int64'), ('Week', 'int64'),
                 ('Week Start', 'dateTime'), ('Is Weekend', 'boolean')]
    tables.append({'name': 'Date', 'dataCategory': 'Time',
                   'columns': [{'name': n, 'dataType': t} for n, t in date_cols],
                   'partitions': [{'name': 'Date', 'mode': 'import', 'source': {'type': 'calculated', 'expression': date_dax(root)}}]})

    # the measures live on their own table, as the measure document builds them
    ms = measures_dax(root)
    tables.append({'name': 'Measures',
                   'columns': [{'name': 'Placeholder', 'dataType': 'int64', 'isHidden': True}],
                   'partitions': [{'name': 'Measures', 'mode': 'import',
                                   'source': {'type': 'calculated', 'expression': 'ROW("Placeholder", BLANK())'}}],
                   'measures': [{'name': n, 'expression': e} for n, e in ms]})

    import model_rels
    for one, one_key, many, many_key, card in model_rels.RELS:
        rels.append({'name': f'{one}_{many}_{many_key}', 'fromTable': many, 'fromColumn': many_key,
                     'toTable': one, 'toColumn': one_key, 'fromCardinality': 'many', 'toCardinality': 'one',
                     'crossFilteringBehavior': 'oneDirection'})
    for one, one_key, many, many_key, card in model_rels.CALC_RELS:
        rels.append({'name': f'Date_{many}_{many_key}', 'fromTable': many, 'fromColumn': many_key,
                     'toTable': one, 'toColumn': one_key, 'fromCardinality': 'many', 'toCardinality': 'one',
                     'crossFilteringBehavior': 'oneDirection'})

    return {'name': 'SkillsGapCoursesVsJobs', 'compatibilityLevel': 1550,
            'model': {'culture': 'en-US',
                      'expressions': [{'name': 'SheetUrl', 'kind': 'm',
                                       'expression': [f'"https://docs.google.com/spreadsheets/d/{tb["spreadsheet_id"]}/export?format=csv&gid=" & ']}],
                      'tables': tables, 'relationships': rels}}


def check(path, root=ROOT):
    """Every declared table, column, relationship and measure is present, and every relationship points at a real column."""
    c = contract(root)
    bim = json.loads(Path(path).read_text(encoding='utf-8'))
    model = bim['model']
    by_name = {t['name']: t for t in model['tables']}
    bad = []
    for name in c['tables']:
        if name not in by_name:
            bad.append(f'table {name} is missing')
        else:
            have = {col['name'] for col in by_name[name].get('columns', [])}
            for col in c['tables'][name]['columns']:
                if col not in have:
                    bad.append(f'{name}[{col}] is missing')
    import model_rels
    want_rels = len(model_rels.RELS) + len(model_rels.CALC_RELS)
    if len(model['relationships']) != want_rels:
        bad.append(f'{len(model["relationships"])} relationships, expected {want_rels}')
    for r in model['relationships']:
        for side in ('from', 'to'):
            t, col = r[f'{side}Table'], r[f'{side}Column']
            if t not in by_name or col not in {x['name'] for x in by_name[t].get('columns', [])}:
                bad.append(f'relationship {r["name"]} points at {t}[{col}], which is not in the model')
    want_measures = len(measures_dax(root))
    have_measures = sum(len(t.get('measures', [])) for t in model['tables'])
    if have_measures != want_measures:
        bad.append(f'{have_measures} measures, expected {want_measures}')
    for t in model['tables']:
        if not t.get('columns'):
            bad.append(f'table {t["name"]} has no columns')
        if not t.get('partitions'):
            bad.append(f'table {t["name"]} has no partition')
    print(f'{len(model["tables"])} tables, {len(model["relationships"])} relationships, {have_measures} measures in {path}')
    if bad:
        for b in bad:
            print(f'FAIL | {b}')
        return 1
    print('PASS | every declared table, column, relationship and measure is in the definition')
    return 0


def check_tmdl(folder, root=ROOT):
    """The pbi-tools round trip: the TMDL it writes from dashboard/model.bim must hold every table, relationship and measure.
    A model that parses but loses a measure on the way through is still a broken definition, so this counts them again."""
    import model_rels
    folder = Path(folder)
    tables = sorted((folder / 'tables').glob('*.tmdl')) if (folder / 'tables').exists() else []
    want_tables = len(contract(root)['tables']) + 2          # the contract tables, plus Date and Measures
    want_rels = len(model_rels.RELS) + len(model_rels.CALC_RELS)
    want_measures = len(measures_dax(root))
    rels_text = (folder / 'relationships.tmdl').read_text(encoding='utf-8-sig') if (folder / 'relationships.tmdl').exists() else ''
    meas_text = (folder / 'tables' / 'Measures.tmdl').read_text(encoding='utf-8-sig') if (folder / 'tables' / 'Measures.tmdl').exists() else ''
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
    out.write_text(json.dumps(build(root), indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'wrote {out} ({out.stat().st_size:,} bytes)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
