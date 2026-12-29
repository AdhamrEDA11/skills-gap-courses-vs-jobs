# Requirements

> What the system must do, what it must do well, and where each requirement is satisfied and checked.

<!-- toc -->
**Contents**

- [How to read this document](#how-to-read-this-document)
- [Functional requirements](#functional-requirements)
- [Non-functional requirements](#non-functional-requirements)
- [Traceability](#traceability)

<!-- /toc -->

## How to read this document

<img src="../../Analysis-and-Design/diagrams/06-use-case.png" alt="Use case diagram: the learner, the analyst, the maintainer and the automation, and the cases each one drives">

<p class="cap">Who the system serves and what each one drives. The four actors on the outside are the ones the requirements are written for; the cases on the inside are what the functional requirements below make testable.</p>

Each requirement has an identifier, a statement that can be tested, the place in the repository that satisfies it, and the check that proves it. A requirement with no check is a wish, so none are listed without one. The checks are the gate results in `gate_results`, the tests in `tests/test_pipeline.py`, or a query that returns a known count.

## Functional requirements

| ID | The system must | Where it is satisfied, and what checks it |
|---|---|---|
| FR-01 | Collect postings from the public job-board APIs and the employer career boards, paged, with a delay between requests, a stop on HTTP 403, and a capped retry with backoff before a 429 ends the pull | `notebooks/01_collect.ipynb`. Checked by `pipeline_run` has a row per source with a status; gate G1 requires rows loaded above zero |
| FR-02 | Collect free course metadata from the public catalogs | `01_collect.ipynb`, `02_clean_load.ipynb`. Checked by Gate G1 per course source |
| FR-03 | Keep every raw response with the URL it came from and the run date | `raw` table in `data/raw.db`. Checked by Every staging row traces to a raw row through its source and source id |
| FR-04 | Turn HTML descriptions into plain text | `txt()` in `02_clean_load.ipynb`. Checked by Descriptions in `stg_course` and `stg_job` carry no markup |
| FR-05 | Keep the source name and source URL on every staging row | `stg_job`, `stg_course`. Checked by Gate G8, `test_every_row_has_source` |
| FR-06 | Assign one role family to every posting: one of the named families, or Other / unclassified when no rule matches | `classify()` in `02_clean_load.ipynb`. Checked by Gate G7, `test_every_job_has_one_family` |
| FR-07 | Mark postings that are data roles by title | `role()` in `02_clean_load.ipynb`, `stg_job.data_role`. Checked by `is_data_job` counts appear in the family summary |
| FR-08 | Detect the same posting on two sources by company, title and country (`dedup_key`) | Duplicate block in `02_clean_load.ipynb`, `stg_job.is_duplicate`. Checked by Gate G12 (`dedup_key` set, unique among current postings, every duplicate points at a kept posting), `test_dim_country_bridge_and_dedup_key`, `test_family_counts_add_up` |
| FR-09 | Exclude duplicates and expired postings from current figures, keep them in staging | `v_job_current`, `stg_job.is_active`. Checked by Gate G4 on future dates; the current count is reproducible from the view |
| FR-10 | Match skills on both sides against one dictionary of alias patterns | `notebooks/03_skills.ipynb`, `dim_skill`. Checked by Gate G6, `test_skill_matching` |
| FR-11 | Build the skill gap, family summary, family skill gap, country, source and job-mix marts and the family path | `sql/marts/`, `notebooks/05_marts.ipynb`. Checked by Row counts per mart are recorded in the data dictionary |
| FR-12 | Rank a short path of courses per family by the number of new skills each adds | `fact_family_path`. Checked by Every family with courses has a path; steps start at 1 and are unbroken |
| FR-13 | Write a daily snapshot and one history block per day | `fact_daily_snapshot`, `data/history/skill_daily.csv`. Checked by `test_history_has_one_block_per_day` |
| FR-14 | Run the quality gates and stop the run before publication on any failure | `notebooks/04_quality_gates.ipynb`. Checked by Gate results table; `test_no_failed_gates` |
| FR-15 | Publish the project page, the interactive dashboard and a sources page, and build every PDF from markdown | `notebooks/06_site_and_docs.ipynb`, `pipeline/docs/build_docs.py`. Checked by The site folder holds every page; `docs.yml` fails if any document produces no PDF |
| FR-16 | Export the CSVs the Power BI report and the poster read, keep the private Sheet mirror current, and keep every export and every job-level file out of the repository | `data/published/`, `data/exports/`, `.gitignore`, the Sheet sync. Checked by `git ls-files data/exports` printing nothing |
| FR-17 | Run the whole pipeline from one entry point, all stages or a range | `pipeline/ops/run.py`. Checked by running a range of stages through `pipeline/ops/run.py` |
| FR-18 | Skip a run when the history already holds today, with a documented override | `already_refreshed()` in `pipeline/ops/run.py`. Checked by `test_same_day_guard` |
| FR-19 | Record what each source returned and whether it failed | `pipeline_run`. Checked by one row per source, with requests, raw records and clean rows |
| FR-20 | Resolve one country per posting from its location text, from committed lookups, and say how it was found or why it was not | `pipeline/collect/geo.py`, `reference/country_lookup.csv`, `place_lookup.csv`, `location_phrases.csv`, `stg_job.country_*`. Checked by Gate G10, `test_country_*` |
| FR-21 | Publish country aggregates and a country map with the excluded share stated, and keep the listed-countries count out of every total | `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, the Geography view. Checked by `test_country_marts_add_up`, `test_dim_country_bridge_and_dedup_key`, `test_namibia_code_survives_and_map_geometry_matches` |
| FR-22 | Show on every page when a source failed to answer in the latest run, without failing the run | `pipeline_run.status`, the notice and the pulled-in-run columns built by `notebooks/06_site_and_docs.ipynb` |
| FR-23 | Check the whole model after the marts are built (keys, references, the country bridge, joins on keys, totals that must agree) and stop the run on any failure | `pipeline/warehouse/verify_model.py`, notebook 05, `data/exports/model_verification.csv`. Checked by `test_model_verification_passes` |

## Non-functional requirements

| ID | The system must | Target | Where it is satisfied, and what checks it |
|---|---|---|---|
| NFR-01 | Rebuild the warehouse from raw data in one command | Any machine with Python and the listed packages in `requirements.txt` | `pipeline/ops/run.py`, SQL files under `sql/`. Checked by The daily workflow does it from a clean checkout |
| NFR-02 | Carry provenance on every published row | Every staging row | `stg_job`, `stg_course`. Checked by Gate G8: no row without source name or URL |
| NFR-03 | Keep classification rules as data, not code | Dictionary entries and family rules in CSV | `reference/`. Checked by The files are the only place a rule lives; a change there changes the run |
| NFR-04 | Collect politely | A polite delay between requests, every page of a board read until the source says there is no more, a safety bound on pages that fails the run rather than reporting a short sample as whole, named user agent, stop on 403, and a capped retry on 429 (a few tries per request, with a bounded wait added per source and per run) before the pull stops | `01_collect.ipynb`. Checked by `pipeline_run.requests` per source in the latest run |
| NFR-05 | Never publish a partial or failing result | A failed gate raises and the run stops | `04_quality_gates.ipynb`. Checked by Every check passes; a forced failure stops before the site is written |
| NFR-06 | Be idempotent within a day | A second run on the same day changes nothing | `already_refreshed()`. Checked by `test_same_day_guard`; `FORCE_REFRESH=1` overrides |
| NFR-07 | Hold no personal data | Postings and catalog metadata only | The whole pipeline. Checked by No table has a candidate, applicant or contact field |
| NFR-08 | Run without a server of our own | SQL Server runs as a service container on the runner; the raw store is a local file on the runner that never enters the repo; no paid or external service | `data/`, `requirements.txt`. Checked by The workflow runs on a stock runner |
| NFR-09 | Finish a full run in a bounded time | Bounded by rate-limited collection | `README.md`, the workflow timeout. Checked by The daily run completes inside the job limit |
| NFR-10 | Keep the published surface derivable | Every PDF and page generated, no hand-edited output | `pipeline/docs/build_docs.py`, `06_site_and_docs.ipynb`. Checked by The markdown is the source; CI rebuilds and diffs |
| NFR-11 | Respect every source's terms | Blocked sources recorded, not bypassed; postings not republished | `03_source_register.md`, `.gitignore`. Checked by `git ls-files` shows no raw or job-level data file |

## Traceability

The chain from requirement to evidence, in the order a reviewer would walk it:

| Layer | Where | What it proves |
|---|---|---|
| Requirement | This document | What was asked for |
| Implementation | Notebook and SQL paths named in each row | Where it happens |
| Gate or test | `gate_results`, `tests/test_pipeline.py` | That it happens on every run |
| Published figure | Dashboard view or mart named in `04_dashboard_pages.md` | What a reader sees |

A requirement whose gate passes but whose figure is absent is not satisfied; a figure whose gate is absent is not trusted. Both halves are checked on every run: every gate passes, and every mart named above has rows.
