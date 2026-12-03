# Phase plan

> The build phases in order, what each produces, which notebook or file owns it and how it is checked.

<!-- toc -->
**Contents**

- [1. Phases](#1-phases)
- [2. Order and dependencies](#2-order-and-dependencies)

<!-- /toc -->

## 1. Phases

<img src="assets/phase-timeline.svg" alt="A timeline of phases 0 to 9 with the check that closed each one; phase 9 is still open">

<p class="cap">The ten phases and the check that closed each one. Phase 9 stays open while the history builds up.</p>

| Phase | What | Owner | Check |
|---|---|---|---|
| 0 | Source probes and terms | `docs/analysis-design/03_source_register.md` | A live request result for each source |
| 1 | Plan and design | `docs/analysis-design/` | Reviewed |
| 2 | Collect: one collector per allowed source, raw storage | `notebooks/01_collect.ipynb` | Row counts per source |
| 3 | Clean to common shapes, role families, load to the warehouse | `notebooks/02_clean_load.ipynb`, `sql/schema/` | Idempotent re-run |
| 4 | Skill dictionary and matching | `notebooks/03_skills.ipynb`, `reference/` | Matched-string spot check |
| 5 | Quality gates | `notebooks/04_quality_gates.ipynb` | A failed gate raises |
| 6 | Marts | `notebooks/05_marts.ipynb`, `sql/views/`, `sql/marts/`, `pipeline/verify_model.py` | Counts add up (tests) and the model checks pass |
| 7 | Site (eight pages and Sources) and generated docs | `notebooks/06_site_and_docs.ipynb` | Pages read and viewed |
| 8 | Scheduling | `.github/workflows/`, `pipeline/run.py` | A green CI run |
| 9 | Let it run | `data/history/` | The trend page needs more days |

## 2. Order and dependencies

Phases 2 to 7 run in this order on every refresh, as notebooks 01 to 06. Phase 8 wraps them in the daily workflow. Phase 9 is time: shares by date build up one block per run in `data/history/skill_daily.csv`.
