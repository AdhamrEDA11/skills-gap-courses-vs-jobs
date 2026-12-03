# Introduction

> The problem this project answers, why it matters, what it sets out to do, and who it is written for.

<!-- toc -->
**Contents**

- [1. The problem](#1-the-problem)
- [2. Why it matters](#2-why-it-matters)
- [3. The objective](#3-the-objective)
- [4. What the reader can do with it](#4-what-the-reader-can-do-with-it)
- [5. The evidence base of the last run](#5-the-evidence-base-of-the-last-run)
- [6. Who this is written for](#6-who-this-is-written-for)

<!-- /toc -->

## 1. The problem

Someone deciding what to learn, and someone deciding what to teach, face the same missing number. Job postings state what a role needs. Free course catalogs state what a course teaches. Neither states the difference, and the difference is the decision.

The question is narrow on purpose: **for each role family, which skills do postings ask for, how much of that demand does free course supply cover, and which courses close the most of it.** Every part of that sentence is measured from the two sides rather than asserted.

## 2. Why it matters

The gap is not uniform, and a learner who assumes it is spends months in the wrong place. In the last run (2026-12-02) the warehouse holds 10,826 current postings and 7,997 free courses, joined through one dictionary of 181 skills. Three results show why the measurement is worth doing:

| Finding | Number from the last run | What it means for a decision |
|---|---|---|
| Demand is concentrated in a few families | Software Development 1,795 postings, Sales & Business Development 1,264, Marketing & Content 1,192, Data & AI 1,064, out of 10,826 | A course catalog built for "tech" misses most of the market |
| Supply is thinner than demand for the same skill | Communication is named in 2,554 postings (23.6% of current postings) and 41 of 7,997 courses (0.5%) | The most asked-for skills are the least taught |
| Some families are nearly unserved | Healthcare: Clinical / Patient Care is named in 180 of 321 Healthcare postings (56.1%) and 12 of 7,997 courses (0.15%) | A gap index of 112 on the same scale that reaches 46 for the top skill overall |

The third row also shows the limit: a large gap can mean the market wants it and the free catalogs do not teach it, or that the family is thinly sampled. The project keeps both readings available instead of collapsing them, which is why every table carries its posting count beside its share.

## 3. The objective

Build one pipeline that, on every run, collects postings and free course metadata from their own public interfaces, cleans and loads them into a warehouse, matches both sides against one skill dictionary, checks itself against quality gates, and publishes the result as a site and as documents where every figure can be traced to a source name and URL.

Stated as a test: after a run, a reader can open any number in any published table and follow it back to the source row, the transformation that produced it, and the gate that let it through.

## 4. What the reader can do with it

| Question | Answered in |
|---|---|
| Which skills does the market ask for, overall and per family | `04_dashboard_pages.md` page 3, `mart_skill_gap`, `mart_family_skill_gap` |
| Which free courses teach those skills, and which teach the most of them | `04_dashboard_pages.md` page 4 and page 6, `fact_family_path` |
| Where is the gap widest, and how thin is the evidence there | `04_dashboard_pages.md` page 5, `thin_coverage` flag |
| Which sources were probed, and which were refused | `03_source_register.md`, `site/sources.html` |
| How a number was produced | `06_data_model.md`, `07_source_mapping.md` in this set |
| Whether the last run was sound | `03_quality_gate_results.md`, `08_kpis.md` |

## 5. The evidence base of the last run

| Input | Count | Where it comes from |
|---|---|---|
| Job postings, current | 10,826 | Himalayas, Arbeitnow, Jobicy, Remote OK, Remotive public APIs |
| Postings seen in an unfiltered feed | 6,767 | Himalayas most-recent feed and Remotive, used for hiring volume per family |
| Free courses | 7,997 | MIT Learn (OCW), MITx Online, Microsoft Learn catalog, freeCodeCamp curriculum |
| Skills in the dictionary | 181 (173 hard, 8 soft) | `reference/skill_dictionary.csv`, mined from the postings and reviewed by hand |
| Role families | 15 | `reference/role_families.csv`, 70 rules |
| Quality gates run | 46, all passed | `notebooks/04_quality_gates.ipynb`, results in `gate_results` |

The run date is 2026-12-02. Posting dates in that run span 2026-11-02 to 2026-12-02. Any number in this document can be re-derived by running `python pipeline/run.py` and querying `data/warehouse.db`, which is rebuilt by every run and is not published, because the job APIs do not permit republishing postings.

## 6. Who this is written for

| Reader | What they bring | What this set gives them |
|---|---|---|
| A learner choosing what to study | A target role, no map of what it needs | The skills per family with demand counts, and the courses that cover the most of them |
| A curriculum designer or instructor | A catalog, no evidence of what is missing | Supply share per skill, the thin-coverage flag, the courses that add the most new skills |
| An analyst reviewing the method | Doubt about the numbers | Source register, mapping table, gate results, KPI definitions and measured limits |
| A reviewer of the work itself | A request for a data project, not a claim | Requirements with traceability, the phase record, the risk register, and a repository that reruns end to end |
