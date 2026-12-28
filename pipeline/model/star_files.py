"""Generate all public Power BI files from the physical import schema and the measure library."""
from pathlib import Path
import json
import re

import measures_lib as library
import powerbi_star as star
import star_dax

HOME = 'fact_publication'
TYPES = {'text': 'string', 'int': 'int64', 'float': 'double', 'date': 'dateTime',
         'timestamp': 'dateTime', 'bool': 'boolean'}
M_TYPES = {'text': 'type text', 'int': 'Int64.Type', 'float': 'type number', 'date': 'type date',
           'timestamp': 'type datetimezone', 'bool': 'type logical'}
BASE = 'https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/'
DATE_QUERY = """// The pipeline supplies dim_date. Mark its Date column as the date key.
// For the same selection window as the site, filter complete_day to the complete rows.
// Inspect the calendar without creating a second date dimension.
EVALUATE dim_date
ORDER BY dim_date[Date]
"""


def partition(table, types, root):
    casts = ', '.join('{"' + c + '", ' + M_TYPES[k] + '}' for c, k in types.items())
    return ['let',
            f'    Source = Csv.Document(Web.Contents(PublicBase, [RelativePath = "{star.path(table, root)}"]), '
            '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '    Header = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
            '    Missing = Table.ReplaceValue(Header, "", null, Replacer.ReplaceValue, Table.ColumnNames(Header)),',
            '    Typed = Table.TransformColumnTypes(Missing, {' + casts + '}, "en-US")',
            'in', '    Typed']


def measures():
    for name, folder, purpose, fmt, _ in sorted(library.CORE, key=lambda m: m[1]):
        yield name, folder, star_dax.names(purpose), fmt, star_dax.expression(name, library.PINNED[name])


HELPERS = Path(__file__).with_name('helper_tables.json')


def snapshot_days(root):
    """The snapshot days the report offers, oldest first, ending on the day the published set carries.

    The Snapshot table is a disconnected slicer of snapshot days, and it used to be a literal list inside
    helper_tables.json: a constant, so it stopped at 2026-12-26 while the repository published the 27th, and the card in
    the report read "Snapshot 26 Dec 2026" on the 28th. A constant cannot follow the data. The days come from the run log
    and are capped at the published manifest's own run_date, so the last row is the day the model is built on.
    """
    import csv
    root = Path(root)
    published = json.loads((root / 'data' / 'published' / 'manifest.json').read_text(encoding='utf-8'))['run_date']
    days = set()
    log = root / 'data' / 'history' / 'run_daily.csv'
    if log.exists():
        with log.open(newline='', encoding='utf-8') as fh:
            days = {r['run_date'] for r in csv.DictReader(fh) if r.get('run_date')}
    days.add(published)
    return sorted(d for d in days if d <= published)


def snapshot_expression(days):
    """The M expression for that table: the same shape the helper file used, gzipped and base64'd, built from the days.

    mtime=0 so the bytes are the same on every build of the same data: the model is committed, and a rebuild that
    changed nothing must not change the file.
    """
    import base64
    import gzip
    body = 'Day,Month,Year\n' + ''.join(f'{d},{d[:7]},{d[:4]}\n' for d in days)
    blob = base64.b64encode(gzip.compress(body.encode('utf-8'), 9, mtime=0)).decode('ascii')
    return ['let',
            '    Input = Csv.Document(Binary.Decompress(Binary.FromText(Text.Combine({',
            f'        "{blob}"',
            '    }), BinaryEncoding.Base64), Compression.GZip), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '    Headers = Table.PromoteHeaders(Input, [PromoteAllScalars=true]),',
            '    Output = Table.TransformColumnTypes(Headers, {{"Day", type date}, {"Month", type text}, {"Year", type text}}, "en-US")',
            'in',
            '    Output']


def helper_tables(root=None):
    """The disconnected helper tables the report needs (slicers, labels, geometry).
    They hold no data of their own and carry no relationships; the shipped .pbip is their source.

    One of them is data, not a slicer definition: Snapshot lists the days the report can name, so it is generated from
    the published set here and the literal in helper_tables.json is overwritten. That literal stays as the shape to
    follow, never as the value: a fixed list is how the card came to say 26 December on the 28th."""
    tables = json.loads(HELPERS.read_text(encoding='utf-8'))
    if root is None:
        return tables
    expression = snapshot_expression(snapshot_days(root))
    for t in tables:
        if t.get('name') == 'Snapshot':
            for p in t.get('partitions', []):
                p['source']['expression'] = expression
    return tables


def build(root):
    tables = []
    for name, types in star.spec(root).items():
        cols = []
        for field, ty in types.items():
            c = dict(name=field, dataType=TYPES[ty], sourceColumn=field)
            if field in star.SORT.get(name, {}):
                c['sortByColumn'] = star.SORT[name][field]
            if ty in ('date', 'timestamp'):
                c['formatString'] = 'Short Date' if ty == 'date' else 'General Date'
            if name == 'dim_date' and field == 'Date':
                c['isKey'] = True
            cols.append(c)
        table = dict(name=name, columns=cols, partitions=[dict(name=name, mode='import',
                     source=dict(type='m', expression=partition(name, types, root)))])
        if name == 'dim_date':
            table['dataCategory'] = 'Time'
        if name == HOME:
            table['measures'] = [dict(name=n, expression=e, displayFolder=f,
                                      **({'formatString': fmt} if fmt else {}))
                                 for n, f, _, fmt, e in measures()]
        tables.append(table)
    tables.extend(helper_tables(root))
    rels = [dict(name=f'{one}_{many}_{fk}', fromTable=many, fromColumn=fk, toTable=one, toColumn=pk,
                 fromCardinality='many', toCardinality='one', crossFilteringBehavior='oneDirection')
            for one, pk, many, fk, _ in star.relations(root)]
    return dict(name='SkillsGapCoursesVsJobs', compatibilityLevel=1550, model=dict(culture='en-US',
                expressions=[dict(name='PublicBase', kind='m', expression=[json.dumps(BASE)])],
                tables=tables, relationships=rels))


def outputs(root, model):
    header = ['// Import the public files listed in manifest.json under powerbi.',
              '// Single-direction relationships from dimensions to facts']
    header.extend(f'//   {d}[{pk}] -> {f}[{fk}]' for d, pk, f, fk, _ in star.relations(root))
    header += ['// Mark dim_date[Date] as the date key. The measure home is ' + HOME + '.', '']
    dax = header[:]
    query = header + ['DEFINE']
    rows, folder = [], None
    for n, f, purpose, fmt, expression in measures():
        if f != folder:
            dax.append('// ---- ' + f)
            folder = f
        dax.extend(['// ' + purpose, f'{n} = {expression}'])
        query.append(f'    MEASURE {HOME}[{n}] = {expression}')
        rows.append(f'    "{n}", [{n}]')
    query.extend(['EVALUATE', 'ROW(', ',\n'.join(rows), ')'])
    load = ['Create a blank query for each name below and paste its M expression.',
            'Mark dim_date[Date] as the date key. Use the relationships in measures-model.dax.',
            'For the site date window use complete_day. Earlier history remains available.',
            'PublicBase is inlined here so each query can be loaded independently.']
    for t in model['model']['tables']:
        expr = '\n'.join(t['partitions'][0]['source']['expression'])
        load.extend(['', '========== ' + t['name'] + ' ==========', expr.replace('PublicBase', json.dumps(BASE))])
    local = ['// Optional measures require the private job tables. They are never published.']
    local += [f'{n} = {star_dax.names(expr)}' for n, _, _, _, expr in library.LOCAL_MEASURES]
    return {'measures-local.dax': '\n'.join(local) + '\n', 'measures-model.dax': '\n'.join(dax) + '\n', 'Measures-query.dax': '\n'.join(query) + '\n',
            'date-table.dax': DATE_QUERY, 'powerbi-sheet-load.txt': '\n'.join(load) + '\n'}


def write(root):
    model = build(root)
    folder = root / 'dashboard'
    for file, body in outputs(root, model).items():
        (folder / file).write_text(body, encoding='utf-8')
    (folder / 'model.bim').write_text(json.dumps(model, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def check(path, root):
    model = json.loads(Path(path).read_text(encoding='utf-8'))
    expected = build(root)
    actual = model['model']
    bad = []
    if model != expected:
        bad.append('Definition differs from the generated schema, partitions, relationships or measures')
    for file, body in outputs(root, expected).items():
        if (root / 'dashboard' / file).read_text(encoding='utf-8') != body:
            bad.append('Outdated ' + file)
    columns = {t['name']: {c['name'] for c in t['columns']} for t in actual['tables']}
    items = [m for t in actual['tables'] for m in t.get('measures', [])]
    for m in items:
        for t, field in re.findall(r'(\w+)\[([^]]+)\]', m['expression']):
            if field not in columns.get(t, set()):
                bad.append(f'{m["name"]} refers to missing {t}[{field}]')
    for r in actual['relationships']:
        for side in ('from', 'to'):
            if r[side+'Column'] not in columns.get(r[side+'Table'], set()):
                bad.append('Missing endpoint ' + r['name'])
    contract = json.loads((root / 'reference/model_contract.json').read_text())
    counts = len(columns), len(actual['relationships']), len(items)
    if counts != (contract['model_tables'] + contract.get('model_helper_tables', 0), contract['model_relationships'], len(library.CORE)):
        bad.append('Contract disagrees with model counts')
    print('%s tables, %s relationships, %s measures' % counts)
    for issue in bad:
        print('FAIL |', issue)
    return int(bool(bad))


def reference_text():
    """Keep the guide independent of daily observations and model counts."""
    lines = ['# DAX measures', '',
             '> Use the same measure definitions in the report, the query window and the model.', '',
             '## Load the model', '',
             'Open the import definition in `dashboard/model.bim`. '
             'The public manifest maps each Power BI table to its file. The pipeline prepares those files '
             'before refresh. Keep the single-direction relationships in the definition.', '',
             'Mark dim_date[Date] as the date key. Filter complete_day to complete dates for comparisons '
             'that need every source. Remove that filter to inspect older history. An empty observation '
             'means the input was unavailable.', '',
             '## Measure scope', '',
             'The measures live on fact_publication and retain their display folders. Use Measures-query.dax '
             'to evaluate them together. The optional job measures require private local exports.', '',
             'Source role totals and skill counts use distinct columns. Country placements exclude places '
             'that appear only in a list. Course attributes exist only for permitted catalogs. Provider '
             'aggregates cover the whole published catalog. The course and source selectors are independent.', '',
             '## Definitions', '']
    group = None
    fence = '```'
    for name, f, _, _, expr in measures():
        if f != group:
            group = f
            lines.extend(['### ' + f.partition(' ')[2], ''])
        lines.extend(['**' + name + '**', '', fence + 'dax', expr, fence, ''])
    return '\n'.join(lines)


def write_reference(root):
    write(root)
    (root / 'docs/DAX-Measures.md').write_text(reference_text(), encoding='utf-8')
