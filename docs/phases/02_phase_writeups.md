# Phase write-ups

> What each phase did, how it works and how it was checked.

<!-- toc -->
**Contents**

- [1. Phase 0: source probes](#1-phase-0-source-probes)
- [2. Phase 2: collect](#2-phase-2-collect)
- [3. Phase 3: clean and load](#3-phase-3-clean-and-load)
- [4. Phase 4: skills](#4-phase-4-skills)
- [5. Phase 5: quality gates](#5-phase-5-quality-gates)
- [6. Phase 6: marts](#6-phase-6-marts)
- [7. Phase 7: site and docs](#7-phase-7-site-and-docs)
- [8. Phase 8: scheduling](#8-phase-8-scheduling)
- [9. Phase 9: let it run](#9-phase-9-let-it-run)

<!-- /toc -->

## 1. Phase 0: source probes

Live requests to every candidate and its terms page. The result is in the source register (document 3). Several catalogs were blocked or unusable and one is conditional; nothing was bypassed.

## 2. Phase 2: collect

**Notebook:** `notebooks/01_collect.ipynb`.

- One function per source, 1.5 to 2 s between requests, resumable (a URL already stored today is not fetched again).
- Raw JSON is stored verbatim in `data/raw.db` with the URL and fetch time, and a `pull_log` row per run.
- Eight job sources: five boards and the Greenhouse, Lever and Ashby feeds of a curated employer list. A source that answers HTTP 403 is stopped at once; a 429 is retried with a capped backoff and then stopped. Either way the stop is recorded as `partial` with the code and stated in a notice on every site page.
- Himalayas is read two ways: the unfiltered feed (hiring volume) and family queries of several pages each (skills only).
- Remotive is called once a day and returns a small free feed.

## 3. Phase 3: clean and load

**Notebook:** `notebooks/02_clean_load.ipynb`. **SQL:** `sql/schema/`.

- Common shapes `stg_course` and `stg_job`.
- Role family from the source category label first, then title rules in `reference/role_families.csv` (English and German).
- A cross-source duplicate flag from `dedup_key` (company, title and country), an active flag, and the country of each posting from `pipeline/geo.py`, with `dim_country` and the `job_country` bridge.

## 4. Phase 4: skills

**Notebook:** `notebooks/03_skills.ipynb`.

- The dictionary holds a curated base (the data skills of the first version plus market skills for each family) and mined terms.
- Mining is pattern extraction ("experience with ...", "knowledge of ...") over all current descriptions. Terms with enough postings that the dictionary does not cover are listed, and each decision (add or reject) is stored in `reference/mined_skill_review.csv`.
- Aliases of ambiguous skills were tightened after printing the strings that matched. For example, Reporting no longer matches a bare "KPI", Partnerships no longer matches "business development", and Tax no longer matches payroll.

## 5. Phase 5: quality gates

**Notebook:** `notebooks/04_quality_gates.ipynb`.

Gates G1 to G14 and R1 write to `gate_results`. Any failure raises, so the daily run stops before the site is rebuilt or committed. The list is in document 5; what each gate covers is in document 9.

## 6. Phase 6: marts

**Notebook:** `notebooks/05_marts.ipynb`. **SQL:** `sql/views/`, `sql/marts/`.

- The skill, family and country marts, the job-mix and source marts, and the country reach mart (twelve marts in `sql/marts/`).
- After the marts and the exports, `pipeline/verify_model.py` checks the warehouse and `pipeline/model_guard.py` checks the exported files, the last step of the notebook; either one stops the run on a failure.
- `fact_family_path` is a greedy course path per family: the course that adds the most still-uncovered required skills comes first.
- A daily block of skill shares is appended to `data/history/skill_daily.csv`.

## 7. Phase 7: site and docs

**Notebook:** `notebooks/06_site_and_docs.ipynb`.

- Builds the static site `site/` (eight pages and a sources page) and the CSV exports in `data/exports/`.
- Generates the data dictionary and the quality gate report from the live warehouse.
- Soft skills are flagged and hidden by default. Salary is USD only, shown with n, with cells under 10 postings suppressed. Trends use posting dates, and weeks with too few postings are hidden.

## 8. Phase 8: scheduling

`daily.yml` runs `pipeline/run.py` (notebooks 01 to 06), the tests and the document build, commits, and calls `pages.yml`. A same-day guard and two fallback schedules keep the site fresh without double refreshes. See `scheduling/README.md`.

## 9. Phase 9: let it run

`data/history/skill_daily.csv` gains one block per run. Weekly movers need more days of history.
