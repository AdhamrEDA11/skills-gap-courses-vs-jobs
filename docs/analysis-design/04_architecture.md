# 4. Design and architecture

Raw / clean / warehouse pattern, widened to the whole job market:

```
 sources (5 course catalogs, 5 job APIs)       notebooks/01_collect.ipynb
    |  one collector per source, polite, resumable
    v
 RAW        data/raw.db  verbatim API responses + pull log (not published)
    |
    v   notebooks/02_clean_load.ipynb   sql/schema/*.sql
 STAGING    stg_course, stg_job  (HTML stripped, dates parsed, role family, dedupe, active flag)
    |
    v   notebooks/03_skills.ipynb   reference/skill_dictionary.csv
 FACTS      fact_job_skill, fact_course_skill
    |
    v   notebooks/04_quality_gates.ipynb   (any failed gate raises: nothing is published)
 GATES      gate_results
    |
    v   notebooks/05_marts.ipynb   sql/views, sql/marts
 MARTS      mart_skill_gap, mart_family_summary, mart_family_skill_gap, fact_family_path
    |
    v   notebooks/06_site_and_docs.ipynb
 OUTPUT     site/ (static pages), data/exports/*.csv, docs/data-dictionary.md, docs/phases/quality_gate_results.md
 SCHEDULE   .github/workflows/daily.yml -> pipeline/run.py -> notebooks 01..06 -> tests -> commit -> pages.yml
```

## Design decisions
- **Skills by dictionary with word-boundary matching**, not an LLM, so results are reproducible and auditable. Ambiguous words (for example "R", "Go", "C") use case-sensitive or anchored patterns; notebook 03 prints which strings matched for risky skills.
- **Common shapes.** Each source has its own cleaner but all emit `stg_job` or `stg_course` with the same columns, so adding a source never changes the model.
- **Idempotent daily snapshot** keyed by (run_date, entity id), as in v1.
- **Inactive handling:** a posting not seen in a run is marked inactive, not deleted.
- **Attribution** columns (`source`, `source_url`) are required by the gates, so a row without a link back cannot load.

## Quality gates (v2 additions)
G1 row count equals API count per source; G2 no null title or url; G3 no duplicate (source, id); G4 jobs: posted date not in the future, not older than 120 days for active; G5 salary sanity (min <= max, within bounds after normalisation); G6 skill extraction hit rate above a floor per source (catches broken descriptions); G7 each source has fresh data within its expected window; G8 every posting and course has a source link; G9 every column is documented; family and skill coverage gates (14 families with 30+ postings, unclassified share, hit rate over 50% per job source). Gates raise an error, so the daily run stops before publishing.

## Risks
- Remotive and Himalayas terms restrict passing jobs on to other job sites. The warehouse and dashboard stay private or portfolio-only with source links. Public re-hosting of raw postings is out of scope.
- Free API shapes can change. Raw is stored verbatim so cleaners can be re-run.
- Sandbox has no Power BI Desktop. DAX is written and reviewed, not executed.
