# Phase plan

| Phase | What | Notebook / file | Check |
|---|---|---|---|
| 0 | Source probes and terms | `docs/analysis-design/02_source_register.md` | Live request result for each source |
| 1 | Plan and design | `docs/analysis-design/` | Reviewed |
| 2 | Collect: one collector per allowed source, raw storage | `notebooks/01_collect.ipynb` | Row counts per source |
| 3 | Clean to common shapes, role families, load to warehouse | `notebooks/02_clean_load.ipynb`, `sql/schema/` | Idempotent re-run |
| 4 | Skill dictionary and matching | `notebooks/03_skills.ipynb`, `reference/` | Matched-string spot check |
| 5 | Quality gates | `notebooks/04_quality_gates.ipynb` | Failed gate raises |
| 6 | Marts | `notebooks/05_marts.ipynb`, `sql/views/`, `sql/marts/` | Counts add up (tests) |
| 7 | Site, exports, generated docs | `notebooks/06_site_and_docs.ipynb` | Pages read and viewed |
| 8 | Scheduling | `.github/workflows/`, `pipeline/run.py` | Green CI run |
| 9 | Let it run | `data/history/` | Trend page needs more days |
