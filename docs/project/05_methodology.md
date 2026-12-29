# Methodology

> The approach the project takes, the stages it runs in, and the definitions behind every measure.

<!-- toc -->
**Contents**

- [The approach in one page](#the-approach-in-one-page)
- [Stages, and what each one guarantees](#stages-and-what-each-one-guarantees)
- [How the two sides are measured](#how-the-two-sides-are-measured)
- [Why the measurement is built this way](#why-the-measurement-is-built-this-way)
- [Phases, and what each one produced](#phases-and-what-each-one-produced)
- [What the method cannot do](#what-the-method-cannot-do)

<!-- /toc -->

## The approach in one page

The project uses a raw, clean and warehouse pattern, applied to the whole job market rather than to one employer. Each stage is one numbered notebook that owns its logic and leaves its outputs behind. The stages are ordered so that every published number is downstream of a gate, and no figure is written before the run has checked itself.

## Stages, and what each one guarantees

| Stage | Notebook | Output | What it guarantees |
|---|---|---|---|
| Collect | `01_collect.ipynb` | `raw` table, `pull_log` | Nothing is parsed at collection time, so a parser bug never loses data |
| Clean and load | `02_clean_load.ipynb` | `stg_job`, `stg_course`, `fact_daily_snapshot`, `dim_source`, `dim_country`, `job_country`, `pipeline_run` | Every row has a source name, URL and a family; every posting has a country decision and a `dedup_key` |
| Skills | `03_skills.ipynb` | `fact_job_skill`, `fact_course_skill` | Both sides use the same skill identifiers |
| Quality gates | `04_quality_gates.ipynb` | `gate_results` (every gate, and the reported-only check, two of them advisory) | Nothing downstream runs on a failing warehouse |
| Marts | `05_marts.ipynb` | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, the four `mart_country_*` tables, `mart_job_mix`, `mart_source_region`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country`, `fact_family_path`, `data/exports/`, `data/history/skill_daily.csv`, then the model checks (`model_verification.csv`) | Every share is a ratio of two counted integers, and the keys, references and totals of the whole model are checked before the site is written |
| Site and docs | `06_site_and_docs.ipynb` | `site/` (the project page, the dashboard and Sources), `docs/reference/`, `docs/phases/03_quality_gate_results.md` | The published text is generated, not typed |

The reads and writes of each stage, with the tables it touches, are in `05_architecture.md`, which is the design view of the same stages.

## How the two sides are measured

| Measure | Definition as implemented | Where |
|---|---|---|
| Demand share | Postings naming the skill, divided by current postings | `mart_skill_gap.demand_share` |
| Supply share | Courses teaching the skill, divided by all courses | `mart_skill_gap.supply_share` |
| Gap index | Demand share divided by the larger of supply share and a small floor | `mart_skill_gap.gap_index` |
| Family demand share | Postings in the family naming the skill, divided by postings in the family | `mart_family_skill_gap.demand_share` |
| Thin coverage | Set when fewer than a handful of courses in all catalogs mention the skill | `mart_family_skill_gap.thin_coverage` |
| Hiring volume | Postings per family in the unfiltered feeds only | `mart_family_summary.jobs_unfiltered_feed` |
| New skills added | Skills a course teaches that the earlier courses in the path do not | `fact_family_path.new_skills` |

Two choices inside those definitions matter and are deliberate. The gap index floors supply at a small value so a skill with no course at all does not divide by zero; the effect is that a zero-supply skill ranks at the top with a finite number rather than infinity. And hiring volume is read only from unfiltered feeds, because the family-targeted queries are stratified by construction.

## Why the measurement is built this way

| Design choice | The alternative it rejects | The reason |
|---|---|---|
| Count postings, not job titles | Weight by title seniority | Seniority is stated in a minority of postings and inconsistently, so a weighting would be an assumption |
| One dictionary for both sides | Separate vocabularies per side | A comparison needs the same object on both sides or the gap is an artefact of the vocabularies |
| Alias patterns with word boundaries | Substring matching | Substring matching turns "Javascript" into Java and "R&D" into R; the tests pin these four cases |
| Lexical matching, flagged | Model-based extraction | A model would add recall and remove reproducibility; the dictionary is auditable line by line |
| Family rules as CSV | Rules in Python | A reviewer can read and change a rule without touching code, and the run picks it up |
| Gates and model checks that stop the run | Warnings in a log | A published number that failed a check is worse than a missing one |

### Employment type, work mode and pay

Employment type and work mode are normalised once, in `pipeline/collect/normalise.py`, from committed rules, and the source's own string is kept beside the result. Salary stays in the currency the source states, with its sample size; the project does not convert currencies or estimate pay, because a conversion rate would be a second source of error that the postings do not state.

### Geography

A posting is placed in a country only when its location text means exactly one. The method, the lookup files and the reasons a posting stays unplaced are described in `07_source_mapping.md`, under the country rules. Country views use only placed postings and always show how many postings are left out, so a map is read as a map of the placed postings, not of the whole market.

## Phases, and what each one produced

The build ran in phases, each with an exit check rather than a date. One phase repeats daily; the others were one-off and are recorded in `01_phase_plan.md`. The mapping from phase to repository artifact is in `02_phase_writeups.md`, one section per phase, naming the notebook or file that owns it.

## What the method cannot do

The method measures what postings say and what catalogs list. It cannot measure what a learner retains, whether a course is any good, or what an employer will pay. Those are outside the data, and the limits are carried into every table rather than kept in a footnote: the posting count sits beside every share, the thin-coverage flag marks families where the evidence is small, and `09_assumptions_limitations.md` states the size of each known distortion.
