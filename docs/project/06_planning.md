# Planning

> How the work was broken down, what each part produced, what had to go wrong for it to fail, and how it runs now.

<!-- toc -->
**Contents**

- [Work breakdown](#work-breakdown)
- [Milestones and their evidence](#milestones-and-their-evidence)
- [Schedule as it now runs](#schedule-as-it-now-runs)
- [Effort, as delivered](#effort-as-delivered)
- [Risk register](#risk-register)
- [What was planned next, and where it landed](#what-was-planned-next-and-where-it-landed)

<!-- /toc -->

## Work breakdown

The project is ten work packages, each with a deliverable that exists in the repository. Size is given as what was built, counted from the repository, not as hours: no time log was kept, so an hours column would be invented.

| WP | Work package | Deliverable | Size in the repository |
|---|---|---|---|
| WP1 | Question and limits | The target question, the family definitions, the honest limits | `02_target_question.md`, `09_assumptions_limitations.md` |
| WP2 | Source probing and terms | Source register with access, terms and decision per source | Every candidate source probed and recorded in `03_source_register.md` |
| WP3 | Collection | One collector per source with paging, delay and stop rules | One collector per source, polite request rate |
| WP4 | Cleaning and classification | Staging tables, family rules, duplicate and expiry logic | Staging tables, family rules as data |
| WP5 | Skill dictionary | Skills with alias patterns, mined and reviewed | `reference/skill_dictionary.csv`, reviewed mined candidates |
| WP6 | Warehouse | Schema, views and marts in SQL | SQL split into schema, views and marts |
| WP7 | Quality gates | Checks that stop the run | Gate groups, `gate_results` |
| WP8 | Presentation | The dashboard, sources page, Power BI exports, data dictionary, poster | The site, exports, described columns |
| WP9 | Documentation | Markdown source and generated PDFs | Generated documents, `pipeline/docs/build_docs.py` |
| WP10 | Automation | Daily run, tests, PDF build, deploy, notification | The workflows, the test suite, `pipeline/ops/run.py` |

## Milestones and their evidence

There are no calendar dates, because the work was not scheduled against one. Each milestone is a state the repository reached, and each is still checkable today.

| Milestone | The state reached | Evidence in the repository |
|---|---|---|
| M1 Question fixed | One question, two sides, one dictionary, stated limits | `02_target_question.md` |
| M2 Sources settled | Every probed source has an access decision, and no blocked source is worked around | `03_source_register.md` |
| M3 First end to end run | Collect to site in one command | `pipeline/ops/run.py`, `pipeline_run` rows for every source |
| M4 Trustworthy run | Every gate passes, and a failure stops the run | `gate_results` |
| M5 Published | Site, PDFs and exports generated from the same run | `site/`, `docs/pdf/`, `data/exports/` |
| M6 Unattended | Daily run with tests, PDF build, deploy and a message to the phone, no keyboard | `.github/workflows/daily.yml`, `docs.yml`, `pages.yml` |

## Schedule as it now runs

| Time (UTC) | What runs | Why at that time |
|---|---|---|
| First slot | `daily.yml`: every notebook, the tests, the PDFs, the commit, the deploy, the notification | 00:17 UTC, as soon as the UTC date turns |
| Later slots | The same workflow, five more in all, the last at 13:07 UTC | Covers a dropped or delayed slot; each exits immediately when today is already in the history |
| Watchdog | `watchdog.yml`, every two hours | Dispatches a refresh when the day has no run that succeeded or is still going |
| On every push to the docs | `docs.yml`: build every PDF, check each has pages | Catches a broken document before it is published |
| On every push to the site | `pages.yml`: deploy `site/` | Publishes what the run wrote |

## Effort, as delivered

| Artifact | What it holds |
|---|---|
| Notebooks | Six, one per stage, each with real outputs |
| SQL files | Schema, views and marts, each with a header comment |
| Python entry points and builders | The entry point, the country resolver (`geo.py`), the model verification (`verify_model.py`), the document, diagram, poster and pipeline-canvas builders |
| Reference files | CSV lookups (skill dictionary, family rules, employer list, employment type and work mode, three country lookups, country to continent, mined candidates, column descriptions) and one geometry file with country outlines for the map |
| Tests | Provenance, gates, shares, family counts, skill matching, the same-day guard, history, country resolution, employment type, the country bridge and `dedup_key`, the Namibia code, and the full model verification |
| Published surface | The site (a project page, one interactive dashboard and a sources page), exports, PDFs, the poster and DAX measures |


## Risk register

Likelihood and impact are judged for the project as it runs today, and each risk names where it is handled rather than only what it is.

| ID | Risk | Likelihood | Impact | Mitigation | Where handled |
|---|---|---|---|---|---|
| R1 | A source changes its API or refuses automated access | High over time | A source silently disappears from the totals | Every run records status and request count per source; gate G1 fails a source with zero rows; blocked sources are recorded, not worked around | `pipeline_run`, gate G1, `03_source_register.md` |
| R2 | Rate limiting or a ban from collecting too fast | Medium | Partial collection, or a lost source | A polite delay between requests, paging to the end of each board with a bound that fails the run, named user agent, stop on 403, capped retry with backoff on 429 before the pull stops | `01_collect.ipynb` |
| R3 | The skill dictionary misses vocabulary the market uses | High | Demand understated for skills with no alias | Mined candidates reviewed and added; unmatched text is visible in the hit-rate check | `reference/mined_skill_review.csv`, gate G6 |
| R4 | Lexical matching creates false positives | Medium | Inflated demand for short names | Word-boundary patterns, case sensitivity where needed, pinned negative tests | `test_skill_matching` |
| R5 | Family classification drifts as titles change | Medium | Shares shift between families | Rules with source labels first; the unclassified share is published and gated below a threshold | `role_families.csv`, gate G7 |
| R6 | The sample is skewed to remote-first and European boards and to a curated, technology-heavy employer list | Certain | Totals read as market totals | Stated on every page; hiring volume read only from unfiltered feeds; limits documented with the posting count beside each share | Site pages, `09_assumptions_limitations.md` |
| R7 | Salary data is sparse | Certain | Pay comparisons are weak | Salary shown as stated, with the count of postings that state one; no conversion, no imputation | `04_dashboard_pages.md` page 3 |
| R8 | The same posting appears on several sources | High | Double-counted demand | Duplicate detection on company, title and country (`dedup_key`), with a source priority order | Gate G12, `stg_job.is_duplicate` |
| R9 | A run publishes a broken warehouse | Low | A wrong published number | The gates and then the model checks (keys, references, the country bridge, totals) stop the run before the site is written | `04_quality_gates.ipynb`, `pipeline/warehouse/verify_model.py` |
| R10 | Republishing job postings breaches API terms | Low if the rule holds | Legal exposure and loss of access | Raw databases and job-level exports are git-ignored; only aggregates are published | `.gitignore`, `03_source_register.md` |
| R11 | The daily run fails and nobody notices | Medium | A stale site shown as current | Several scheduled attempts, an early exit when today is already done, and the run date printed on every page | `daily.yml`, site footer |

## What was planned next, and where it landed

Four items followed directly from the risk register, and all four are built now. Each is recorded here with where it lives, so a reader can check the claim in the repository rather than take it on trust.

- A second review pass over the largest unmatched skill terms: the candidates and the decision on each one, with its reason, are in `reference/mined_skill_review.csv`, and the terms accepted as aliases reach the dictionary the matcher reads (`reference/skill_dictionary.csv`).
- A coverage check that compares a role family's share across two consecutive runs, so a family that moves is separated from the run-to-run noise: `pipeline/ops/family_coverage.py`, which the refresh runs before it publishes.
- An alert when a source fails twice in a row, so one bad night is not read as a dead source: the consecutive-failure path in `pipeline/ops/notify.py`, which names the sources in the notification.
- A wider set of job sources, to reduce the remote-first skew the sample carries: the employer boards added to `reference/employers.csv` and collected by `notebooks/01_collect.ipynb`.

What none of these remove is in the risk register above: the sample is still not a census of any market, and the limits it carries are stated beside every figure the pages publish.
