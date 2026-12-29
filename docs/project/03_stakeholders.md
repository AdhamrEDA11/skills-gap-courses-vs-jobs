# Stakeholders

> Who the project serves, the question each one arrives with, and what each of them must not expect.

<!-- toc -->
**Contents**

- [Who cares, and what each one needs](#who-cares-and-what-each-one-needs)
- [What each stakeholder must not expect](#what-each-stakeholder-must-not-expect)
- [Responsibilities](#responsibilities)

<!-- /toc -->

## Who cares, and what each one needs

| Stakeholder | The question they arrive with | What they need from the project | Where they get it |
|---|---|---|---|
| Learner choosing a specialisation | What does this role actually require, and can I learn it free | Skills per family with demand counts, ranked courses that add the most new skills, hours per course | The dashboard's family, skills and paths views; `fact_family_path` |
| Learner checking a specific skill | Is this skill worth my time | Demand share, supply share and gap index for one skill, with the posting count behind it | The Skills & pay view; `mart_skill_gap` |
| Instructor or curriculum designer | What is nobody teaching | Skills with high demand and low supply, and families flagged as thin coverage | The course supply and skill gap views; `thin_coverage` in `mart_family_skill_gap` |
| Hiring or people analyst | How does our family compare with the market | Postings per family, share of the unfiltered feed, salary-stating share | The role families view; `mart_family_summary` |
| Learner or analyst asking where postings are open | Which countries do postings name, and how many are not placed in one country | Placed postings per country, the not-placed share, listed counts in their own column | The Geography view; `mart_country_summary`, `mart_country_coverage` |
| Data reviewer | Can I trust these numbers | Source register with terms and decisions, field-level mapping, gate results, KPI definitions | `03_source_register.md`, `07_source_mapping.md`, `03_quality_gate_results.md`, `08_kpis.md` |
| The person who runs it | Did last night's run work | Run status per source, gate results, one command that reproduces everything | `pipeline_run`, `gate_results`, `README.md`, `11_operations.md` |
| Portfolio or assessment reviewer | Is this a real data project | Requirements with traceability, phase record, risk register, tests, CI runs | `04_requirements.md`, `06_planning.md`, `01_phase_plan.md`, `tests/`, Actions runs |

## What each stakeholder must not expect

| Stakeholder | Not provided | Why, in one line |
|---|---|---|
| Learner | A prediction of whether they will get hired | No outcome data exists for these catalogs or postings |
| Learner | A course ranking by quality | The catalogs publish no completion or rating data that covers more than a fraction of rows |
| Instructor | A claim that a skill is untaught anywhere | The measurement covers the free courses of four catalogs, not the whole market |
| Analyst | A market-wide hiring count | Eight source feeds: five remote-first or European boards, three employer career-board systems |
| Analyst | Salary benchmarks in one currency | No conversion is applied, by rule |
| Reviewer | A dashboard that answers questions the data cannot | The dashboard reports what the postings and catalogs state, and says so beside every figure |
| Operator | A guarantee of daily freshness | Sources can refuse or rate-limit; the run records what happened per source and a gate stops publication on failure |

## Responsibilities

| Role | Who | What they own |
|---|---|---|
| Author and owner | Adham Reda | The question, the dictionary, the family rules, the documents |
| Automation | GitHub Actions, `daily.yml`, and `pipeline/ops/notify.py` posting to an ntfy topic | Collection, tests, PDF build, commit, deploy, a notification; six daily slots, so a dropped run has another chance |
| Gate | `notebooks/04_quality_gates.ipynb` | The right to publish: a failed gate stops the run before the site is written |
| Reviewer | Anyone reading the site or the PDFs | The judgement of whether the answer is useful, which the project does not make for them |
