# Load the model from the public repository over the Web connector

One CSV per table at `https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/data/published/<table>.csv` or `https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/data/history/<table>.csv`, plus `manifest.json` in `data/published`, loaded by two functions instead of one paste per table. Loads all 34 tables of the model.

## Route and why

The model reads the published aggregate files in this repository, on `main`, through the Web connector. There is no sign-in, no credential and no gateway: the files are public, the base URL is a literal, and `Web.Contents` is given each file name through `RelativePath`, so the data source is static and the Power BI service refreshes it as it is. A URL built by joining strings would be a dynamic data source, which the service refuses to refresh.

What is published is an index, not the material. A course row carries its key, title, provider, link, licence and the numeric fields; no description, body, summary or other long free-text column leaves the warehouse. `SOURCES-AND-TERMS.md` states that rule in those words. The posting-level files are not published at all.

`manifest.json` carries `run_date`, `generated_at` and, for every table, its `rows` and `sha256`. The model loads it as `published_manifest`, so the report can show the day the files actually carry and count any table that arrived empty, instead of loading a stale or half-written day without a word.

Power BI reads each file with the Web connector. Two functions hold the two base URLs and the CSV parsing (`fnGet` for `data/published`, `fnGetHistory` for `data/history`), and 33 short queries call the right one with their table name. Two folders, because the marts and the facts are already committed in `data/history` and are not copied a second time. `dashboard/powerbi-sheet-load.txt` has all 36 blocks, generated from the table list and the column types in the exports, so neither can drift. I did not use Get data > GitHub (it reads repository statistics, not file contents) or the contents API (60 requests an hour unauthenticated, and its run-time URLs cannot refresh in the service).

## Steps

**1.** Power BI Desktop, blank report. Open `dashboard/powerbi-sheet-load.txt` in a text editor.

**2.** Home > **Get data** > **Blank query**. In the editor: View > **Advanced Editor**, select all, delete, paste BLOCK 0 (`fnGet`), Done. Rename the query `fnGet`. Do the same with BLOCK 1 and name it `fnGetHistory`.

**3.** No credentials step. The files are public: if a yellow bar appears, choose Anonymous and Connect, and nothing else is asked for.

**4.** Home > New Source > Blank Query, Advanced Editor, paste BLOCK 2, Done, rename to the name in the block header. Repeat for blocks 3 to 34. Names must match exactly: `dim_source`, `dim_catalog`, `dim_skill`, `dim_role_family`, `dim_country_region`, `dim_source_region`, `dim_country`, `dim_employment_type`, `dim_work_mode`, `stg_course`, `dim_course`, `fact_course_skill`, `fact_family_path`, `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country`, `mart_source_region`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_job_mix`, `gate_results`, `pipeline_run`, `skill_daily`, `course_day`, `mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`.

**5.** Types are set in each block by column name (keys such as `country_iso2`, `skill_id`-free text keys and `source` stay Text, so Namibia, NA, is not read as empty). If you edit a block, keep referencing columns by name, never by position: columns are added between runs.

**6.** Paste the last block, `published_manifest`, and rename it exactly that. Right-click `fnGet` and turn **Enable load** off. Home > **Close & Apply** (`stg_course` is the slow one).

**7.** Check the row counts in Data view: `dim_source` {{rows:dim_source|}}, `dim_catalog` {{rows:dim_catalog|}}, `dim_skill` {{rows:dim_skill|}}, `dim_role_family` {{rows:dim_role_family|}}, `dim_country_region` {{rows:dim_country_region|}}, `dim_source_region` {{rows:dim_source_region|}}, `dim_country` {{rows:dim_country|}}, `dim_employment_type` {{rows:dim_employment_type|}}, `dim_work_mode` {{rows:dim_work_mode|}}, `stg_course` {{rows:stg_course|}}, `dim_course` {{rows:dim_course|}}, `fact_course_skill` {{rows:fact_course_skill|}}, `fact_family_path` {{rows:fact_family_path|}}, `mart_skill_gap` {{rows:mart_skill_gap|}}, `mart_family_summary` {{rows:mart_family_summary|}}, `mart_family_skill_gap` {{rows:mart_family_skill_gap|}}, `mart_source_family` {{rows:mart_source_family|}}, `mart_source_family_skill` {{rows:mart_source_family_skill|}}, `mart_source_country` {{rows:mart_source_country|}}, `mart_source_region` {{rows:mart_source_region|}}, `mart_country_summary` {{rows:mart_country_summary|}}, `mart_country_skill_gap` {{rows:mart_country_skill_gap|}}, `mart_country_coverage` {{rows:mart_country_coverage|}}, `mart_country_reach` {{rows:mart_country_reach|}}, `mart_job_mix` {{rows:mart_job_mix|}}, `gate_results` {{rows:gate_results|}}, `pipeline_run` {{rows:pipeline_run|}}, `skill_daily` {{rows:skill_daily|}}, `course_day` {{rows:course_day|}}. These are the row counts of the files the model loads, counted from this run's own output: this run's exports in `data/exports`, which the publish step writes into `data/published`, and the stored history in `data/history`, which is why a history table's count is every stored day and not this run's rows; the `published_manifest` table is the authority on what the files carry now, and `stg_course` carries the providers on the publish switch only, so its count is smaller than a full market run, and `dim_course` carries every course key with `metadata_published` = 0 where the attributes are not published. The four course aggregates (`mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`) are built by the publisher, not exported, so their counts are not typed here: `published_manifest` lists them with the rows they arrived with, and a zero there is a half-written day.

**8.** Create the `Measures` table (Home > Enter data, name `Measures`). Then Model view > Manage relationships, delete every automatic one, and create:

| From (one side) | To (many side) | Cardinality | Cross filter | State |
|---|---|---|---|---|
| `dim_skill[skill_id]` | `mart_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single | Active |
| `dim_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_family_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_country_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_skill_gap[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_summary[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_source_family[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `fact_family_path[role_family]` | One to many | Single | Active |
| `dim_course[course_key]` | `fact_family_path[course_key]` | One to many | Single | Active |
| `dim_catalog[source]` | `stg_course[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_family[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_region[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many | Single | Active |
| `dim_source[source]` | `gate_results[source]` | One to many | Single | Active |
| `dim_country_region[region_group]` | `dim_country[region_group]` | One to many | Single | Active |
| `dim_source_region[region_group]` | `mart_source_region[region_group]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_reach[country_iso2]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_skill_gap[country_iso2]` | One to many | Single | Active |
| `dim_employment_type[employment_type_std]` | `mart_job_mix[employment_type_std]` | One to many | Single | Active |
| `dim_work_mode[work_mode]` | `mart_job_mix[work_mode]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `skill_daily[skill_id]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_family_skill[source]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_source_family_skill[role_family]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_source_family_skill[skill_id]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_country[source]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_source_country[country_iso2]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_provider[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_level[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_hours[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_provider_skill[source]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_course_provider_skill[skill_id]` | One to many | Single | Active |

That is 33 relationships between the 34 data tables, plus the 18 the Date table adds, 51 in all, each one to many, single direction, all active. The four course aggregates take no Date relationship: they are rebuilt every run and carry no `run_date`. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` filters `dim_country` only; `dim_source_region` (including Worldwide) filters `mart_source_region` only. `dim_catalog` (the course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related to a dimension:** `pipeline_run` is a run log with its own `source` column, and its only relationship is the Date table's, so a selected day shows that day's sources. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

**Rules for Power Query:** reference columns by name, never by position (columns are added between runs; `level_raw` was added to `stg_course`). Keep `country_iso2` as Text: the code NA is Namibia. Do not add null-replacement steps to key columns.

**9.** DAX query view: run `dashboard/measures-model.dax`, check against the live dashboard (`Dashboard/Skills-Gap-Interactive.html`), Update model with changes. The build steps are in `Page1-Build-Steps.md`.

To refresh later: Home > Refresh. The data tracks `main`, so a refresh picks up the newest published day; `[Stale Days]` on the model says whether the files are behind the warehouse.

## Not verified

The M code has not been run in Power BI Desktop (no Power Query engine here), and "Blank query", "Enable load" and Manage relationships follow the ribbon from memory. If a block shows an error, send the message text.
