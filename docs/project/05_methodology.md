# Methodology

> The approach the project takes, the stages it runs in, and the definitions behind every measure.

<!-- toc -->
**Contents**

- [1. The approach in one page](#1-the-approach-in-one-page)
- [2. Stages, and what each one guarantees](#2-stages-and-what-each-one-guarantees)
- [3. How the two sides are measured](#3-how-the-two-sides-are-measured)
- [4. Why the measurement is built this way](#4-why-the-measurement-is-built-this-way)
- [5. Phases, and what each one produced](#5-phases-and-what-each-one-produced)
- [6. What the method cannot do](#6-what-the-method-cannot-do)

<!-- /toc -->

## 1. The approach in one page

The project uses a raw, clean and warehouse pattern, applied to the whole job market rather than to one employer. Each stage is one numbered notebook that owns its logic and leaves its outputs behind. The stages are ordered so that every published number is downstream of a gate, and no figure is written before the run has checked itself.

<img src="assets/architecture.svg" alt="The pipeline as layers: sources, landing, warehouse, presentation, and the automation that runs it">

<p class="cap">The pipeline as it runs: five job sources and four course catalogs, a landing layer that keeps raw responses, a warehouse of staging, dimensions, facts, views and marts, and a presentation layer of site pages, exports, PDFs and the data dictionary. The stage numbers match section 2.</p>

## 2. Stages, and what each one guarantees

| Stage | Notebook | What it does | Output | What it guarantees |
|---|---|---|---|---|
| 1. Collect | `01_collect.ipynb` | Calls each public API, pages it, waits between requests, stores each response with its URL | `raw` table, `pull_log` | Nothing is parsed at collection time, so a parser bug never loses data |
| 2. Clean and load | `02_clean_load.ipynb` | Turns raw JSON into staging rows, classifies family, detects duplicates, marks expired rows | `stg_job`, `stg_course`, `fact_daily_snapshot` | Every row has a source name, URL and a family |
| 3. Skills | `03_skills.ipynb` | Matches dictionary patterns in titles, tags, topics and descriptions on both sides | `fact_job_skill`, `fact_course_skill` | Both sides use the same skill identifiers |
| 4. Quality gates | `04_quality_gates.ipynb` | Runs 46 checks over the warehouse and raises on failure | `gate_results` | Nothing downstream runs on a failing warehouse |
| 5. Marts | `05_marts.ipynb` | Builds shares, gap index, thin coverage and learning paths | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `fact_family_path` | Every share is a ratio of two counted integers |
| 6. Site and docs | `06_site_and_docs.ipynb` | Renders the pages, the CSVs and the data dictionary | `site/`, `data/exports/`, `docs/reference/` | The published text is generated, not typed |

## 3. How the two sides are measured

| Measure | Definition as implemented | Where |
|---|---|---|
| Demand share | Postings naming the skill, divided by current postings (10,826 in the last run) | `mart_skill_gap.demand_share` |
| Supply share | Courses teaching the skill, divided by all courses (7,997) | `mart_skill_gap.supply_share` |
| Gap index | Demand share divided by the larger of supply share and 0.005 | `mart_skill_gap.gap_index` |
| Family demand share | Postings in the family naming the skill, divided by postings in the family | `mart_family_skill_gap.demand_share` |
| Thin coverage | 1 when fewer than 5 courses in all catalogs mention the skill | `mart_family_skill_gap.thin_coverage` |
| Hiring volume | Postings per family in the unfiltered feeds only (6,767 postings) | `mart_family_summary.feed_jobs` |
| New skills added | Skills a course teaches that the earlier courses in the path do not | `fact_family_path.new_skills` |

Two choices inside those definitions matter and are deliberate. The gap index floors supply at 0.005 so a skill with no course at all does not divide by zero; the effect is that a zero-supply skill ranks at the top with a finite number rather than infinity. And hiring volume is read only from unfiltered feeds, because the family-targeted queries are stratified by construction.

## 4. Why the measurement is built this way

| Design choice | The alternative it rejects | The reason |
|---|---|---|
| Count postings, not job titles | Weight by title seniority | Seniority is stated in a minority of postings and inconsistently, so a weighting would be an assumption |
| One dictionary for both sides | Separate vocabularies per side | A comparison needs the same object on both sides or the gap is an artefact of the vocabularies |
| Alias patterns with word boundaries | Substring matching | Substring matching turns "Javascript" into Java and "R&D" into R; the tests pin these four cases |
| Lexical matching, flagged | Model-based extraction | A model would add recall and remove reproducibility; the dictionary is auditable line by line |
| Family rules as CSV | Rules in Python | A reviewer can read and change a rule without touching code, and the run picks it up |
| Gates that stop the run | Warnings in a log | A published number that failed a check is worse than a missing one |

## 5. Phases, and what each one produced

The build ran in ten phases, each with an exit check rather than a date. Phase 9 repeats daily; the others were one-off and are recorded in `01_phase_plan.md`. The mapping from phase to repository artifact is in `02_phase_writeups.md`, one section per phase, naming the notebook or file that owns it.

## 6. What the method cannot do

The method measures what postings say and what catalogs list. It cannot measure what a learner retains, whether a course is any good, or what an employer will pay. Those are outside the data, and the limits are carried into every table rather than kept in a footnote: the posting count sits beside every share, the thin-coverage flag marks families where the evidence is small, and `09_assumptions_limitations.md` states the size of each known distortion.
