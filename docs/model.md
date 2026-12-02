# Data model

SQLite warehouse `data/warehouse.db`, built by the SQL in `sql/` and filled by the notebooks. Column-level definitions: `docs/data-dictionary.md` (generated from the real tables).

## Layers
| Layer | SQL | Objects |
|---|---|---|
| Raw | `sql/schema/00_raw.sql` | `raw`, `pull_log` in `data/raw.db` (verbatim API responses) |
| Dimensions | `sql/schema/10_dimensions.sql` | `dim_skill` (from `reference/skill_dictionary.csv`), `dim_source` |
| Staging | `sql/schema/11_staging.sql` | `stg_course`, `stg_job` (one row per course / posting) |
| Facts | `sql/schema/12_facts.sql` | `fact_job_skill`, `fact_course_skill` (bridge tables), `fact_daily_snapshot`, `fact_family_path` |
| Operations | `sql/schema/13_operations.sql` | `gate_results`, `pipeline_run` |
| Views | `sql/views/` | `v_job_current` (duplicates removed: same company and title seen in another source), `v_job_skill`, `v_course_skill` |
| Marts | `sql/marts/` | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap` |

## Relationships
`dim_skill.skill_id` 1-* `fact_job_skill.skill_id` and `fact_course_skill.skill_id`; `stg_job.job_key` 1-* `fact_job_skill.job_key`; `stg_course.course_key` 1-* `fact_course_skill.course_key`; `dim_source.source` 1-* `stg_job.source` and `stg_course.source`.

## Definitions
- Demand share = postings with the skill / current postings. Supply share = courses with the skill / courses.
- Gap index = demand share / max(supply share, 0.5%).
- Family hiring volume (`mart_family_summary`) uses only unfiltered feeds, so a family cannot be inflated by the queries used to collect skills.
- `thin_coverage` (in `mart_family_skill_gap`): 1 when fewer than 5 courses in all collected catalogs mention the skill.
- Every row in `stg_*` keeps `source_name` and `source_url`; gate G8 fails the run otherwise.

## Naming
`dim_` dimensions, `stg_` staging, `fact_` facts and bridges, `v_` views, `mart_` marts. SQL files are numbered by layer and each starts with a header comment (what it builds, what it depends on).
