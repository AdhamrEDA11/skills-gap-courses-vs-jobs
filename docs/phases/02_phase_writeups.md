# Phase write-ups

> What each phase did, how it works and how it was checked.

<!-- toc -->
**Contents**

- [Phase 0: source probes](#phase-0-source-probes)
- [Phase 2: collect](#phase-2-collect)
- [Phase 3: clean and load](#phase-3-clean-and-load)
- [Phase 4: skills](#phase-4-skills)
- [Phase 5: quality gates](#phase-5-quality-gates)
- [Phase 6: marts](#phase-6-marts)
- [Phase 7: site and docs](#phase-7-site-and-docs)
- [Phase 8: scheduling](#phase-8-scheduling)
- [Phase 9: let it run](#phase-9-let-it-run)

<!-- /toc -->

## Phase 0: source probes

Live requests to every candidate and its terms page. The result is in the source register. Several catalogs were blocked or unusable and one is conditional; nothing was bypassed.

## Phase 2: collect

**Notebook:** `notebooks/01_collect.ipynb`.

- One function per source, a polite delay between requests, resumable (a URL already stored today is not fetched again).
- Raw JSON is stored verbatim in `data/raw.db` with the URL and fetch time, and a `pull_log` row per run.
- The job sources: the public boards and the Greenhouse, Lever and Ashby feeds of a curated employer list. A source that answers HTTP 403 is stopped at once; a 429 is retried with a capped backoff and then stopped. Either way the stop is recorded as `partial` with the code and stated in a notice on every dashboard view.
- Himalayas is read two ways: the unfiltered feed (hiring volume) and family queries of several pages each (skills only).
- Remotive is called once a day and returns a small free feed.

## Phase 3: clean and load

**Notebook:** `notebooks/02_clean_load.ipynb`. **SQL:** `sql/schema/`.

- Common shapes `stg_course` and `stg_job`.
- Role family from the source category label first, then title rules in `reference/role_families.csv` (English and German).
- A cross-source duplicate flag from `dedup_key` (company, title and country), an active flag, and the country of each posting from `pipeline/collect/geo.py`, with `dim_country` and the `job_country` bridge.

## Phase 4: skills

**Notebook:** `notebooks/03_skills.ipynb`.

- The dictionary holds a curated base (the data skills of the first version plus market skills for each family) and mined terms.
- Mining is pattern extraction ("experience with ...", "knowledge of ...") over all current descriptions. Terms with enough postings that the dictionary does not cover are listed, and each decision (add or reject) is stored in `reference/mined_skill_review.csv`.
- Aliases of ambiguous skills were tightened after printing the strings that matched. For example, Reporting no longer matches a bare "KPI", Partnerships no longer matches "business development", and Tax no longer matches payroll.

## Phase 5: quality gates

**Notebook:** `notebooks/04_quality_gates.ipynb`.

The gates and the reported-only check write to `gate_results`. Any failure raises, so the daily run stops before the site is rebuilt or committed. The list is in the methodology; what each gate covers is in the quality gate report.

## Phase 6: marts

**Notebook:** `notebooks/05_marts.ipynb`. **SQL:** `sql/views/`, `sql/marts/`.

- The skill, family and country marts, the job-mix and source marts, and the country reach mart (twelve marts in `sql/marts/`).
- After the marts and the exports, `pipeline/warehouse/verify_model.py` checks the warehouse and `pipeline/warehouse/model_guard.py` checks the exported files, the last step of the notebook; either one stops the run on a failure.
- `fact_family_path` is a greedy course path per family: the course that adds the most still-uncovered required skills comes first.
- A daily block of skill shares is appended to `data/history/skill_daily.csv`.

## Phase 7: site and docs

**Notebook:** `notebooks/06_site_and_docs.ipynb`.

- Builds the static site `site/` (the project page, the interactive dashboard and a sources page) and the CSV exports in `data/exports/`.
- Generates the data dictionary and the quality gate report from the live warehouse.
- Soft skills are flagged and hidden by default. Salary is USD only, shown with n, with cells below a small posting threshold suppressed. Trends use posting dates, and weeks with too few postings are hidden.

## Phase 8: scheduling

`daily.yml` runs `pipeline/ops/run.py` (the notebooks), the tests and the document build, commits, and calls `pages.yml`. A same-day guard and fallback schedules keep the site fresh without double refreshes. See `scheduling/README.md`.

## Phase 9: let it run

`data/history/skill_daily.csv` gains one block per run. Weekly movers need more days of history.
