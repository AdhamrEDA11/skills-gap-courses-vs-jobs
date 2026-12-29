# Operations

> How to run the project, what to check after a run, what fails and how to recover, and how to change a rule.

<!-- toc -->
**Contents**

- [Commands](#commands)
- [What a run does, in order](#what-a-run-does-in-order)
- [One run, from trigger to published page](#one-run-from-trigger-to-published-page)
- [After a run, check five things](#after-a-run-check-five-things)
- [Failures and recovery](#failures-and-recovery)
- [Changing a rule](#changing-a-rule)
- [Automation](#automation)

<!-- /toc -->

## Commands

| Task | Command | What it does |
|---|---|---|
| Full run | `python pipeline/ops/run.py` | Every stage in order, stopping on a failed gate |
| Part of a run | `python pipeline/ops/run.py 3 5` | Only the stages named, against the existing warehouse |
| Force a second run in a day | `FORCE_REFRESH=1 python pipeline/ops/run.py` | Bypasses the same-day guard |
| One source only | `SOURCES=arb,rema python pipeline/ops/run.py 1` | Collects only the named collectors |
| Tests | `python tests/test_pipeline.py` | Every test in the file, against the last warehouse, including the model verification |
| Rebuild the PDFs | `python pipeline/docs/build_docs.py --force` | Every document, from its markdown |
| Rebuild the diagrams | `python pipeline/model/build_diagrams.py` | The SVGs in `docs/assets/` (the draw.io set in `Analysis-and-Design/diagrams/` is `build_drawio.py`) |
| Verify the model | `python pipeline/warehouse/verify_model.py` | Every key, reference, bridge and total check, one line each; exits non-zero on any failure and writes `data/exports/model_verification.csv` |
| The poster | nothing to run | `poster/poster.png` is a committed file, and `poster/poster.pdf` is the same image on a 1920x1080pt page. The run does not build it: a poster that changed every run was a poster nobody could quote |

The run needs Python and the packages in `requirements.txt`. WeasyPrint also needs the pango libraries, which the workflows install.

## What a run does, in order

| Step | Effect | If it fails |
|---|---|---|
| Collect | Writes raw responses to `data/raw.db`, one `pull_log` row per source | A source that answers 403 or 429 is recorded as `partial` with the pages it did return, or as an error when it returned none; the run continues with the other sources |
| Clean and load | Rebuilds the SQL Server warehouse from scratch | The run stops: there is no warehouse to check |
| Skills | Writes `fact_job_skill` and `fact_course_skill` | The run stops |
| Gates | Writes one `gate_results` row per check, then raises if any failed | The run stops before anything is published |
| Marts | Builds the views and every mart, the coverage paths, the history block and `data/exports/`, then runs the model checks | The run stops, and the model checks name the failing check |
| Site and docs | Writes `site/` (the project page, the dashboard and Sources), the data dictionary and the gate report | The site keeps its previous version, which is dated, so the staleness is visible |

## One run, from trigger to published page

<img src="../../Analysis-and-Design/diagrams/04-activity.png" alt="Activity diagram: trigger, same-day guard, notebooks, tests, PDFs, the gate decision, the commit, the deploy and the notification, with the two stop paths">

<p class="cap">One run end to end. The guard decides whether the run happens at all; the gate decision is the only path to a commit; the stop paths leave the published site as it was, still dated from its last successful run.</p>

## After a run, check five things

| Check | Query or file | What good looks like |
|---|---|---|
| Every source reported | `select source, status, requests, records_raw, records_clean from pipeline_run where run_date = '<date>'` | One row per source, status ok, requests above zero |
| Every gate passed | `select gate, scope, passed, detail from gate_results where passed = 0` | No rows |
| The counts moved for a reason | `select count(*) from v_job_current` compared with the previous day | A change explained by a source, not by a rule change |
| The history has one block per day | `select run_date, count(*) from fact_daily_snapshot group by 1` | One row per skill per day |
| The model checks passed | `data/exports/model_verification.csv`, column `result` | Every row is `pass` |

## Failures and recovery

| Symptom | Likely cause | What to do |
|---|---|---|
| A source returns zero rows | API changed, or the endpoint is refusing | Read `pipeline_run.status` and the notice at the top of every dashboard view; check the source register for its terms; do not raise the request rate |
| A run stops at gate G6 | Skill hit rate below the threshold for one source | Inspect the source's description field; a markup change usually empties it |
| A run stops at gate G7 | Unclassified share above the threshold | A source changed its category labels; add a rule to `reference/role_families.csv` |
| A source answers HTTP 429 or 403 partway through a pull (too many requests, or a refusal), as Himalayas does on some days | A 429 is retried with a capped backoff first: a few tries per request, with a doubling wait up to a cap, and a bounded wait added per source and for the run. If the retries clear it the pull carries on and the day can be whole; if they do not, the source is stopped for that run. A 403 stops at once, with no retry. The stop is recorded as `partial:429` or `partial:403` in `pipeline_run`, and a red "Partial pull in the latest run" notice naming it appears on every dashboard view, because the run holds fewer of its postings than a complete pull | Nothing to fix. The rows kept are real and nothing is estimated or filled in; do not force a second refresh the same day, the next scheduled run starts a fresh sample |
| A source reports `error:capped` | Its pull reached the safety bound on pages while the source still had more | The rows kept are real and the day is short; the status is not `ok`, so the run is red and the site keeps the last complete run. Read the source's terms before raising `PAGE_CAP` in `01_collect.ipynb`, then re-run. Nothing to fix in the data: no row is estimated or filled in |
| A source fails outright and returns no rows | The source is stopped for that run, its status is recorded as `error`, and a red "Pull failed in the latest run" notice naming it appears on every dashboard view | Nothing to fix; its rows come from the earlier stored pull, and its row count is not today's |
| A run stops at gate G10, G11 or G12 | Country fields disagree with the lookup, a value is outside its closed set, or the country tables or `dedup_key` disagree with the postings | Read the gate detail; fix the lookup file or the loader, not the rows |
| A run stops at the model checks | A key repeats, a reference does not resolve, or a total disagrees | Run `python pipeline/warehouse/verify_model.py` and read the lines marked FAIL |
| A run stops at gate G8 | Rows without source name or URL | A collector stopped writing the URL field; fix the collector, do not patch the rows |
| The site shows an old date | The site stage did not finish, or the run was skipped by the guard | Rerun with `FORCE_REFRESH=1` after the cause is fixed |
| A PDF is missing | `docs.yml` failed | Run `python pipeline/docs/build_docs.py --force` and read the error; the check fails when a document produces no pages |

## Changing a rule

| Change | Where | What to watch afterwards |
|---|---|---|
| Add or fix a skill | `reference/skill_dictionary.csv` | The hit-rate gate and the four negative tests in `test_skill_matching` |
| Add a family rule | `reference/role_families.csv` | The unclassified share in `mart_family_summary`; a rule that is too broad moves volume between families |
| Add a source | A collector in `notebooks/01_collect.ipynb`, a row in `dim_source`, a mapping in `02_clean_load.ipynb` | `03_source_register.md` and the terms decision first; gate G1 after |
| Add a country name or a place | `reference/country_lookup.csv`, `place_lookup.csv`, `location_phrases.csv` | Gate G10 and `mart_country_coverage` (the not-placed reasons); a name shared by two countries must stay out of the place lookup |
| Change a gate | `notebooks/04_quality_gates.ipynb` | The gate count in `03_quality_gate_results.md` is generated from the run, so it updates itself |
| Change the document design | `docs/assets/docs.css` and `pipeline/docs/build_docs.py` | Every PDF rebuilds; check a first page and a figure page before committing |

## Automation

| Workflow | Trigger | What it does |
|---|---|---|
| `daily.yml` | On a fixed daily schedule, with fallbacks | Runs every stage (including the model checks), the tests, the PDFs, then commits the refreshed notebooks, site, docs and history |
| `docs.yml` | On demand: its push trigger is commented out, so a document change is built when it is dispatched | Builds every PDF and fails if a document produces no pages |
| `pages.yml` | A push to `site/`, a dispatch, or a call from another workflow | Publishes the site folder to GitHub Pages |
| `commit-tests.yml` | A push to `main` | Runs the daily run's test list on the commit and names the tests a fresh clone cannot answer |
| `watchdog.yml` | Every second hour at :05 | Dispatches a refresh when the day has no run that succeeded or is still going |
| `rebuild-archive.yml` | When `daily-refresh` finishes, and a 14:40 UTC fallback | Rebuilds a stored day's course tables from its own raw snapshot |
| `site.yml` | On demand | Re-renders the coverage block and republishes the site, with no data refresh |
| `sheet-binding-check.yml` | On demand | Proves the Sheets identity authenticates and the Sheet sync works, with no warehouse |
| `notify`, a job inside `daily.yml` | After every refresh, whatever its result | Posts the run result straight to the ntfy topic, which delivers one message to the phone: the numbers on a green run, the run link on a failure, and one line when the run found today already refreshed. The step fails the job when the message does not land: ntfy must acknowledge it with an id, and the id must be read back from the topic |

The two later daily attempts exist because a scheduled run can be dropped. Each one exits early when today is already in the history, so the cost of a fallback that is not needed is a few seconds. The workflows use the built-in token to commit and deploy, so no login for git is stored anywhere. Three repository
secrets exist and none of them is a login: `MSSQL_SA_PASSWORD` for the throwaway container, `NTFY_TOPIC` for the
notification, and `N8N_WEBHOOK_URL`, which is unused and kept only in case n8n is wanted again. The topic itself never appears in the repository,
the workflow files or the documents.
