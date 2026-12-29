# Phase plan

> The build phases in order, what each produces, which notebook or file owns it and how it is checked.

<!-- toc -->
**Contents**

- [Phases](#phases)
- [Order and dependencies](#order-and-dependencies)

<!-- /toc -->

## Phases

<img src="../assets/phase-timeline.svg" alt="A timeline of the phases with the check that closed each one; the last phase is still open">

<p class="cap">The phases and the check that closed each one. The last phase stays open while the history builds up.</p>

| Phase | What | Owner | Check |
|---|---|---|---|
| 0 | Source probes and terms | `Analysis-and-Design/03_source_register.md` | A live request result for each source |
| 1 | Plan and design | `Analysis-and-Design/` | Reviewed |
| 2 | Collect: one collector per allowed source, raw storage | `notebooks/01_collect.ipynb` | Row counts per source |
| 3 | Clean to common shapes, role families, load to the warehouse | `notebooks/02_clean_load.ipynb`, `sql/schema/` | Idempotent re-run |
| 4 | Skill dictionary and matching | `notebooks/03_skills.ipynb`, `reference/` | Matched-string spot check |
| 5 | Quality gates | `notebooks/04_quality_gates.ipynb` | A failed gate raises |
| 6 | Marts | `notebooks/05_marts.ipynb`, `sql/views/`, `sql/marts/`, `pipeline/warehouse/verify_model.py` | Counts add up (tests) and the model checks pass |
| 7 | Site (the project page, the dashboard and Sources) and generated docs | `notebooks/06_site_and_docs.ipynb` | Pages read and viewed |
| 8 | Scheduling | `.github/workflows/`, `pipeline/ops/run.py` | A green CI run |
| 9 | Let it run | `data/history/` | The trend page needs more days |

## Order and dependencies

The build phases run in this order on every refresh, as the numbered notebooks. Phase 8 wraps them in the daily workflow. Phase 9 is time: shares by date build up one block per run in `data/history/skill_daily.csv`.
