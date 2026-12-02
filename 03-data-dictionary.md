# Data dictionary (warehouse.db)

Every fact table carries `source_name` and `source_url` (the page of the original course or posting) and `collected_at`.

| Table | Grain | Key columns |
|---|---|---|
| dim_source | one row per source | source, kind (course/job), source_name, source_url, license_terms, access |
| stg_course | one course/module/path | course_key (source:id), title, description, provider, level, duration_hours, language, certificate, price_usd, is_free, rating, popularity, last_modified, year_taught, instructors, has_prerequisites, topics, source_name, source_url |
| stg_job | one posting | job_key, title, company, posted_at, expires_at, seniority, employment_type, location, region_group, salary_min/max, currency, salary_period, category, tags, description, role_family, is_data_job, is_duplicate, is_active, source_name, source_url |
| dim_skill | one skill | skill_id, skill, family |
| fact_job_skill / fact_course_skill | posting/course x skill | dictionary match in title, description and tags/topics |
| mart_skill_gap | skill | jobs, demand_share, courses, supply_share, gap_index |
| mart_skill_gap_role | role x skill | same, within one role family |
| fact_role_path | role x step | greedy course path, skills added per step, link |
| fact_daily_snapshot | run_date x entity | one row per entity per run (history for trends) |
| gate_results, pipeline_run | per run | gate outcomes, requests and rows per source |

Depth fields are filled only where a source exposes them: instructors, prerequisites, language, price, certificate type (MITx Online, MIT Learn); duration, level, rating, popularity, roles, products (Microsoft Learn); seniority, salary, expiry (Himalayas, Jobicy). Missing values stay NULL, never estimated.

## Cleaning rules
R1 drop rows with an empty title (count logged). R2 strip HTML from descriptions. R3 MIT Learn: keep free courses only, drop videos/documents/podcasts. R4 dates to ISO UTC. R5 mark cross-source duplicate postings (same company + title) and exclude them from counts. R6 salary kept in the posted currency and period; only USD annual postings are averaged. R7 postings with an expiry date in the past are inactive. R8 region group derived from the source's own location text. R9 skill matching by word-boundary dictionary.
