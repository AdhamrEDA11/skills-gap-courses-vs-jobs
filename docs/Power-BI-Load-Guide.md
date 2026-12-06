# Load the data into Power BI Desktop

The model has 28 tables and 28 relationships (diagram: `docs/assets/powerbi/new/model-full.png`; list: `pipeline/model_rels.py`). This guide loads all 28 from the published CSV files: 15 of them from `data/history`, one block of rows per run date with `run_date` first, and the rest from `data/exports`. The agreed route for Adham is the private Google Sheet, whose tabs carry the same names, columns, types and rows: the 15 history tabs hold every stored run date with `run_date` in column A, so a Date slicer there filters real days, not one day repeated. The types and relationships below are identical for either source.

**Not published:** `stg_job` and `fact_job_skill` (posting-level, git-ignored). The 161 core measures need only the 28 tables here. The measures in `dashboard/measures-local.dax` need the unpublished ones and wait for a local pipeline run.

## The private Google Sheet, tab by tab

Adham loads from one spreadsheet: **Skills Gap exports (private, Power BI source)**, id `1IjUkbZ5VbUmZ9WPsgn9DM9rMNzoSMrxsj8gJTh7Dya0`.

**Sharing, checked on 6 December 2026.** The file carries two permissions and no link sharing: his own Google account (`adhashmax@gmail.com`) as owner, and the pipeline's service account (`sheets-sync@skills-gap-pipeline.iam.gserviceaccount.com`) as an editor, which is what writes the daily rows. No other person has access, and the check is made the honest way: an unauthenticated request for a tab's export URL is refused, so the id above opens nothing on its own and only a browser already signed in as one of those two can read a tab. The id is in this public repository because that is what makes the links below work for him, and it grants nobody anything.

15 of the tabs hold every stored run date in column A (`run_date`), one block of rows per day, and the sync adds a block each day. The other 13 hold a single snapshot of a reference table or the run log.

Every tab is one of the 28 tables and keeps a fixed `gid`. The CSV for one tab is the spreadsheet's export endpoint with that `gid`:

`https://docs.google.com/spreadsheets/d/1IjUkbZ5VbUmZ9WPsgn9DM9rMNzoSMrxsj8gJTh7Dya0/export?format=csv&gid=<gid>`

So `dim_source` is `https://docs.google.com/spreadsheets/d/1IjUkbZ5VbUmZ9WPsgn9DM9rMNzoSMrxsj8gJTh7Dya0/export?format=csv&gid=1845167303`, and every other tab is the same line with its own `gid` from this table:

| Tab, and the query name to give it | gid | the end of its URL, after the spreadsheet id |
|---|---|---|
| `dim_source` | 1845167303 | `/export?format=csv&gid=1845167303` |
| `dim_catalog` | 919550141 | `/export?format=csv&gid=919550141` |
| `dim_skill` | 1265469782 | `/export?format=csv&gid=1265469782` |
| `dim_role_family` | 236023431 | `/export?format=csv&gid=236023431` |
| `dim_country_region` | 328244919 | `/export?format=csv&gid=328244919` |
| `dim_source_region` | 38572716 | `/export?format=csv&gid=38572716` |
| `dim_country` | 1061588660 | `/export?format=csv&gid=1061588660` |
| `dim_employment_type` | 1049556471 | `/export?format=csv&gid=1049556471` |
| `dim_work_mode` | 877921447 | `/export?format=csv&gid=877921447` |
| `stg_course` | 963933383 | `/export?format=csv&gid=963933383` |
| `dim_course` | 2033853995 | `/export?format=csv&gid=2033853995` |
| `fact_course_skill` | 1593482502 | `/export?format=csv&gid=1593482502` |
| `fact_family_path` | 692031597 | `/export?format=csv&gid=692031597` |
| `mart_skill_gap` | 1832838761 | `/export?format=csv&gid=1832838761` |
| `mart_family_summary` | 124087293 | `/export?format=csv&gid=124087293` |
| `mart_family_skill_gap` | 466718168 | `/export?format=csv&gid=466718168` |
| `mart_source_family` | 371617997 | `/export?format=csv&gid=371617997` |
| `mart_source_family_skill` | 848504264 | `/export?format=csv&gid=848504264` |
| `mart_source_country` | 1406630767 | `/export?format=csv&gid=1406630767` |
| `mart_source_region` | 1387207448 | `/export?format=csv&gid=1387207448` |
| `mart_country_summary` | 748983436 | `/export?format=csv&gid=748983436` |
| `mart_country_skill_gap` | 1820769705 | `/export?format=csv&gid=1820769705` |
| `mart_country_coverage` | 129981209 | `/export?format=csv&gid=129981209` |
| `mart_country_reach` | 190983482 | `/export?format=csv&gid=190983482` |
| `mart_job_mix` | 2085486099 | `/export?format=csv&gid=2085486099` |
| `gate_results` | 1317453496 | `/export?format=csv&gid=1317453496` |
| `pipeline_run` | 585333701 | `/export?format=csv&gid=585333701` |
| `skill_daily` | 1155179665 | `/export?format=csv&gid=1155179665` |

To load this way: Get data > **Web**, paste a URL, then name the query, set the types and check the row counts exactly as in steps 4 and 5. Power BI Desktop asks for credentials on the first call; the sheet is private, so sign in with the account above. An unsigned request gets Google's sign-in page (HTTP 401), which is how the pattern was checked on 6 December 2026: the URL is right, and it is not open.

If the Web connector will not authenticate, open the same URL in the browser, which downloads the CSV, and load that file with Text/CSV. If a `gid` ever looks wrong, click the tab in the browser: its `gid` is the number after `#gid=` in the address bar, and a tab that is deleted and recreated gets a new one.

## Steps

**1.** Put the 28 CSV files in one folder (or load the same tables straight from the private Google Sheet, tab by tab, with the links above, or use `Power-BI-GitHub-Load.md`). Power BI stores the path, so do not move the folder later.

**2.** Power BI Desktop, blank report, Home > **Get data** > **Text/CSV** > pick a file > **Transform Data** (not Load). Keep File Origin 65001 UTF-8, Delimiter Comma, Data Type Detection **Based on entire dataset**.

**3.** Repeat for every file. Name each query exactly as the file without `.csv`: `dim_source`, `dim_catalog`, `dim_skill`, `dim_role_family`, `dim_country_region`, `dim_source_region`, `dim_country`, `dim_employment_type`, `dim_work_mode`, `stg_course`, `dim_course`, `fact_course_skill`, `fact_family_path`, `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country`, `mart_source_region`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_job_mix`, `gate_results`, `pipeline_run`, `skill_daily`.

**4.** Set types in Power Query by column name, not position. Everything not listed stays Text (including every key: `source`, `source_id`, `course_key`, `country_iso2`, `role_family`, `region_group`, `employment_type_std`, `work_mode`). Whole number, decimal or date as follows; blanks stay blank (null):

| Table | Columns that are not Text (Whole number for counts and 0/1 flags and ids, Decimal for shares and ratings, Date for dates, Date/Time for `run_ts`) |
|---|---|
| `dim_skill` | `skill_id`, `is_soft_skill` |
| `dim_role_family` | `is_unclassified` |
| `dim_employment_type` | `sort_order` |
| `dim_work_mode` | `sort_order` |
| `stg_course` | `duration_hours`, `price_usd`, `is_free`, `rating`, `popularity_count`, `popularity_score`, `last_modified`, `year_taught`, `has_prerequisites`, `collected_at`, `next_run_year` |
| `dim_course` | `is_free`, `first_seen_run`, `last_seen_run`, `in_current_run` |
| `fact_course_skill` | `run_date`, `skill_id` |
| `fact_family_path` | `run_date`, `step`, `hours`, `covered_after`, `required` |
| `mart_skill_gap` | `run_date`, `skill_id`, `is_soft_skill`, `jobs`, `denominator_jobs`, `demand_share`, `courses`, `denominator_courses`, `supply_share`, `gap_index` |
| `mart_family_summary` | `run_date`, `jobs_all_sources`, `jobs_unfiltered_feed`, `share_of_unfiltered_feed`, `jobs_himalayas_feed`, `share_of_himalayas_feed`, `usd_salary_jobs` |
| `mart_family_skill_gap` | `run_date`, `skill_id`, `is_soft_skill`, `jobs`, `family_jobs`, `demand_share`, `courses`, `supply_share`, `gap_index`, `thin_coverage` |
| `mart_source_family` | `run_date`, `jobs` |
| `mart_source_family_skill` | `skill_id`, `jobs` |
| `mart_source_country` | `run_date`, `jobs` |
| `mart_source_region` | `run_date`, `jobs` |
| `mart_country_summary` | `run_date`, `jobs`, `named_jobs`, `place_jobs`, `share_of_placed_jobs`, `share_of_all_jobs` |
| `mart_country_skill_gap` | `run_date`, `skill_id`, `is_soft_skill`, `jobs`, `country_jobs`, `demand_share`, `courses`, `supply_share`, `gap_index`, `thin_coverage` |
| `mart_country_coverage` | `run_date`, `jobs` |
| `mart_country_reach` | `run_date`, `single_jobs`, `listed_country_mentions` |
| `mart_job_mix` | `run_date`, `jobs` |
| `gate_results` | `run_date`, `passed` |
| `pipeline_run` | `run_date`, `requests`, `records_raw`, `records_clean` |
| `skill_daily` | `run_date`, `skill_id`, `jobs`, `denominator_jobs`, `demand_share`, `courses`, `denominator_courses`, `supply_share`, `job_sources_ok`, `job_sources_total` |

`skill_id` is a Whole number in every table that has it. Dates are ISO (`YYYY-MM-DD`); set them as Date. `run_ts` in `pipeline_run` is the run's UTC instant (`YYYY-MM-DDTHH:MM:SSZ`); set it as Date/Time with UTC, and keep `run_date` as the Date column the Date table relates to.

**5.** Home > **Close & Apply**. Compare the row counts in Data view: `dim_source` 12, `dim_catalog` 4, `dim_skill` 181, `dim_role_family` 15, `dim_country_region` 3, `dim_source_region` 5, `dim_country` 235, `dim_employment_type` 8, `dim_work_mode` 4, `stg_course` 8,012, `dim_course` 8,013, `fact_course_skill` 38,203, `fact_family_path` 81, `mart_skill_gap` 905, `mart_family_summary` 30, `mart_family_skill_gap` 4,598, `mart_source_family` 411, `mart_source_family_skill` 8,629, `mart_source_country` 516, `mart_source_region` 105, `mart_country_summary` 217, `mart_country_skill_gap` 8,821, `mart_country_coverage` 168, `mart_country_reach` 466, `mart_job_mix` 140, `gate_results` 220, `pipeline_run` 12, `skill_daily` 905.

**6.** Create the empty `Measures` table (Home > Enter data, column `x`, name `Measures`).

**7.** Model view > Manage relationships: delete everything Power BI auto-created, then create exactly these:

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

**8.** DAX query view: run `dashboard/measures.dax`, check the results against `docs/Page1-Numbers.md`, then Update model with changes.

**9.** Build the page with `Page1-Build-Steps.md`.

## If a step fails

- **A country is missing and Namibia has no data:** `country_iso2` was typed so NA became null. Set it to Text and refresh.
- **Numbers repeat or are too big:** a relationship you did not create is active. Delete it.
- **A slicer changes nothing:** see `docs/Model-Slicers.md`. Some pairs are blank by design and say why in the Scope Note measure.
- **DAX errors on a table or column name:** the query name differs from the file name.

## Not checked

The DAX and the Power Query steps have not been run in Power BI Desktop (no engine here). The type and relationship tables are generated from the exports and `pipeline/model_rels.py`. Button names follow the current ribbon from memory. The Sheet's id, tab names, gids and sharing were read live from the file on 6 December 2026; the CSV links themselves were only checked to the point of an unsigned request (HTTP 401), not loaded from Power BI.
