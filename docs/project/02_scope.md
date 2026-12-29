# Scope

> What the project covers, what it deliberately leaves out, and the rule behind each boundary.

<!-- toc -->
**Contents**

- [In scope](#in-scope)
- [Out of scope](#out-of-scope)
- [Boundary rules](#boundary-rules)
- [Scope decisions that could reasonably go the other way](#scope-decisions-that-could-reasonably-go-the-other-way)

<!-- /toc -->

## In scope

| Area | Covered | Where it lives |
|---|---|---|
| Job postings from public APIs | Job boards and employer career boards, current postings only | `notebooks/01_collect.ipynb`, `stg_job`, `v_job_current` |
| Free course metadata from public catalogs | Four sources | `stg_course` |
| One skill dictionary for both sides | Hard and soft skills with alias patterns | `reference/skill_dictionary.csv`, `dim_skill` |
| Role family classification | Fifteen families, rules held as data, per-source labels first then title and tag patterns | `reference/role_families.csv`, `stg_job.role_family` |
| Countries | Country of each posting from its location text, the country dimension and the job-country bridge, aggregates with the unplaced share, a world map | `pipeline/collect/geo.py`, `dim_country`, `job_country`, `mart_country_*` |
| Demand and supply measures | Demand share, supply share, gap index, thin coverage, per skill and per family | `mart_skill_gap`, `mart_family_skill_gap` |
| Coverage paths | A short ordered path of courses per family, ranked by new skills added | `fact_family_path` |
| Quality control | Gate checks and model checks that stop a run before publication | `notebooks/04_quality_gates.ipynb`, `gate_results` |
| Publication | The project page, the interactive dashboard, a sources page, the documents, the poster, and the published set the Power BI model reads | `site/`, `data/published/` with `data/history/`, the release PDFs, and the private Sheet the pipeline mirrors for reading |
| Automation | Daily collection, tests, PDF build, commit, deploy, one notification message | `.github/workflows/daily.yml`, `docs.yml`, `pages.yml` |

## Out of scope

| Not covered | Why | Consequence a reader will see |
|---|---|---|
| Paid courses, degrees, bootcamps | The question is what free supply covers; adding paid catalogs would answer a different question | Supply share is measured against free courses only, and the site says so on every page |
| Course quality, completion or employment outcomes | No public source reports completion for these catalogs, and inferring it would be invention | The project measures coverage, not effectiveness |
| Salary conversion between currencies | No exchange rate is applied anywhere; a converted number would be an estimate | Salary is shown only as stated, in its own currency, with the count of postings that state one |
| LinkedIn, Indeed, Glassdoor and similar | Their terms prohibit automated collection; each was recorded as blocked in the source register | They appear in `03_source_register.md` as blocked, not worked around |
| Soft-skill measurement depth | Free-text mentions of soft skills are lexical matches, not assessments | Soft skills are flagged in every table and hidden by default |
| Posting-level republication | Job API terms forbid passing postings on | `data/raw.db`, the SQL Server warehouse, `stg_job.csv`, `fact_job_skill.csv` and `fact_daily_snapshot.csv` are git-ignored |
| Real-time figures | Collection is a daily batch, rate-limited by the sources | Every page states the run date |
| Rendering the Power BI report | Power BI Desktop is not run in automation | `dashboard/measures-model.dax` and `build-guide.md` ship; the measures are not executed here |
| Non-English catalogs and postings | The catalogs collected are English-language | Language is recorded where the source states it, and no translation is attempted |
| Job-level deduplication across markets | Duplicates are detected by company plus title plus country within a run | A posting seen on two sites in the same country counts once, and the surviving row keeps the higher-priority source. Separate listings for the same company and title count separately when they resolve to different countries, and a single listing that names several countries still counts once |

## Boundary rules

Four rules decide the edge cases, and each one is enforced somewhere rather than promised:

| Rule | What it means in practice | Enforced by |
|---|---|---|
| Free and public only | A source is used only through a public API, an open licence, or a page whose robots rules and terms permit it, at a polite rate | Source register; gate G8 on provenance; the delay the collector waits between requests |
| Provenance on every row | Every staging row carries `source_name` and `source_url`; a row without them fails the run | Gate G8, `test_every_row_has_source` |
| No invention | No estimate, no interpolation, no currency conversion, no filled-in salary | Salary fields stay null; the site states the count of postings that carry one |
| One dictionary for two sides | A skill is the same object on the demand side and the supply side, or the comparison is meaningless | `dim_skill` is the only join key between `fact_job_skill` and `fact_course_skill` |

## Scope decisions that could reasonably go the other way

| Decision taken | Alternative | Why this way |
|---|---|---|
| Hiring volume per family read only from unfiltered feeds | Count all postings per family | Family-targeted queries are stratified by design, so their counts are not proportional; using them would overstate the families with more queries |
| Family-targeted queries kept, but only for skills | Drop them | They widen skill vocabulary at little cost, and skills are shares within a family, which the stratification does not distort |
| Duplicates collapsed by company, title and country | Keep every posting | The same role on two sites would otherwise double-count demand |
| Expired postings kept in staging, excluded from current | Delete them | History and the daily snapshot need them; `is_active` and `v_job_current` do the filtering |
| Soft skills in the dictionary, flagged | Leave them out | They are the largest measured gaps (Communication, Collaboration, Leadership) and hiding them would misreport supply; the flag lets a reader exclude them |
