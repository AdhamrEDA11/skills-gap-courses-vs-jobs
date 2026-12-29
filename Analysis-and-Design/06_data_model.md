# Data model

> Tables, relationships, definitions and naming rules of the SQL Server warehouse.

<!-- toc -->
**Contents**

- [Overview](#overview)
- [Layers](#layers)
- [Relationships](#relationships)
- [Definitions](#definitions)
- [Totals that agree and counts that are never added](#totals-that-agree-and-counts-that-are-never-added)
- [Naming](#naming)
- [Every stored day](#every-stored-day)

<!-- /toc -->

## Overview

The warehouse is a SQL Server database that exists for the length of a run (a service container on the runner). It is built by the SQL files in `sql/` and filled by the notebooks. Column-level definitions are in the data dictionary (`docs/reference/data_dictionary.md`), which is generated from the real tables, so it cannot disagree with the SQL.

## Layers

| Layer | SQL file | Objects |
|---|---|---|
| Raw | `sql/schema/00_raw.sql` | `raw`, `pull_log` in `data/raw.db`: verbatim API responses |
| Dimensions | `sql/schema/10_dimensions.sql` | `dim_skill` (from `reference/skill_dictionary.csv`), `dim_source`, `dim_employment_type`, `dim_work_mode`, `dim_country` (from `reference/employment_type_dim.csv` and `work_mode_dim.csv`, and `country_continent.csv` with the country lookup) |
| Staging | `sql/schema/11_staging.sql` | `stg_course`, `stg_job`: one row per course or posting |
| Facts | `sql/schema/12_facts.sql` | `fact_job_skill`, `fact_course_skill` (bridges), `fact_daily_snapshot`, `fact_family_path`, and the bridge `job_country` (a posting and each country it is placed in or lists) |
| Operations | `sql/schema/13_operations.sql` | `gate_results`, `pipeline_run` |
| Views | `sql/views/` | `v_job_current` (duplicates removed), `v_job_skill`, `v_course_skill` |
| Marts | `sql/marts/` | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_job_mix`, `mart_source_region`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country` |

## Relationships

| From | To | Cardinality |
|---|---|---|
| `dim_skill.skill_id` | `fact_job_skill.skill_id` | one to many |
| `dim_skill.skill_id` | `fact_course_skill.skill_id` | one to many |
| `stg_job.job_key` | `fact_job_skill.job_key` | one to many |
| `stg_course.course_key` | `fact_course_skill.course_key` | one to many |
| `dim_source.source` | `stg_job.source`, `stg_course.source` | one to many |
| `dim_country.country_iso2` | `job_country.country_iso2`, `stg_job.country_iso2` | one to many |
| `stg_job.job_key` | `job_country.job_key` | one to many |

<img src="diagrams/03-erd.png" alt="Entity relationship diagram: the dimensions, the two staging tables, the bridge fact tables, the views, the marts and the operations tables, with their keys and relationships">

<p class="cap">The warehouse as entities. Dimensions and staging tables carry the rows, the two bridge tables carry the skill links, and the views and marts read from them; the keys and cardinalities in the diagram are the ones enforced in section 3.</p>

<img src="../docs/assets/powerbi/model-diagram.svg" alt="The published model the Power BI report loads: every table and every relationship between them">
<p class="cap">The same warehouse as the report loads it: the data tables, the calculated Date table and every relationship between them, drawn from the contract rather than typed.</p>

<img src="../docs/assets/powerbi/new/model-full.png" alt="Every published table and the Date table at full size, one card per table with its columns">
<p class="cap">The model at full size, one card per table with its columns: the reference for anyone rebuilding the report by hand.</p>

## Definitions

| Term | Definition |
|---|---|
| Demand share | Postings with the skill divided by current postings. |
| Supply share | Courses with the skill divided by courses. |
| Gap index | Demand share divided by the larger of supply share and a small floor. |
| Family hiring volume | `mart_family_summary` uses only unfiltered feeds, so a family cannot be inflated by the queries used to collect skills. |
| `thin_coverage` | In `mart_family_skill_gap`: Set when fewer than a handful of courses in all collected catalogs mention the skill. |
| Current posting | A posting in `v_job_current`: duplicates removed (same `dedup_key`: company, title and country seen before). |
| Source link | Every row in `stg_*` keeps `source_name` and `source_url`; gate G8 fails the run otherwise. |

## Totals that agree and counts that are never added

Every table that totals current postings must give the same number as `v_job_current`: `mart_family_summary`, `mart_source_region`, `mart_source_family`, `mart_job_mix`, `mart_country_coverage` and the job rows of the latest `fact_daily_snapshot`. Placed postings plus postings not placed equal the current postings, and the single-country rows of `job_country` equal `mart_country_reach.single_jobs` and `mart_country_summary.jobs`. Course totals agree between `stg_course`, `mart_skill_gap` and the snapshot.

These counts count one posting more than once, so they must never be added to a posting total or to each other:

| Count | Why it repeats a posting |
|---|---|
| `listed_country_mentions` in `mart_country_reach` | A posting that lists several countries is counted once for every country it names. |
| `job_country` row count | One row per posting and country, so a multi-country posting has several rows. Only rows with relation `named` or `place` are one per posting. |
| `fact_job_skill` row count | One row per posting and skill, so a posting counts once for each skill it mentions. |
| `mart_skill_gap.jobs` and the other `jobs` columns by skill | A posting appears under every skill it mentions; divide by the matching total, never sum. |
| `jobs_unfiltered_feed` in `mart_family_summary` | A subset (unfiltered feeds only) of `jobs_all_sources`; the two are different samples. |

`pipeline/warehouse/verify_model.py` checks all of this after the marts are built (keys, references, the bridge, joins on keys and totals), writes the result to `data/exports/model_verification.csv`, and stops the run if any check fails.

## Naming

| Prefix | Use |
|---|---|
| `dim_` | Dimensions |
| `stg_` | Staging tables |
| `fact_` | Facts and bridge tables |
| `v_` | Views |
| `mart_` | Marts |

SQL files are numbered by layer, and each starts with a header comment that says what it builds and what it depends on.

## Every stored day

The pages answer for one day. `data/exports/` holds the latest run only, so a model built from it can describe today and nothing else: every mart is one snapshot and a Date filter has nothing to cut. The marts and facts are therefore read from `data/history/`, where each table keeps one block of rows per run date with `run_date` as the first column.

- **Which tables.** The published marts and facts the pages plot, plus `skill_daily`. The list is `HISTORY_TABLES` in `pipeline/warehouse/model_rels.py`, and the loader, the store and the guard all read it there.
- **Relationships.** Each of those tables is related to `Date[Date]` on `run_date`, so a date filter reaches the rows of that day. `pipeline_run` stays unrelated: it is a run log read from the latest export.
- **One day at a time.** With no date selected the tables hold every stored day at once, so a measure that reads one would add them together. Every such measure is pinned to `[Run Date]`: the selected date, or the newest stored run when nothing is selected. The pin is written into `dashboard/measures-model.dax`; the measure text this document prints is the authored expression.
- **What is not stored.** `stg_course` (by far the largest table of a run; the course numbers on the pages come from the marts), the dimensions (reference data, one row per member), and every posting-level table.
- **Size and retention.** One run of the stored set is small once compressed, and it splits unevenly: the run logs and the summary marts are a fraction of it, and almost all of it is the drill tables (`mart_family_skill_gap`, `mart_country_skill_gap`, `mart_source_family_skill`, `fact_course_skill`). Retention follows that split rather than one number. The run logs and the summary marts keep 365 run dates, 22 MB of working tree, so a date filter on the numbers the pages plot reaches back a year. The four drill tables keep 14, 15 MB, because a year of them alone would be 419 MB. The folder is 38 MB rather than the 441 MB a year of everything would take, and the 90-day workflow artifact holds a second copy. The two windows are `KEEP_DAYS` and `KEEP_DAYS_HEAVY` in `pipeline/warehouse/history_tables.py`, and `history_tables.windows()` states them in words on the site.
- **What a day must be to be kept.** Its columns must match today's export, or differ only by a rename listed in `RENAMES`, and its gap index must still recompute from jobs and courses at the same floor. A day built by another rule is skipped rather than mixed in: two definitions on one axis are worse than a shorter series. `python pipeline/warehouse/history_tables.py --backfill` rebuilds from the daily commits already in git and reports what it skipped.
- **Checks.** `pipeline/warehouse/model_guard.py`, group "Stored days": every history table present with `run_date` first, every date real, every table related to Date, the newest stored day equal to the run date of the exports, no stored day the Date table cannot reach, the retention cut respected, and every stored day's gap index recomputed from its own inputs.
