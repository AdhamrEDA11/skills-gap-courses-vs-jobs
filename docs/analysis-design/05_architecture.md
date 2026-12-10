# Architecture

> How data moves from the public sources to the site: stages, notebooks, quality gates, design decisions and risks.

<!-- toc -->
**Contents**

- [1. Pipeline at a glance](#1-pipeline-at-a-glance)
- [2. Stages](#2-stages)
- [3. Design decisions](#3-design-decisions)
- [4. Risks](#4-risks)
- [5. Quality gates](#5-quality-gates)
- [6. Automation](#6-automation)

<!-- /toc -->

## 1. Pipeline at a glance

The raw, clean and warehouse pattern, applied to the whole job market. Each stage is one numbered notebook that owns its logic. A thin entry point, `pipeline/run.py`, runs the notebooks in order; the daily automation calls only that entry point.

<img src="analysis-design/diagrams/07-deployment.png" alt="Deployment diagram: the public sources, n8n Cloud, the GitHub repository and Actions runner, GitHub Pages and the reader, and the run result going back to n8n by webhook">

<p class="cap">Where it runs. One runner holds the code, the raw store of verbatim API responses as a local file, and a SQL Server service container that holds the whole warehouse for the length of a run; the repository keeps the code, the site, the documents and the history; Pages serves the site. Nothing runs on a server the project owns.</p>


<div style="break-before:page"></div>

## 2. Stages

<img src="assets/pipeline-canvas.svg" alt="Pipeline canvas: every collector, cleaning step, gate, mart, output and automation step as a node, with the connectors between them" style="width:100%">

<p class="cap">The pipeline as a node-and-connector canvas. Every node is a step of the code, from the sources through the six notebooks to the site and the commit. The poster edge is dashed because the poster is built by hand and is not part of the daily run.</p>

<img src="analysis-design/diagrams/05-sequence.png" alt="Sequence diagram: one automated run end to end, the scheduler, GitHub Actions, the runner, the warehouse and the repository, in order">

<p class="cap">One automated run over time. The schedule or a dispatch starts GitHub Actions, which checks out the repository and calls the runner; the runner writes raw, staging, facts, gates and marts into the warehouse; tests and the document PDFs follow; then a commit, a deploy to Pages, and the page URL comes back. After the job, whatever its result, one call goes to the n8n webhook, which sends the outcome to the phone. A failed gate raises before any of it is committed.</p>

<div style="break-before:page"></div>

| Stage | Notebook | Reads | Writes |
|---|---|---|---|
| 1. Collect | `01_collect` | Public APIs and repositories | `data/raw.db` |
| 2. Clean and load | `02_clean_load` | `raw.db`, `reference/role_families.csv` | `stg_course`, `stg_job`, dimensions |
| 3. Skills | `03_skills` | `reference/skill_dictionary.csv` | `fact_job_skill`, `fact_course_skill` |
| 4. Quality gates | `04_quality_gates` | The warehouse | `gate_results` (raises on failure) |
| 5. Marts | `05_marts` | Views | Marts, family paths, `data/history/skill_daily.csv`, `data/exports/` |
| 6. Site and docs | `06_site_and_docs` | Marts | `site/` (eight pages and a sources page), data dictionary, gate report |

Stage 2 also resolves the country of each posting (`pipeline/geo.py` with the committed lookups) and fills `dim_country` and the bridge `job_country`; gate group G12 checks that the country tables agree with the postings. The country is part of the `dedup_key`, so the same title at the same company in two countries is two current postings.

Source status is shown, not enforced: stage 6 reads `pipeline_run` and puts a notice on every page when a source returned an error in the latest run, and the source tables show for each source whether it was pulled in that run. A failed pull never fails the run; that source's postings come from its earlier stored rows.


## 3. Design decisions

| Decision | Reason |
|---|---|
| Skills are matched by dictionary with word-boundary rules, not by a language model. | Results are reproducible and auditable. Short or ambiguous words ("R", "Go", "C") use case-sensitive or anchored patterns, and notebook 03 prints which strings matched for risky skills. |
| Each source has its own cleaner, but all emit `stg_job` or `stg_course` with the same columns. | Adding a source never changes the model. |
| One snapshot per day, keyed by run date and entity. | A day cannot be written twice (see the same-day guard below). |
| A posting not seen in a run is marked inactive, not deleted. | The Himalayas terms ask for expired jobs to be removed from display, and history stays complete. |
| `source` and `source_url` are required columns, checked by a gate. | A row without a link back cannot load. |
| Hiring volume per family comes only from unfiltered feeds. | Family-targeted queries are used only for skills, so they cannot inflate a family. |
| Notebooks hold the logic; `pipeline/run.py` only executes them. | The work is readable and shows its outputs, and it still runs unattended. |


## 4. Risks

| Risk | Handling |
|---|---|
| Himalayas and Remotive terms restrict passing postings on. | The raw store, the warehouse and job-level exports are not published. The site shows aggregates with source links. |
| Free API shapes can change. | Raw is stored verbatim so cleaners can be re-run. |
| GitHub can delay or drop scheduled runs. | Fallback crons and the same-day guard. |
| Power BI Desktop is not available here. | DAX is written and reviewed, not executed. |


## 5. Quality gates

Any failed gate raises an error, so the daily run stops before the site is rebuilt or committed. What each gate covers is in the quality gate report (document 9).

| Gate | Checks |
|---|---|
| G1 | Rows were loaded for each source. |
| G2 | No empty title or URL. |
| G3 | No duplicate key (primary key enforced). |
| G4 | No posting date in the future. |
| G5 | Salary minimum is not above the maximum. |
| G6 | Skill hit rate is at least 50% of current postings, for each job source (catches broken descriptions). |
| G7 | At least 3 role families have 30 or more postings, and the unclassified share is below 25%. |
| G8 | Every posting and course has a source name and link. |
| G9 | The data dictionary matches the warehouse columns: no undocumented and no unknown column. |
| G10 | Country fields agree with the lookup files, and each source with enough postings resolves most of them to one country (catches a broken or emptied lookup). |
| G11 | Employment type and work mode are always one of their closed values, and each source that publishes an employment field states it for most postings. |
| G12 | `dim_country` is complete, the `job_country` bridge keeps single-country postings once and lists only countries a posting names, and `dedup_key` is set, unique among current postings and matched by every duplicate. |
| G13 | Every pull status of the day is `ok` or `partial:NNN`, and a source that serves rows shows the requests and raw records that produced them. |
| G14 | Every served row was collected in this run. |
| G15 | A source's clean rows are at least 60% of the median of its last 7 runs that returned rows. It needs 3 earlier runs before it judges anything, so a new project passes with that stated. |
| G16 | A source's clean rows are no more than twice the median of its last 7 runs that returned rows, so a feed that starts returning several times its normal volume is caught. It needs 3 earlier runs, exactly like G15. |
| G17 | Per employer board: the newest posting must be within 30 days (a board that has stopped producing is dropped from the run and named on the site), the median listing age is reported as an advisory figure next to the count, and the board's row count is compared with its own recent median as an advisory volume floor. A median age alone cannot separate a dead board from an employer that keeps evergreen listings, so it never blocks. |
| R1 | Rows dropped for an empty title are counted and logged. |


## 6. Automation

| Part | Behaviour |
|---|---|
| `daily.yml` | Runs once a day with two fallback times, on manual dispatch and on a `repository_dispatch` event. Installs requirements, runs `pipeline/run.py`, runs the tests, builds the document PDFs, commits and calls `pages.yml`. |
| Same-day guard | `pipeline/run.py` exits successfully before collecting when `data/history/skill_daily.csv` already has rows for today **and** `site/index.html` already shows today's date, so extra triggers do not refresh twice. When the rows exist but the site is behind (a run that stopped before publishing), it carries on and republishes. `FORCE_REFRESH=1` overrides it. |
| `pages.yml` | Builds and deploys `site/` to GitHub Pages. |
| n8n (optional) | A visible external trigger that sends the dispatch event. GitHub's own schedule is the permanent driver. |
