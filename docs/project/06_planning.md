# Planning

> How the work was broken down, what each part produced, what had to go wrong for it to fail, and how it runs now.

<!-- toc -->
**Contents**

- [1. Work breakdown](#1-work-breakdown)
- [2. Milestones and their evidence](#2-milestones-and-their-evidence)
- [3. Schedule as it now runs](#3-schedule-as-it-now-runs)
- [4. Effort, as delivered](#4-effort-as-delivered)
- [5. Risk register](#5-risk-register)
- [6. What would be planned next](#6-what-would-be-planned-next)

<!-- /toc -->

## 1. Work breakdown

The project is ten work packages, each with a deliverable that exists in the repository. Size is given as what was built, counted from the repository, not as hours: no time log was kept, so an hours column would be invented.

| WP | Work package | Deliverable | Size in the repository |
|---|---|---|---|
| WP1 | Question and limits | The target question, the family definitions, the honest limits | `02_target_question.md`, `09_assumptions_limitations.md` |
| WP2 | Source probing and terms | Source register with access, terms and decision per source | 19 sources probed, 9 used, `03_source_register.md` |
| WP3 | Collection | One collector per source with paging, delay and stop rules | 6 code cells, 9 sources, 668 requests in the last run |
| WP4 | Cleaning and classification | Staging tables, family rules, duplicate and expiry logic | 10 code cells, 70 family rules, 28 staging columns |
| WP5 | Skill dictionary | 181 skills with alias patterns, mined and reviewed | `reference/skill_dictionary.csv`, 41 reviewed candidates |
| WP6 | Warehouse | Schema, views and marts in SQL | 13 SQL files, 117 lines |
| WP7 | Quality gates | 46 checks that stop the run | 7 code cells, 10 gate groups, `gate_results` |
| WP8 | Presentation | 7 dashboard pages, sources page, Power BI exports, data dictionary | 9 site pages, 13 exports, 120 described columns |
| WP9 | Documentation | Markdown source and generated PDFs | 21 documents, `pipeline/build_docs.py` |
| WP10 | Automation | Daily run, tests, PDF build, deploy | 3 workflows, 7 tests, `pipeline/run.py` |

## 2. Milestones and their evidence

There are no calendar dates, because the work was not scheduled against one. Each milestone is a state the repository reached, and each is still checkable today.

| Milestone | The state reached | Evidence in the repository |
|---|---|---|
| M1 Question fixed | One question, two sides, one dictionary, stated limits | `02_target_question.md` |
| M2 Sources settled | Every probed source has an access decision, and no blocked source is worked around | `03_source_register.md`, 19 sources |
| M3 First end to end run | Collect to site in one command | `pipeline/run.py`, `pipeline_run` rows for 9 sources |
| M4 Trustworthy run | 46 gates pass and stop the run on failure | `gate_results`, 46 of 46 passed |
| M5 Published | Site, PDFs and exports generated from the same run | `site/` (9 pages), `docs/pdf/` (22 PDFs), `data/exports/` (13 files) |
| M6 Unattended | Daily run with tests, PDF build and deploy, no keyboard | `.github/workflows/daily.yml`, `docs.yml`, `pages.yml` |

## 3. Schedule as it now runs

| Time (UTC) | What runs | Why at that time |
|---|---|---|
| 01:17 daily | `daily.yml`: notebooks 1 to 6, tests, PDFs, commit, deploy | Primary run, early enough that the site is current before the working day in Europe |
| 05:47 daily | The same workflow | Fallback if the primary run was dropped; exits immediately when today is already in the history |
| 13:07 daily | The same workflow | Second fallback, covering a GitHub outage in the early hours |
| On every push to the docs | `docs.yml`: build every PDF, check each has pages | Catches a broken document before it is published |
| On every push to the site | `pages.yml`: deploy `site/` | Publishes what the run wrote |

## 4. Effort, as delivered

| Artifact | Count |
|---|---|
| Notebooks | 6, holding 50 code cells and 50 markdown cells |
| SQL files | 13: 5 schema, 3 views, 3 marts, plus the schema headers |
| Python entry points and builders | 3 files, 781 lines including the diagram builder |
| Reference files | 4 CSVs: 181 skills, 70 family rules, 41 mined candidates, 120 column descriptions |
| Tests | 7, covering provenance, gates, shares, family counts, skill matching, the same-day guard and history |
| Published surface | 9 site pages, 13 exports, 11 PDFs, 20 DAX measures |

## 5. Risk register

Likelihood and impact are judged for the project as it runs today, and each risk names where it is handled rather than only what it is.

| ID | Risk | Likelihood | Impact | Mitigation | Where handled |
|---|---|---|---|---|---|
| R1 | A source changes its API or refuses automated access | High over time | A source silently disappears from the totals | Every run records status and request count per source; gate G1 fails a source with zero rows; blocked sources are recorded, not worked around | `pipeline_run`, gate G1, `03_source_register.md` |
| R2 | Rate limiting or a ban from collecting too fast | Medium | Partial collection, or a lost source | 1.5 to 2 s delay, capped pages, named user agent, stop on 403 or 429 | `01_collect.ipynb` |
| R3 | The skill dictionary misses vocabulary the market uses | High | Demand understated for skills with no alias | 41 mined candidates reviewed and added; unmatched text is visible in the hit-rate check | `reference/mined_skill_review.csv`, gate G6 |
| R4 | Lexical matching creates false positives | Medium | Inflated demand for short names | Word-boundary patterns, case sensitivity where needed, four pinned negative tests | `test_skill_matching` |
| R5 | Family classification drifts as titles change | Medium | Shares shift between families | 70 rules with source labels first; the unclassified share is published (7.57%) and gated below 25% | `role_families.csv`, gate G7 |
| R6 | The sample is skewed to remote-first and European boards | Certain | Totals read as market totals | Stated on every page; hiring volume read only from unfiltered feeds; limits documented with the posting count beside each share | Site pages, `09_assumptions_limitations.md` |
| R7 | Salary data is sparse | Certain | Pay comparisons are weak | Salary shown as stated, with the count of postings that state one (2,882 of 10,826); no conversion, no imputation | `04_dashboard_pages.md` page 3 |
| R8 | The same posting appears on several sources | High | Double-counted demand | Duplicate detection on company plus title, with a source priority order | Gate G3, `stg_job.is_duplicate` |
| R9 | A run publishes a broken warehouse | Low | A wrong published number | 46 gates stop the run before the site is written | `04_quality_gates.ipynb` |
| R10 | Republishing job postings breaches API terms | Low if the rule holds | Legal exposure and loss of access | Raw databases and job-level exports are git-ignored; only aggregates are published | `.gitignore`, `03_source_register.md` |
| R11 | The daily run fails and nobody notices | Medium | A stale site shown as current | Three scheduled attempts, an early exit when today is already done, and the run date printed on every page | `daily.yml`, site footer |

## 6. What would be planned next

Four items follow directly from the risk register and are not built: a second skill dictionary review pass over the largest unmatched terms, a coverage check that compares a family's share across two consecutive runs, an alert when a source fails twice in a row, and a wider set of job sources to reduce the remote-first skew. Each is named here so that a reader can tell what is missing from the project rather than from the data.
