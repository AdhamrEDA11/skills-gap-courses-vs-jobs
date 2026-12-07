"""Writes the load guides and the GitHub load blocks from the exports and pipeline/model_rels.py, so they cannot drift from the model.
python pipeline/build_load_docs.py"""
import csv, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent)); import headline
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; EX = ROOT / 'data' / 'exports'
sys.path.insert(0, str(ROOT / 'pipeline'))
from model_rels import RELS, UNRELATED
import measures_lib as K
FORCE_TEXT = {'source_id', 'detail', 'title', 'course_key', 'topics', 'source_url', 'instructors', 'description', 'country_iso2', 'source', 'skill_id_text'}
DATES = {'run_date', 'collected_at', 'last_modified'}
ORDER = ['dim_source', 'dim_catalog', 'dim_skill', 'dim_role_family', 'dim_country_region', 'dim_source_region', 'dim_country', 'dim_employment_type', 'dim_work_mode',
         'stg_course', 'dim_course', 'fact_course_skill', 'fact_family_path', 'mart_skill_gap', 'mart_family_summary', 'mart_family_skill_gap', 'mart_source_family', 'mart_source_family_skill', 'mart_source_country', 'mart_source_region',
         'mart_country_summary', 'mart_country_skill_gap', 'mart_country_coverage', 'mart_country_reach', 'mart_job_mix', 'gate_results', 'pipeline_run', 'skill_daily']
def FOLDER(t): return 'history' if t in HIST else 'exports'
from model_rels import HISTORY_TABLES
HIST = set(HISTORY_TABLES) | {'skill_daily'}   # the tables the model reads from data/history: one block of rows per run date
# Files that sit in data/exports and are not tables the model loads: the outputs of the checks that run before the guides,
# and the posting-level files the job API terms keep out of the model. A file in neither list is not silently skipped: it is
# named in the failure below, because a table that reaches the exports with no guide is a gap in the guides.
REPORTS = ('model_verification', 'model_guard_report', 'execution_audit')
JOB_LEVEL = ('stg_job', 'fact_job_skill', 'fact_daily_snapshot')
have = sorted(set([p.stem for p in EX.glob('*.csv') if p.stem not in REPORTS + JOB_LEVEL] + sorted(HIST)))
if sorted(ORDER) != have:
    raise SystemExit('data/exports holds a file the load guides do not classify: '
                     f'{sorted(set(have) - set(ORDER))} (add it to ORDER, or to REPORTS if it is a run report); '
                     f'guides with no file behind them: {sorted(set(ORDER) - set(have))}')
def src(t): return (ROOT / 'data' / 'history' if t in HIST else EX) / f'{t}.csv'
N = len(ORDER)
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
    info[t] = dict(n=len(rows), cols=h, types=types)
M = {'int': 'Int64.Type', 'num': 'type number', 'date': 'type date', 'ts': 'type datetimezone'}
rel_rows = '\n'.join(f'| `{a}[{ak}]` | `{b}[{bk}]` | One to many | Single | Active |' for a, ak, b, bk, _ in RELS)
counts = ', '.join(f'`{t}` {info[t]["n"]:,}' for t in ORDER)
typed = '\n'.join(f'| `{t}` | ' + ', '.join(f'`{c}`' for c, k in info[t]['types'].items() if k != 'text') + ' |' for t in ORDER if any(k != 'text' for k in info[t]['types'].values()))
names = ', '.join(f'`{t}`' for t in ORDER)
# The private Sheet Adham loads from. The id, the tab gids and the sharing were read live from the file on 5 Dec 2026
# (tools google-sheets get-spreadsheet and tools google-drive list-permissions); a tab that is deleted and recreated gets a new gid.
SHEET_ID = json.loads((ROOT / 'reference' / 'sheet_tabs.json').read_text())['spreadsheet_id']
SHEET_TITLE = 'Skills Gap exports (private, Power BI source)'   # stable name: the live title also carries the history window, the number of run dates, the repo SHA and the data run date, which change at every sync
# The tab map and the sharing line come from what the sync wrote, not from typed values: reference/sheet_tabs.json is the
# one place the gids live, and reference/sheet_state.json is dated by the last live sync that proved the file is private.
_TABS = json.loads((ROOT / 'reference' / 'sheet_tabs.json').read_text())
_SHEET_ID = _TABS['spreadsheet_id']
_STATE = {}
if (ROOT / 'reference' / 'sheet_state.json').exists():
    _STATE = json.loads((ROOT / 'reference' / 'sheet_state.json').read_text())
def _long(d):
    import datetime
    return datetime.date.fromisoformat(d).strftime('%-d %B %Y')
SHEET_CHECKED = _long(_STATE['checked']) if _STATE.get('checked') else 'not proved yet'
SHEET_SHARED = _STATE.get('shared_with') or 'the owner only'
SHEET_OWNER = 'adhashmax@gmail.com'
GID = {t: int(g) for t, g in _TABS['tabs'].items()}
assert set(GID) == set(ORDER), sorted(set(ORDER) ^ set(GID))
sheet_rows = '\n'.join(f'| `{t}` | {GID[t]} | `/export?format=csv&gid={GID[t]}` |' for t in ORDER)
REL = f"""| From (one side) | To (many side) | Cardinality | Cross filter | State |
|---|---|---|---|---|
{rel_rows}

That is {len(RELS)} relationships over {N} tables, all one to many, single direction, all active. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` (3 values) filters `dim_country` only; `dim_source_region` (5 values, including Worldwide) filters `mart_source_region` only. `dim_catalog` (the 4 course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related on purpose:** `pipeline_run` is a stand-alone run log with its own `source` column. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

**Rules for Power Query:** reference columns by name, never by position (columns are added between runs; `level_raw` was added to `stg_course`). Keep `country_iso2` as Text: the code NA is Namibia. Do not add null-replacement steps to key columns."""
blocks = [f'''========== BLOCK 0, query name: fnGet ==========
(tab as text) as table =>
let
    Base = "https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid=",
    Source = Csv.Document(
        Web.Contents(Base & tab),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
''']
for i, t in enumerate(ORDER, 1):
    ty = [(c, k) for c, k in info[t]['types'].items() if k != 'text']
    if ty:
        lst = ',\n'.join(f'        {{"{c}", {M[k]}}}' for c, k in ty)
        body = f'let\n    Raw = fnGet("{GID[t]}"),\n    Typed = Table.TransformColumnTypes(Raw, {{\n{lst}\n    }}, "en-US")\nin\n    Typed\n'
    else: body = f'let\n    Raw = fnGet("{GID[t]}")\nin\n    Raw\n'
    blocks.append(f'========== BLOCK {i}, query name: {t} ==========\n{body}')
hdr = f'''POWER BI: LOAD THE {N} MODEL TABLES FROM THE PRIVATE SHEET (generated by pipeline/build_load_docs.py)
Source: the private Sheet's own CSV export URL for each tab, the same links the load guide lists. No local files.
Needs {N + 1} small pastes (Power BI cannot create several queries from one paste).

For each block below: Home > Get data > Blank query. In Power Query Editor: View > Advanced Editor,
select all, delete, paste the block (only the lines between the markers), Done.
Then rename the query in the Query Settings pane (right side) to the name in the marker.
Do block 0 first. Name it exactly: fnGet
First time only: when a yellow bar asks for credentials, sign in as the account the Sheet is shared with.
Types are set by column name, never by position. Keys stay Text. Not run in Power BI Desktop (no engine here).

'''
(ROOT / 'dashboard' / 'powerbi-sheet-load.txt').write_text(hdr + '\n'.join(blocks))
(ROOT / 'docs' / 'Power-BI-Sheet-Load.md').write_text(f"""# Load the model from the private Sheet over the Web connector

The private Sheet, one CSV export URL per tab: the same links the load guide lists, loaded by one function instead of one paste per table. Loads all {N} tables of the model.

## Route and why

This route used to read the CSVs from `raw.githubusercontent.com`, one file per table in the repository. The exports are no longer committed: they are rebuilt by every run from the warehouse and mirrored into the private Sheet, because the two course files alone are 5.9 MB rewritten every day and git keeps every version forever. The repository now holds the history, the code, the site and the documents; the Sheet holds the {N} tables Power BI reads. This document therefore loads each tab from the Sheet's own export endpoint, which needs the account the Sheet is shared with and nothing else.

Power BI reads each tab with the Web connector. One function (`fnGet`) holds the URL and the CSV parsing, and {N} short queries call it with their own `gid`. `dashboard/powerbi-sheet-load.txt` has all {N + 1} blocks, generated from the gids in `reference/sheet_tabs.json` and the column types in the exports, so neither can drift. I did not use Get data > GitHub (it reads repository statistics, not file contents) or the contents API (60 requests an hour unauthenticated, and its run-time URLs cannot refresh in the service).

## Steps

**1.** Power BI Desktop, blank report. Open `dashboard/powerbi-sheet-load.txt` in a text editor.

**2.** Home > **Get data** > **Blank query**. In the editor: View > **Advanced Editor**, select all, delete, paste BLOCK 0 (`fnGet`), Done. Rename the query `fnGet`.

**3.** If a yellow bar asks for credentials: **Edit Credentials**, sign in as the account the Sheet is shared with (the owner), Connect (once). An unsigned request gets Google's sign-in page, not a file.

**4.** Home > New Source > Blank Query, Advanced Editor, paste BLOCK 1, Done, rename to the name in the block header. Repeat for blocks 2 to {N}. Names must match exactly: {names}.

**5.** Types are set in each block by column name (keys such as `country_iso2`, `skill_id`-free text keys and `source` stay Text, so Namibia, NA, is not read as empty). If you edit a block, keep referencing columns by name, never by position: columns are added between runs.

**6.** Right-click `fnGet` and turn **Enable load** off. Home > **Close & Apply** (`stg_course` is the slow one).

**7.** Check the row counts in Data view: {counts}.

**8.** Create the `Measures` table (Home > Enter data, name `Measures`). Then Model view > Manage relationships, delete every automatic one, and create:

{REL}

**9.** DAX query view: run `dashboard/measures.dax`, check against `docs/Page1-Numbers.md`, Update model with changes. The build steps are in `Page1-Build-Steps.md`.

To refresh later: Home > Refresh. The data tracks `main`; the files were last committed from the {headline.run_label()} run.

## Not verified

The M code has not been run in Power BI Desktop (no Power Query engine here), and "Blank query", "Enable load" and Manage relationships follow the ribbon from memory. If a block shows an error, send the message text.
""")
# dashboard doc patches
p = ROOT / 'docs' / 'Power-BI-Dashboard.md'; s = p.read_text()
a = s.index('### 3.3 Relationships'); b = s.index('### 3.4 The date table')
s = s[:a] + f"### 3.3 Relationships\n\nThe model has {N} tables and {len(RELS)} relationships. Every one is one to many, single direction, from the dimension to the mart, bridge or table that repeats its key.\n\n" + REL + """

Only if you also load the unpublished posting-level tables for the local measures: `dim_skill[skill_id]` to `fact_job_skill[skill_id]`, `stg_job[job_key]` to `fact_job_skill[job_key]`, `dim_source[source]` to `stg_job[source]`, `dim_country[country_iso2]` to `stg_job[country_iso2]`, `Date[Date]` to `stg_job[posted_at]`, all one to many, single direction.

""" + s[b:]
s = s.replace('1. Load the twenty tables, set the types, and add the relationships.', f'1. Load the {N} tables, set the types, and add the {len(RELS)} relationships.')
ADD_ROWS = ['| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |',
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
