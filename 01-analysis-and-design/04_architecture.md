# 4. Design and architecture (v2)

Same pattern as v1, widened:

```
 sources (5 course, 5+ job)
    |  collectors, one per source, polite, resumable
    v
 RAW   raw_<source>/YYYY-MM-DD/*.json   verbatim responses + pull_log
    |  per-source cleaners -> common shapes
    v
 CLEAN  stg_course, stg_job   (HTML stripped, dates parsed, currency/period normalised,
    |                          location -> region group, dedupe, active/inactive)
    v
 ENRICH skill extraction: dim_skill dictionary (names + aliases + word-boundary rules)
    |   -> fact_job_skill, fact_course_skill; role family classifier; seniority; level
    v
 GATES  per-source and cross-source checks (any fail = no load, exit 2)
    v
 WAREHOUSE  SQLite (working) + Postgres DDL (shipped, untested here)
    v
 MARTS/EXPORT  CSVs for Power BI, mart_skill_gap, fact_role_path (greedy path)
    v
 DASHBOARD  Power BI model + DAX + 7 page guides + previews from the real warehouse
 SCHEDULE   run_daily.py; GitHub Actions daily; n8n trigger
```

## Design decisions
- **Skills by dictionary with word-boundary matching**, not an LLM, so results are reproducible and auditable. Ambiguous words (for example "R", "Go", "C") need context rules (see data dictionary, to be written in phase 3).
- **Common shapes.** Each source has its own cleaner but all emit `stg_job` or `stg_course` with the same columns, so adding a source never changes the model.
- **Idempotent daily snapshot** keyed by (run_date, entity id), as in v1.
- **Inactive handling:** a posting not seen in a run is marked inactive, not deleted.
- **Attribution** columns (`source`, `source_url`) are required by the gates, so a row without a link back cannot load.

## Quality gates (v2 additions)
G1 row count equals API count per source; G2 no null title or url; G3 no duplicate (source, id); G4 jobs: posted date not in the future, not older than 120 days for active; G5 salary sanity (min <= max, within bounds after normalisation); G6 skill extraction hit rate above a floor per source (catches broken descriptions); G7 each source has fresh data within its expected window; G8 every posting and course has a source link.

## Risks
- Remotive and Himalayas terms restrict passing jobs on to other job sites. The warehouse and dashboard stay private or portfolio-only with source links. Public re-hosting of raw postings is out of scope.
- Free API shapes can change. Raw is stored verbatim so cleaners can be re-run.
- Sandbox has no Power BI Desktop. DAX is written and reviewed, not executed.
