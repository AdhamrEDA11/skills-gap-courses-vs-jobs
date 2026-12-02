# Phase write-ups (v2)

## Phase 0. Source probes (done)
Live requests to every candidate and its terms page, 2 Dec 2026. Result in `01-analysis-and-design/02_source_register.md`. 5 of 10 requested catalogs blocked or unusable; nothing bypassed.

## Phase 2. Collect (done)
`src/collect.py`, one function per source, 1.5 to 2 s between requests, resumable (a URL already stored today is not fetched again), raw JSON verbatim in `data/raw.db` with URL and fetch time, `pull_log` per run. Lessons: Himalayas pages hold 20 jobs and search has no cursor; MITx Online returns `http://` next links that redirect with 308, so they are rewritten to https; running collectors in parallel needed a SQLite timeout and WAL mode.
Counts: see `quality_gate_results_v2.md` and the Sources page of the site.

## Phase 3. Clean and enrich (done)
`src/clean_load.py` and `src/skills.py`. Common shapes `stg_course` and `stg_job`; 67-skill dictionary; role-family classifier on the job title; cross-source duplicate flag; region group from each source's own location text. Rules R1 to R9 in `03-data-dictionary.md`.
Checked by: 4 pytest-style tests (`tests/test_pipeline.py`) and the gates below.

## Phase 4. Gates and load (done)
Gates G1 rows loaded, G2 no empty title/url, G3 key unique (primary key), G4 no future dates, G5 salary min <= max, G6 skill hit rate >= 50% of data jobs per source, G8 source name and URL on every row. Results stored in `gate_results`, shown on page 7. A failed gate means no site rebuild in the daily workflow (exit code 2 to be wired in the schedule step).

## Phase 5. Marts (done)
`src/marts.py`: `mart_skill_gap`, `mart_skill_gap_role`, `fact_role_path` (greedy), 12 CSV exports in `data/exports`.

## Phase 6. Dashboard layer (partly done)
Static site `site/` populated from the real warehouse (7 pages + sources). `dashboard/measures.dax` and `build-guide.md` for Power BI. The `.pbix` is not built (Power BI Desktop not available here) and the DAX has not been run.

## Phase 7. Schedule (built, not yet run on GitHub)
`run_daily.sh` runs the whole chain. GitHub Actions and n8n trigger from v1 can wrap it; not tested for v2.

## Phase 8. Let it run
Needs 8+ daily runs before trend and weekly movers appear on page 7.
