"""Writes the load guides and the GitHub load blocks from the exports and pipeline/model_rels.py, so they cannot drift from the model.
python pipeline/build_load_docs.py"""
import csv, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent)); import headline
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; EX = ROOT / 'data' / 'exports'
sys.path.insert(0, str(ROOT / 'pipeline'))
from model_rels import RELS, UNRELATED, CALC_RELS, AGG_RELS, ARCHIVE_TABLES
from build_bim import archive_source
import measures_lib as K
import publish
import run_manifest as RM
FORCE_TEXT = {'source_id', 'detail', 'title', 'course_key', 'topics', 'source_url', 'instructors', 'description', 'country_iso2', 'source', 'skill_id_text'}
DATES = {'run_date', 'collected_at', 'last_modified'}
ORDER = ['dim_source', 'dim_catalog', 'dim_skill', 'dim_role_family', 'dim_country_region', 'dim_source_region', 'dim_country', 'dim_employment_type', 'dim_work_mode',
         'stg_course', 'dim_course', 'fact_course_skill', 'fact_family_path', 'mart_skill_gap', 'mart_family_summary', 'mart_family_skill_gap', 'mart_source_family', 'mart_source_family_skill', 'mart_source_country', 'mart_source_region',
         'mart_country_summary', 'mart_country_skill_gap', 'mart_country_coverage', 'mart_country_reach', 'mart_job_mix', 'gate_results', 'pipeline_run', 'skill_daily',
         'course_day']   # the archive's day index: one row per rebuilt day, loaded from data/history like skill_daily
def FOLDER(t): return 'history' if t in HIST else 'exports'
from model_rels import HISTORY_TABLES
HIST = set(HISTORY_TABLES) | {'skill_daily', 'pipeline_run'}   # the tables the model reads from data/history: one block of
# rows per run date. pipeline_run has no dimension relationship (it is the run log) and only the Date one, and its file is a history file,
# which is where the model reads it: the checklist below must count that file, not this run's 12-row export.
# Files that sit in data/exports and are not tables the model loads: the outputs of the checks that run before the guides,
# and the posting-level files the job API terms keep out of the model. A file in neither list is not silently skipped: it is
# named in the failure below, because a table that reaches the exports with no guide is a gap in the guides.
REPORTS = ('model_verification', 'model_guard_report', 'execution_audit',
           'dropped_boards',   # written by notebook 02: which employer boards stopped producing and were left out of
           # the run. A run report, not a table the model loads, so the load guides do not need a section for it.
           'path_evidence')   # written by notebook 05: the evidenced course-to-skill map the path builder used, which
# travels with the run because the stg_course export drops the course description the evidence can sit in. A run report
# too: no model table and no guide section, but the replay reads it, so it has to be classified rather than skipped.
JOB_LEVEL = ('stg_job', 'fact_job_skill', 'fact_daily_snapshot')
have = sorted(set([p.stem for p in EX.glob('*.csv') if p.stem not in REPORTS + JOB_LEVEL] + sorted(HIST)))
if sorted(ORDER) != have:
    raise SystemExit('data/exports holds a file the load guides do not classify: '
                     f'{sorted(set(have) - set(ORDER))} (add it to ORDER, or to REPORTS if it is a run report); '
                     f'guides with no file behind them: {sorted(set(ORDER) - set(have))}')
def src(t): return (ROOT / 'data' / 'history' if t in HIST else EX) / f'{t}.csv'
AGG = ('mart_course_provider', 'mart_course_level', 'mart_course_hours', 'mart_course_provider_skill')
MODEL = ORDER + list(AGG)
N = len(MODEL)
# One owner for every row count these guides print: run_manifest.table_rows counts the file the model loads, and
# doc_numbers and doc_figures read the same answer. Counting the export here as well is how this guide came to print
# 8,029 rows for dim_course in a run whose manifest owned 8,031 (10 December 2026): two builders, two files, one line,
# and whichever ran last won.
ROWS = RM.table_rows(ROOT)
_MISSING = [t for t in ORDER if t not in ROWS]
if _MISSING:
    raise SystemExit(f'build_load_docs: run_manifest.table_rows has no count for {_MISSING}, so the guides cannot state '
                     'one; the file the model loads is missing from data/published, data/history and data/exports')
import json
CT = {t: v['columns'] for t, v in json.loads((ROOT / 'reference' / 'model_contract.json').read_text())['tables'].items()}
info = {}
for t in ORDER:
    rd = list(csv.reader(open(src(t), newline='', encoding='utf-8'))); h, rows = rd[0], rd[1:]
    types = {}
    for i, c in enumerate(h):
        v = [r[i] for r in rows if r[i] != '']
        if c in CT.get(t, {}): k = {'int': 'int', 'float': 'num', 'date': 'date', 'text': 'text', 'timestamp': 'ts'}[CT[t][c]]   # the contract's type wins: a column that is blank so far (run_quality fields before the first full day) still gets its declared type
        elif c in FORCE_TEXT: k = 'text'
        elif c in DATES: k = 'date'
        elif v and all(re.fullmatch(r'-?\d+', x) for x in v): k = 'int'
        elif v and all(re.fullmatch(r'-?\d+(\.\d+)?([eE]-?\d+)?', x) for x in v): k = 'num'
        else: k = 'text'
        types[c] = k
    # The count is the manifest's (see ROWS above), not a second count of this file. stg_course included: its count is the
    # publishable rows of this run's export, which is what run_manifest.table_rows counts for it.
    info[t] = dict(n=ROWS[t], cols=h, types=types)
# The four aggregates are derived by pipeline/publish.py, so no export file describes them: their columns and types come from
# the contract, which is where the model reads them too. They have no row count here; published_manifest carries it.
_AGGSPEC = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())['published_aggregates']
for t in AGG:
    spec = _AGGSPEC[t]
    calc = set(spec.get('calculated_columns', {}))
    types = {c: {'int': 'int', 'float': 'num', 'date': 'date', 'text': 'text', 'timestamp': 'ts'}[k]
             for c, k in spec['columns'].items() if c not in calc}
    info[t] = dict(n=None, cols=list(types), types=types)
M = {'int': 'Int64.Type', 'num': 'type number', 'date': 'type date', 'ts': 'type datetimezone'}
rel_rows = '\n'.join(f'| `{a}[{ak}]` | `{b}[{bk}]` | One to many | Single | Active |' for a, ak, b, bk, _ in RELS + AGG_RELS)
counts = ', '.join(f'`{t}` {info[t]["n"]:,}' for t in ORDER)
counts_agg = ', '.join(f'`{t}`' for t in AGG)
typed = '\n'.join(f'| `{t}` | ' + ', '.join(f'`{c}`' for c, k in info[t]['types'].items() if k != 'text') + ' |' for t in MODEL if any(k != 'text' for k in info[t]['types'].values()))
names = ', '.join(f'`{t}`' for t in MODEL)
REL = f"""| From (one side) | To (many side) | Cardinality | Cross filter | State |
|---|---|---|---|---|
{rel_rows}

That is {len(RELS) + len(AGG_RELS)} relationships between the {N} data tables, plus the {len(CALC_RELS)} the Date table adds, {len(RELS) + len(AGG_RELS) + len(CALC_RELS)} in all, each one to many, single direction, all active. The four course aggregates take no Date relationship: they are rebuilt every run and carry no `run_date`. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` filters `dim_country` only; `dim_source_region` (including Worldwide) filters `mart_source_region` only. `dim_catalog` (the course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related to a dimension:** `pipeline_run` is a run log with its own `source` column, and its only relationship is the Date table's, so a selected day shows that day's sources. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

**Rules for Power Query:** reference columns by name, never by position (columns are added between runs; `level_raw` was added to `stg_course`). Keep `country_iso2` as Text: the code NA is Namibia. Do not add null-replacement steps to key columns."""
REPO_RAW = 'https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/'
PUBLISHED_BASE = REPO_RAW + 'data/published/'
HISTORY_BASE = REPO_RAW + 'data/history/'
HIST_DIR = ROOT / 'data' / 'history'
def is_history(t):
    return (HIST_DIR / f'{t}.csv').exists()
def fn(base, name):
    return f'''========== BLOCK {{n}}, query name: {name} ==========
(table as text) as table =>
let
    Base = "{base}",
    Source = Csv.Document(
        Web.Contents(Base, [RelativePath = table & ".csv"]),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
'''
blocks = [fn(PUBLISHED_BASE, 'fnGet').format(n=0), fn(HISTORY_BASE, 'fnGetHistory').format(n=1)]
for i, t in enumerate(MODEL, 2):
    call = 'fnGetHistory' if is_history(t) else 'fnGet'
    ty = [(c, k) for c, k in info[t]['types'].items() if k != 'text']
    if ty:
        lst = ',\n'.join(f'        {{"{c}", {M[k]}}}' for c, k in ty)
        body = f'let\n    Raw = {call}("{t}"),\n    Typed = Table.TransformColumnTypes(Raw, {{\n{lst}\n    }}, "en-US")\nin\n    Typed\n'
    else: body = f'let\n    Raw = {call}("{t}")\nin\n    Raw\n'
    if t in ARCHIVE_TABLES:
        expr = '\n'.join(archive_source(t, info[t]['cols'])).replace('Web.Contents(HistoryBase,', f'Web.Contents("{HISTORY_BASE}",')
        body = body.replace(f'{call}("{t}")', '(' + expr + ')')
    blocks.append(f'========== BLOCK {i}, query name: {t} ==========\n{body}')
MANIFEST_BLOCK = '''========== BLOCK %d, query name: published_manifest ==========
let
    Base = "%s",
    Source = Json.Document(Web.Contents(Base, [RelativePath = "manifest.json"])),
    Blocks = List.RemoveNulls({if Record.HasFields(Source, "tables") then "tables" else null, if Record.HasFields(Source, "history") then "history" else null}),
    Rows = List.Combine(List.Transform(Blocks, (b) =>
        List.Transform(Record.FieldNames(Source[b]), each [folder = b, table = _, rows = Source[b][_][rows],
            sha256 = Source[b][_][sha256], run_date = Source[run_date], generated_at = Source[generated_at]]))),
    Typed = Table.TransformColumnTypes(Table.FromRecords(Rows), {{"run_date", type date}, {"rows", Int64.Type}})
in
    Typed
''' % (N + 2, PUBLISHED_BASE)
blocks.append(MANIFEST_BLOCK)
hdr = f'''POWER BI: LOAD THE {N} MODEL TABLES FROM THE PUBLIC REPOSITORY (generated by pipeline/build_load_docs.py)
Source: {PUBLISHED_BASE} and {HISTORY_BASE} including dated course archives.
Needs {N + 3} small pastes (Power BI cannot create several queries from one paste).

For each block below: Home > Get data > Blank query. In Power Query Editor: View > Advanced Editor,
select all, delete, paste the block (only the lines between the markers), Done.
Then rename the query in the Query Settings pane (right side) to the name in the marker.
Do blocks 0 and 1 first. Name them exactly: fnGet (published files) and fnGetHistory (committed history)
No sign-in, no credential, no gateway: both folders are public and each base URL is a literal, so the service refreshes as it is.
Types are set by column name, never by position. Keys stay Text. Not run in Power BI Desktop (no engine here).

'''
(ROOT / 'dashboard' / 'powerbi-sheet-load.txt').write_text(hdr + '\n'.join(blocks))
(ROOT / 'docs' / 'Power-BI-Sheet-Load.md').write_text(f"""# Load the model from the public repository over the Web connector

One CSV per table at `{PUBLISHED_BASE}<table>.csv` or `{HISTORY_BASE}<table>.csv`, plus `manifest.json` in `data/published`, loaded by two functions instead of one paste per table. Loads all {N} tables of the model.

## Route and why

The model reads the published aggregate files in this repository, on `main`, through the Web connector. There is no sign-in, no credential and no gateway: the files are public, the base URL is a literal, and `Web.Contents` is given each file name through `RelativePath`, so the data source is static and the Power BI service refreshes it as it is. A URL built by joining strings would be a dynamic data source, which the service refuses to refresh.

What is published is an index, not the material. A course row carries its key, title, provider, link, licence and the numeric fields; no description, body, summary or other long free-text column leaves the warehouse. `SOURCES-AND-TERMS.md` states that rule in those words. The posting-level files are not published at all.

`manifest.json` carries `run_date`, `generated_at` and, for every table, its `rows` and `sha256`. The model loads it as `published_manifest`, so the report can show the day the files actually carry and count any table that arrived empty, instead of loading a stale or half-written day without a word.

Power BI reads each file with the Web connector. Two functions hold the two base URLs and the CSV parsing (`fnGet` for `data/published`, `fnGetHistory` for `data/history`), and {N} short queries call the right one with their table name. Two folders, because the marts and the facts are already committed in `data/history` and are not copied a second time. `dashboard/powerbi-sheet-load.txt` has all {N + 3} blocks, generated from the table list and the column types in the exports, so neither can drift. I did not use Get data > GitHub (it reads repository statistics, not file contents) or the contents API (60 requests an hour unauthenticated, and its run-time URLs cannot refresh in the service).

## Steps

**1.** Power BI Desktop, blank report. Open `dashboard/powerbi-sheet-load.txt` in a text editor.

**2.** Home > **Get data** > **Blank query**. In the editor: View > **Advanced Editor**, select all, delete, paste BLOCK 0 (`fnGet`), Done. Rename the query `fnGet`. Do the same with BLOCK 1 and name it `fnGetHistory`.

**3.** No credentials step. The files are public: if a yellow bar appears, choose Anonymous and Connect, and nothing else is asked for.

**4.** Home > New Source > Blank Query, Advanced Editor, paste BLOCK 2, Done, rename to the name in the block header. Repeat for blocks 3 to {N + 1}. Names must match exactly: {names}.

**5.** Types are set in each block by column name (keys such as `country_iso2`, `skill_id`-free text keys and `source` stay Text, so Namibia, NA, is not read as empty). If you edit a block, keep referencing columns by name, never by position: columns are added between runs.

**6.** Paste the last block, `published_manifest`, and rename it exactly that. Right-click `fnGet` and turn **Enable load** off. Home > **Close & Apply** (`stg_course` is the slow one).

**7.** Compare the source counts below. Filter the dated course tables to the run before comparing their counts. {counts}. These are the row counts of the files the model loads, counted from this run's own output: this run's exports in `data/exports`, which the publish step writes into `data/published`, and the stored history in `data/history`, which is why a history table's count is every stored day and not this run's rows; the `published_manifest` table is the authority on what the files carry now, and `stg_course` carries the providers on the publish switch only, so its count is smaller than a full market run, and `dim_course` carries every course key with `metadata_published` = 0 where the attributes are not published. The four course aggregates ({counts_agg}) are built by the publisher, not exported, so their counts are not typed here: `published_manifest` lists them with the rows they arrived with, and a zero there is a half-written day.

**8.** Create the `Measures` table (Home > Enter data, name `Measures`). Then Model view > Manage relationships, delete every automatic one, and create:

{REL}

**9.** Create the Date table from `dashboard/date-table.dax`. Mark it on `Date[Date]` and relate that column to `run_date` on each dated table (one to many, single direction). Use a single-select list of dates with the visual filter `Date[Is Available] = True`. In DAX query view run `dashboard/Measures.dax`, check against `docs/Page1-Numbers.md`, Update model with changes. The build steps are in `Page1-Build-Steps.md`.

To refresh later: Home > Refresh. The data tracks `main`, so a refresh picks up the newest published day; `[Stale Days]` on the model says whether the files are behind the warehouse.

## Not verified

The M code has not been run in Power BI Desktop (no Power Query engine here), and "Blank query", "Enable load" and Manage relationships follow the ribbon from memory. If a block shows an error, send the message text.
""")
# dashboard doc patches
p = ROOT / 'docs' / 'Power-BI-Dashboard.md'; s = p.read_text()
a = s.index('### 3.3 Relationships'); b = s.index('### 3.4 The date table')
s = s[:a] + f"### 3.3 Relationships\n\nThe model has {N} data tables and {len(RELS) + len(AGG_RELS)} relationships, plus the calculated `Date` table and its {len(CALC_RELS)}: {N + 3} tables and {len(RELS) + len(AGG_RELS) + len(CALC_RELS)} relationships in all. Every one is one to many, single direction, from the dimension to the mart, bridge or table that repeats its key.\n\n" + REL + """

Only if you also load the unpublished posting-level tables for the local measures: `dim_skill[skill_id]` to `fact_job_skill[skill_id]`, `stg_job[job_key]` to `fact_job_skill[job_key]`, `dim_source[source]` to `stg_job[source]`, `dim_country[country_iso2]` to `stg_job[country_iso2]`, `Date[Date]` to `stg_job[posted_at]`, all one to many, single direction.

""" + s[b:]
# The build order's first line is rewritten whatever it said before: it drifted silently once already, when the string
# this used to replace no longer matched and the document kept an older run's count.
s = re.sub(r'1\. Load the [\w\- ]+ tables, set the types, and add the [\w\- ]+ relationships \(plus the Date table and its [\w\- ]+\)',
           f'1. Load the {N} tables, set the types, and add the {len(RELS) + len(AGG_RELS)} relationships (plus the Date table and its {len(CALC_RELS)})', s)
ADD_ROWS = ['| `dim_catalog.csv` as `dim_catalog` | One row per course source | The course catalogs; filters `stg_course` only |',
            '| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |',
            '| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |',
            '| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |',
            '| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |']
# Idempotent: drop every copy of the rows this script adds, then put exactly one set back after the dim_source row.
# (Until now each run appended another copy and another "(jobs and courses)" to the dim_source row.)
for _line in ADD_ROWS: s = s.replace(_line + '\n', '')
DIM_SOURCE_ROW = '| `dim_source.csv` as `dim_source` | One row per source (jobs and courses) | Source name, URL and licence terms |'
k = s.index('| `dim_source.csv` as `dim_source`'); k2 = s.index('\n', k) + 1
s = s[:k] + DIM_SOURCE_ROW + '\n' + ''.join(l + '\n' for l in ADD_ROWS) + s[k2:]
s = s.replace('| `stg_course.csv` as `stg_course` | One row per course | Catalogue items |', '| `stg_course.csv` as `stg_course` | One row per course | Catalogue items; keeps the original `level_raw` next to the normalised `level` |')
s = s.replace('| `pipeline_run.csv` as `pipeline_run` | One row per source per run | Requests and rows per source per run |', '| `pipeline_run.csv` as `pipeline_run` | One row per source per run | Stand-alone run log, no relationship |')
p.write_text(s)
print(N, len(RELS))
