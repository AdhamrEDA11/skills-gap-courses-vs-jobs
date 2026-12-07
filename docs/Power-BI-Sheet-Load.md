# Load the model from the private Sheet over the Web connector

The private Sheet, one CSV export URL per tab: the same links the load guide lists, loaded by one function instead of one paste per table. Loads all 28 tables of the model.

## Route and why

This route used to read the CSVs from `raw.githubusercontent.com`, one file per table in the repository. The exports are no longer committed: they are rebuilt by every run from the warehouse and mirrored into the private Sheet, because the two course files alone are 5.9 MB rewritten every day and git keeps every version forever. The repository now holds the history, the code, the site and the documents; the Sheet holds the 28 tables Power BI reads. This document therefore loads each tab from the Sheet's own export endpoint, which needs the account the Sheet is shared with and nothing else.

Power BI reads each tab with the Web connector. One function (`fnGet`) holds the URL and the CSV parsing, and 28 short queries call it with their own `gid`. `dashboard/powerbi-sheet-load.txt` has all 29 blocks, generated from the gids in `reference/sheet_tabs.json` and the column types in the exports, so neither can drift. I did not use Get data > GitHub (it reads repository statistics, not file contents) or the contents API (60 requests an hour unauthenticated, and its run-time URLs cannot refresh in the service).

## Steps

**1.** Power BI Desktop, blank report. Open `dashboard/powerbi-sheet-load.txt` in a text editor.

**2.** Home > **Get data** > **Blank query**. In the editor: View > **Advanced Editor**, select all, delete, paste BLOCK 0 (`fnGet`), Done. Rename the query `fnGet`.

**3.** If a yellow bar asks for credentials: **Edit Credentials**, sign in as the account the Sheet is shared with (the owner), Connect (once). An unsigned request gets Google's sign-in page, not a file.

**4.** Home > New Source > Blank Query, Advanced Editor, paste BLOCK 1, Done, rename to the name in the block header. Repeat for blocks 2 to 28. Names must match exactly: `dim_source`, `dim_catalog`, `dim_skill`, `dim_role_family`, `dim_country_region`, `dim_source_region`, `dim_country`, `dim_employment_type`, `dim_work_mode`, `stg_course`, `dim_course`, `fact_course_skill`, `fact_family_path`, `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country`, `mart_source_region`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_job_mix`, `gate_results`, `pipeline_run`, `skill_daily`.

**5.** Types are set in each block by column name (keys such as `country_iso2`, `skill_id`-free text keys and `source` stay Text, so Namibia, NA, is not read as empty). If you edit a block, keep referencing columns by name, never by position: columns are added between runs.

**6.** Right-click `fnGet` and turn **Enable load** off. Home > **Close & Apply** (`stg_course` is the slow one).

**7.** Check the row counts in Data view: `dim_source` 12, `dim_catalog` 4, `dim_skill` 181, `dim_role_family` 15, `dim_country_region` 3, `dim_source_region` 5, `dim_country` 235, `dim_employment_type` 8, `dim_work_mode` 4, `stg_course` 8,012, `dim_course` 8,013, `fact_course_skill` 45,844, `fact_family_path` 123, `mart_skill_gap` 1,086, `mart_family_summary` 45, `mart_family_skill_gap` 6,938, `mart_source_family` 515, `mart_source_family_skill` 9,037, `mart_source_country` 790, `mart_source_region` 132, `mart_country_summary` 330, `mart_country_skill_gap` 13,540, `mart_country_coverage` 211, `mart_country_reach` 699, `mart_job_mix` 175, `gate_results` 336, `pipeline_run` 12, `skill_daily` 1,086.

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

That is 28 relationships over 28 tables, all one to many, single direction, all active. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` (3 values) filters `dim_country` only; `dim_source_region` (5 values, including Worldwide) filters `mart_source_region` only. `dim_catalog` (the 4 course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related on purpose:** `pipeline_run` is a stand-alone run log with its own `source` column. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

**Rules for Power Query:** reference columns by name, never by position (columns are added between runs; `level_raw` was added to `stg_course`). Keep `country_iso2` as Text: the code NA is Namibia. Do not add null-replacement steps to key columns.

**9.** DAX query view: run `dashboard/measures.dax`, check against `docs/Page1-Numbers.md`, Update model with changes. The build steps are in `Page1-Build-Steps.md`.

To refresh later: Home > Refresh. The data tracks `main`; the files were last committed from the 7 Dec 2026 run.

## Not verified

The M code has not been run in Power BI Desktop (no Power Query engine here), and "Blank query", "Enable load" and Manage relationships follow the ribbon from memory. If a block shows an error, send the message text.
