# Phase write-ups

## Phase 0. Source probes
Live requests to every candidate and its terms page, 2 Dec 2026. Result in `docs/analysis-design/02_source_register.md`. 5 of 10 requested catalogs were blocked or unusable; nothing was bypassed.

## Phase 2. Collect (`notebooks/01_collect.ipynb`)
One function per source, 1.5 to 2 s between requests, resumable (a URL already stored today is not fetched again), raw JSON verbatim in `data/raw.db` with URL and fetch time, `pull_log` per run. Himalayas is read two ways: the unfiltered feed (used for hiring volume) and 55 family queries x 6 pages (used only for skills). Remotive is called once per day (16 jobs, free cap).

## Phase 3. Clean and load (`notebooks/02_clean_load.ipynb`)
Common shapes `stg_course` and `stg_job`; role family from the source category label, then title rules in `reference/role_families.csv` (English and German); cross-source duplicate flag; active flag. DDL is in `sql/schema/`.

## Phase 4. Skills (`notebooks/03_skills.ipynb`)
181-skill dictionary: curated base (67 data skills from v1 plus market skills for each family) and mined terms. Mining = pattern extraction ("experience with ...", "knowledge of ...") over all current descriptions; terms with 12+ postings that the dictionary does not cover are listed, and each decision (add / reject) is stored in `reference/mined_skill_review.csv`. Aliases for ambiguous skills were tightened after printing the matched strings (for example Reporting no longer matches bare "KPI").

## Phase 5. Gates (`notebooks/04_quality_gates.ipynb`)
G1 to G9 plus family and skill coverage gates (44+ checks), written to `gate_results`. Any failure raises, so the daily run stops before the site is rebuilt or committed.

## Phase 6. Marts (`notebooks/05_marts.ipynb`)
Views in `sql/views/`, marts in `sql/marts/`: `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`; `fact_family_path` is a greedy course path per family (most uncovered required skills first).

## Phase 7. Site and docs (`notebooks/06_site_and_docs.ipynb`)
Builds the static site `site/` (7 pages and a sources page), CSV exports in `data/exports/`, `docs/data-dictionary.md` (from the real columns) and `docs/phases/quality_gate_results.md`. Soft skills are flagged and hidden by default. Salary: USD only, shown with n, cells under 10 postings suppressed. Trends use posting dates; weeks with too few postings are hidden.

## Phase 8. Scheduling
`daily.yml` runs `pipeline/run.py` (notebooks 01 to 06), then the tests, commits, and calls `pages.yml`. See `scheduling/README.md`.

## Phase 9. Let it run
`data/history/skill_daily.csv` gains one row set per run. Weekly movers need more days.
