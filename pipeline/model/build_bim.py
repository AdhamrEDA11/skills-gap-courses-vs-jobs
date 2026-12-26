"""Builds dashboard/model.bim, the Tabular model definition of the published model, and checks it.

Everything in the file is read from the sources that already describe the model, so the definition cannot drift from them:
the tables and column types from reference/model_contract.json, the relationships from pipeline/warehouse/model_rels.py, the Date table
from dashboard/date-table.dax, the measures from dashboard/measures-model.dax, and the tab ids from reference/sheet_tabs.json.

The file is not what Power BI Desktop is opened on: the pages are built from the same sources by hand (docs/Page1-Build-Steps.md).
It exists so the model can be parsed by a tool that knows the Tabular format. pbi-tools (Core edition, no Power BI Desktop
needed) converts it to TMDL and back on every build, which fails on a malformed table, column, relationship or measure, and
--check then asserts the round trip still holds every table, relationship and measure.

Run:  python pipeline/model/build_bim.py [--check [PATH]] [--root DIR]
      with no arguments: writes dashboard/model.bim
      --check: asserts the definition is complete and consistent (against dashboard/model.bim, or PATH when given)
"""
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
TYPES = {'text': 'string', 'int': 'int64', 'float': 'double', 'date': 'dateTime', 'timestamp': 'dateTime', 'bool': 'boolean'}

# The one place the published files live. It is a literal, never a computed string: Web.Contents takes it as the base and
# each partition adds its file name through RelativePath, so the data source is static and the Power BI service can refresh
# it without a gateway and without being rewritten for a dynamic-source error.
REPO_RAW = 'https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/'
PUBLISHED_BASE = REPO_RAW + 'data/published/'
HISTORY_BASE = REPO_RAW + 'data/history/'


def contract(root):
    return json.loads((root / 'reference' / 'model_contract.json').read_text(encoding='utf-8'))


def tabs(root):
    return json.loads((root / 'reference' / 'sheet_tabs.json').read_text(encoding='utf-8'))


def measures_dax(root):
    """Every measure in dashboard/measures-model.dax, as (name, expression). The file is one 'Name = expression' per measure,
    with comments and blank lines between them."""
    out = []
    for line in (root / 'dashboard' / 'measures-model.dax').read_text(encoding='utf-8').split('\n'):
        if not line.strip() or line.lstrip().startswith('//'):
            continue
        m = re.match(r'^([A-Za-z][A-Za-z0-9 /%&\.\-]*?) = (.+)$', line)
        if m:
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def measure_meta(root):
    """{name: (display folder, format string)} from the library that writes measures-model.dax.

    The .bim carried only a name and an expression, so Power BI Desktop showed 169 measures in one flat list and every
    card guessed its own number format, while DAX-Measures.md said they sat in ten folders with a format each. The
    folder and the format are authored once in pipeline/model/measures_lib.py, which is where build_powerbi reads them,
    so the model takes them from the same place instead of a second copy. A text measure states no format string, and
    an empty one is left out rather than written as "".
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import measures_lib as ML
    return {row[0]: (row[1], row[3]) for row in ML.MEASURES}


def date_dax(root):
    """The DAX of the calculated Date table, without the 'Date =' header and the leading comment."""
    text = (root / 'dashboard' / 'date-table.dax').read_text(encoding='utf-8')
    lines = [l for l in text.split('\n') if not l.strip().startswith('//')]
    body = '\n'.join(lines)
    return body.split('=', 1)[1].strip() if '=' in body else body.strip()


def m_source(expr_name, table):
    """The M expression of one table: the fixed base URL plus this table's file name, parsed as CSV.

    RelativePath keeps the request inside one static data source. A URL built by joining strings is a dynamic data source,
    which the Power BI service refuses to refresh, so the base stays a literal and only the relative path changes.
    """
    return ['let',
            f'    Source = Csv.Document(Web.Contents({expr_name}, [RelativePath = "{table}.csv"]), '
            '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])', 'in', '    Promoted']


def manifest_source(expr_name):
    """The M expression of manifest.json: one row per published table, with the run date and the row count it declares.

    This is what makes a stale or half-written day visible. The model compares the run date the files carry with the newest
    run it holds, and counts any table that arrived with no rows, instead of loading either one silently.
    """
    return ['let',
            f'    Source = Json.Document(Web.Contents({expr_name}, [RelativePath = "manifest.json"])),',
            '    Blocks = List.RemoveNulls({if Record.HasFields(Source, "tables") then "tables" else null, if Record.HasFields(Source, "history") then "history" else null}),',
            '    Rows = List.Combine(List.Transform(Blocks, (b) =>',
            '        List.Transform(Record.FieldNames(Source[b]), each [folder = b, table = _, rows = Source[b][_][rows],',
            '            sha256 = Source[b][_][sha256], run_date = Source[run_date], generated_at = Source[generated_at]]))),',
            '    Typed = Table.TransformColumnTypes(Table.FromRecords(Rows), {{"run_date", type date}, {"rows", Int64.Type}})',
            'in',
            '    Typed']


def base_expr(folder):
    """Which of the two fixed base expressions a table reads from: the published folder or the committed history."""
    return 'HistoryBase' if folder == 'history' else 'PublishedBase'


def build(root=ROOT):
    c, tb = contract(root), tabs(root)
    gids = tb['tabs']
    tables, rels = [], []

    for name, spec in c['tables'].items():
        cols = [{'name': col, 'dataType': TYPES.get(t, 'string'), 'sourceColumn': col} for col, t in spec['columns'].items()]
        # Two folders: the published set (dims, stg_course, dim_course and the course aggregates) and the committed
        # history (the marts, the facts, the gates, the run log and skill_daily). The folder is read from where the
        # table's own file lives, so a table that moves cannot leave a partition pointing at the wrong base.
        folder = spec.get('folder') or ('history' if (root / 'data' / 'history' / f'{name}.csv').exists() else 'published')
        tables.append({'name': name, 'columns': cols,
                       'partitions': [{'name': name, 'mode': 'import',
                                       'source': {'type': 'm', 'expression': m_source(base_expr(folder), name)}}]})

    # the published course aggregates: derived by pipeline/warehouse/publish.py, every source at provider and skill level only, so a
    # provider whose per-course rows may not be published still counts. mart_course_hours carries a calculated sort key
    # because its bucket labels are text and alphabetical order would put "10 to 20" before "2 to 5".
    for name, spec in c.get('published_aggregates', {}).items():
        cols = [{'name': col, 'dataType': TYPES.get(t, 'string'), 'sourceColumn': col} for col, t in spec['columns'].items()]
        for col, calc in spec.get('calculated_columns', {}).items():
            cols.append({'name': col, 'dataType': TYPES.get(calc['type'], 'string'), 'type': 'calculated',
                         'expression': calc['expression'], 'isHidden': True})
        for col, sort in spec.get('sort_by', {}).items():
            next(x for x in cols if x['name'] == col)['sortByColumn'] = sort
        tables.append({'name': name, 'columns': cols,
                       'partitions': [{'name': name, 'mode': 'import',
                                       'source': {'type': 'm', 'expression': m_source(base_expr(spec.get('folder')), name)}}]})

    # the Date table: a calculated table, its columns are the ones dashboard/date-table.dax adds
    date_cols = [('Date', 'dateTime'), ('Year', 'int64'), ('Quarter', 'int64'), ('Month', 'int64'), ('Month Name', 'string'),
                 ('Month Year', 'dateTime'), ('Day Name', 'string'), ('Day of Week', 'int64'), ('Week', 'int64'),
                 ('Week Start', 'dateTime'), ('Is Weekend', 'boolean')]
    tables.append({'name': 'Date', 'dataCategory': 'Time',
                   'columns': [{'name': n, 'dataType': t} for n, t in date_cols],
                   'partitions': [{'name': 'Date', 'mode': 'import', 'source': {'type': 'calculated', 'expression': date_dax(root)}}]})

    # the measures live on their own table, as the measure document builds them
    ms = measures_dax(root)
    meta = measure_meta(root)
    tables.append({'name': 'Measures',
                   'columns': [{'name': 'Placeholder', 'dataType': 'int64', 'isHidden': True}],
                   'partitions': [{'name': 'Measures', 'mode': 'import',
                                   'source': {'type': 'calculated', 'expression': 'ROW("Placeholder", BLANK())'}}],
                   'measures': [{**{'name': n, 'expression': e},
                                 **({'displayFolder': meta[n][0]} if n in meta else {}),
                                 **({'formatString': meta[n][1]} if meta.get(n, ('', ''))[1] else {})}
                                for n, e in ms]})

    # the manifest: what the published files say about themselves, so a stale or half-written day shows on a card
    tables.append({'name': 'published_manifest',
                   'columns': [{'name': 'folder', 'dataType': 'string', 'sourceColumn': 'folder'},
                               {'name': 'table', 'dataType': 'string', 'sourceColumn': 'table'},
                               {'name': 'rows', 'dataType': 'int64', 'sourceColumn': 'rows'},
                               {'name': 'sha256', 'dataType': 'string', 'sourceColumn': 'sha256'},
                               {'name': 'run_date', 'dataType': 'dateTime', 'sourceColumn': 'run_date'},
                               {'name': 'generated_at', 'dataType': 'string', 'sourceColumn': 'generated_at'}],
                   'partitions': [{'name': 'published_manifest', 'mode': 'import',
                                   'source': {'type': 'm', 'expression': manifest_source('PublishedBase')}}]})

    import model_rels
    for one, one_key, many, many_key, card in model_rels.RELS:
        rels.append({'name': f'{one}_{many}_{many_key}', 'fromTable': many, 'fromColumn': many_key,
                     'toTable': one, 'toColumn': one_key, 'fromCardinality': 'many', 'toCardinality': 'one',
                     'crossFilteringBehavior': 'oneDirection'})
    for one, one_key, many, many_key, card in model_rels.AGG_RELS:
        rels.append({'name': f'{one}_{many}_{many_key}', 'fromTable': many, 'fromColumn': many_key,
                     'toTable': one, 'toColumn': one_key, 'fromCardinality': 'many', 'toCardinality': 'one',
                     'crossFilteringBehavior': 'oneDirection'})
    for one, one_key, many, many_key, card in model_rels.CALC_RELS:
        rels.append({'name': f'Date_{many}_{many_key}', 'fromTable': many, 'fromColumn': many_key,
                     'toTable': one, 'toColumn': one_key, 'fromCardinality': 'many', 'toCardinality': 'one',
                     'crossFilteringBehavior': 'oneDirection'})

    return {'name': 'SkillsGapCoursesVsJobs', 'compatibilityLevel': 1550,
            'model': {'culture': 'en-US',
                      'expressions': [{'name': 'PublishedBase', 'kind': 'm',
                                       'expression': [f'"{PUBLISHED_BASE}"']},
                                      {'name': 'HistoryBase', 'kind': 'm',
                                       'expression': [f'"{HISTORY_BASE}"']}],
                      'tables': tables, 'relationships': rels}}


def check(path, root=ROOT):
    """Every declared table, column, relationship and measure is present, and every relationship points at a real column."""
    c = contract(root)
    bim = json.loads(Path(path).read_text(encoding='utf-8'))
    model = bim['model']
    by_name = {t['name']: t for t in model['tables']}
    bad = []
    declared = dict(c['tables'], **c.get('published_aggregates', {}))
    for name, spec in declared.items():
        if name not in by_name:
            bad.append(f'table {name} is missing')
        else:
            have = {col['name'] for col in by_name[name].get('columns', [])}
            for col in list(spec['columns']) + list(spec.get('calculated_columns', {})):
                if col not in have:
                    bad.append(f'{name}[{col}] is missing')
            for col, sort in spec.get('sort_by', {}).items():
                got = next((x.get('sortByColumn') for x in by_name[name]['columns'] if x['name'] == col), None)
                if got != sort:
                    bad.append(f'{name}[{col}] sorts by {got}, expected {sort}')
    import model_rels
    want_rels = len(model_rels.RELS) + len(model_rels.AGG_RELS) + len(model_rels.CALC_RELS)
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
    # A measure with no folder lands in one flat list in Desktop, and one with no format makes every card guess. Both
    # are authored in measures_lib.py, so a measure that reaches the .bim without them lost them on the way.
    meta = measure_meta(root)
    folders = sum(1 for t in model['tables'] for m in t.get('measures', []) if m.get('displayFolder'))
    formats = sum(1 for t in model['tables'] for m in t.get('measures', []) if m.get('formatString'))
    want_formats = sum(1 for t in model['tables'] for m in t.get('measures', [])
                       if meta.get(m['name'], ('', ''))[1])
    if folders != have_measures:
        bad.append(f'{folders} of {have_measures} measures carry a display folder')
    if formats != want_formats:
        bad.append(f'{formats} measures carry a format string, expected {want_formats}')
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
    _c = contract(root)
    # every data table, plus the Date table, the Measures table and published_manifest
    want_tables = len(_c['tables']) + len(_c.get('published_aggregates', {})) + 3
    want_rels = len(model_rels.RELS) + len(model_rels.AGG_RELS) + len(model_rels.CALC_RELS)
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
