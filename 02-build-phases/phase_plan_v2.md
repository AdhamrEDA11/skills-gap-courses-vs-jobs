# Phase plan v2

| Phase | What | Output | Check |
|---|---|---|---|
| 0 | Source probes and terms (done, see source register) | `02_source_register.md` | Each source has a live request result |
| 1 | Plan and design files, PDF (this step) | docs, PDF | Reviewed |
| 2 | Collectors, one per allowed source, raw storage | raw files, pull_log, counts per source | Count equals API count |
| 3 | Cleaners to common shapes, skill dictionary, extraction, role/seniority/level | stg_*, dim_skill, fact_*_skill | Hit-rate gate, spot checks on 50 postings |
| 4 | Warehouse load and gates | SQLite + Postgres DDL, gate results | Idempotent double run |
| 5 | Marts: gap, role paths, trends | `mart_skill_gap`, `fact_role_path` | Recomputed in a second method |
| 6 | Dashboard layer: CSVs, DAX, 7 page guides, previews | exports, measures.dax, previews | Previews drawn from real data and viewed |
| 7 | Scheduling | run_daily.py, Actions workflow, n8n trigger | Local end-to-end run |
| 8 | Let it run, weekly movers | trend page fills in | Needs 8+ days |

Step 2 starts at phase 2 after this plan is reported. Each phase writes its own file in `02-build-phases/` when it finishes.
