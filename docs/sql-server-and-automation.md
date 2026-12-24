# The SQL Server warehouse, the automation and the notifications

> **Dated record, 3 December 2026.** Every figure below is that day's. The current state is the site and the run's own pages; this file is kept as the record of the migration and is not updated figure by figure.

This document records what was changed in the pipeline on 3 December 2026, why it was changed, how the pieces fit
together now, and what was proved. It is written for a reader who has to trust the numbers and run the thing without
asking questions.

---

## 1. Purpose

The project joins two public data sets, job postings and free course catalogs, into one warehouse, and publishes an
eight page site, a set of documents and a poster from it. Every row keeps its source name and URL, nothing is
estimated, and the whole refresh runs on GitHub Actions.

Until 3 December the warehouse was one database file built on the runner. It is now Microsoft SQL Server 2022, running
as a service container on the same runner, for one job, and thrown away at the end of it. Only the warehouse changed
engine. The raw store, the verbatim API responses, is still a local file on the runner that never enters the repo, and
it must stay that way: the job APIs do not allow their postings to be republished, and the raw store never leaves the
machine.

---

## 2. What changed, and why

| Change | Before | Now | Why |
|---|---|---|---|
| Warehouse engine | one file on the runner, `data/warehouse.db` | SQL Server 2022 Developer in a service container | It is the engine the roles in the data ask for, and the schema can be written the way it would be in a real warehouse |
| Schema | DDL inside the notebooks | T-SQL in `sql/schema/*.sql`, applied at the start of each run | Types are explicit, views and marts are real objects, and the schema is versioned in the repo |
| Connection layer | the built-in driver | `pipeline/warehouse/wh.py` over pyodbc and ODBC Driver 18 | One place for the connection, the parameter handling and the small query API the notebooks use |
| Ordering | whatever the file returned | explicit `ORDER BY` tie-breakers on every ranked query | With no ties left open, the same data gives the same order on any engine |
| Text comparison | byte comparison in the file | `Latin1_General_100_BIN2` collation | Case sensitive comparison, as before, so identifiers do not silently fold |
| Status of a short pull | recorded as `ok` | `partial:403` or `partial:429`, and a notice on every site page | A source that stops partway is now stated instead of looking fine |
| Notification | manual, from the n8n run button | a `notify` job posts to ntfy after every run | A run reports itself without anyone pressing anything |

The raw store (`data/raw.db`), the warehouse file and the job level exports stay git-ignored. Only aggregates are
published. Nothing about that changed.

---

## 3. How the warehouse works now

### 3.1 The container

`daily.yml` declares one service:

```yaml
    services:
      mssql:
        image: mcr.microsoft.com/mssql/server:2022-CU28-ubuntu-22.04
        env:
          ACCEPT_EULA: "Y"
          MSSQL_PID: Developer
          MSSQL_SA_PASSWORD: ${{ secrets.MSSQL_SA_PASSWORD }}
        ports:
          - 1433:1433
```

The runner pulls the image, starts the container and waits for its health check. On the first main run that took 16
seconds, and the step reported `mssql service is healthy`. The container lives for the length of the job and is
destroyed with it, so there is no server to patch, pay for or back up.

### 3.2 The connection

`pipeline/warehouse/wh.py` builds the connection string from the environment:

| Setting | Default | Note |
|---|---|---|
| `MSSQL_HOST` | `localhost` | the service container publishes 1433 on the runner |
| `MSSQL_PORT` | `1433` | |
| `MSSQL_DATABASE` | `skillsgap` | created by the loader if missing |
| `MSSQL_SA_PASSWORD` | required | repository secret, never in the repo |
| `MSSQL_DRIVER` | `ODBC Driver 18 for SQL Server` | installed by a step when the runner image lacks it |

`Encrypt=yes;TrustServerCertificate=yes` keeps the traffic encrypted and skips certificate validation, which is
correct for a throwaway container on the same machine. The wrapper reads every result completely, so a second statement
never meets an open result on the same connection, sends float NaN and numpy scalars as NULL, and offers `execute`,
`executemany`, `bulk`, `script` (batches separated by `GO`), `commit`, `rollback` and `close`.

A readiness step runs before the notebooks: `python pipeline/warehouse/wh.py wait` polls for a login for up to 180 seconds and
prints the server version when it gets one. On the first main run it printed `Microsoft SQL Server 2022 (RTM-CU28)
(KB5125472) - 16.0.4325.4`.

### 3.3 The schema

`sql/schema/*.sql` is plain T-SQL: staging tables for jobs and courses, dimensions (source, skill, country, employment
type, work mode), the bridge fact tables, the views the site reads, the marts, and the operations tables
`pipeline_run` and `gate_results`. The load notebook applies it from scratch on every run, which is why a fresh
container is enough and why the model checks can compare the whole structure.

Column types are SQL Server types: the data dictionary built from the live database lists 154 `nvarchar` columns and
no generic type names.

### 3.4 Ordering and collation

Two changes came with the engine, both deliberate:

- **Explicit tie-breakers.** Every ranked query ends with a deterministic key, for example `order by jobs desc,
  skill_id`. Before, ties fell back to whatever order the file happened to store; now the order is a property of the
  query. The comparison run found six differences, all of them this class or a column type, listed in section 6.
- **Binary collation.** `Latin1_General_100_BIN2` makes comparison and sorting exact and case sensitive, matching the
  behaviour the numbers were built on.

### 3.5 What is not in the warehouse

`data/raw.db` holds the verbatim responses and stays on the runner. The warehouse file does not exist any more in CI.
The job level exports (`stg_job.csv`, `fact_job_skill.csv`, `fact_daily_snapshot.csv`) and the job country bridge are
never written to the repo. Only the aggregates the site and the documents read are committed.

---

## 4. The run, step by step

`.github/workflows/daily.yml` has three jobs.

| Job | What it does | When |
|---|---|---|
| `refresh` | the container, the notebooks, the tests, the PDFs, the poster, the commit | schedule, dispatch, repository dispatch |
| `deploy` | calls `pages.yml`, which uploads `site/` and deploys it | after a refresh that was not skipped |
| `notify` | posts the result to the ntfy topic | after the refresh, whatever its result |

The `refresh` job, in order:

1. `actions/checkout@v4`, then Python 3.12 with the pip cache.
2. `pip install -r requirements.txt`.
3. ODBC Driver 18, installed only when the runner image lacks it.
4. `python pipeline/warehouse/wh.py wait`, the readiness gate.
5. `python pipeline/ops/run.py 1 6`: the six notebooks in order, collect, clean and load, skills, gates, marts, site and
   documents. The same-day guard exits here with `skipped=true` when `data/history/skill_daily.csv` already has rows
   for today and `site/index.html` already shows today's date; when the rows exist but the site is behind, it carries on
   and republishes instead of leaving the site stale for the rest of the day.
6. `python tests/test_pipeline.py`: 25 checks against the warehouse that was just built.
7. `build_docs.py`, `build_master.py`, `build_powerbi.py`: every document PDF, the 72 page master, the Power BI guide.
8. `build_poster.py`: the poster, with the figures read from this run's exports.
9. Commit and push as `daily-refresh <actions@users.noreply.github.com>`, only when the diff is not empty.

The workflow asks for `contents: write`, `pages: write` and `id-token: write`, because the repository's default token
is read-only. `main` has no branch protection and the `github-pages` environment has no required reviewers, so nothing
in the path waits for a person.

### 4.1 What happens when SQL Server does not start

- The image defines a health check, so a container that fails to come up fails the job at `Initialize containers`,
  before any step runs.
- If the container is up but logins are refused, `wh.py wait` gives up after 180 seconds, exits 1, and the job fails
  at that step.
- Either way the tests, the PDFs, the poster and the commit step do not run, the `deploy` job is skipped because it
  needs `refresh`, and the previous commit and the live site stay exactly as they were. Nothing partial is published.
- The next fallback cron (05:47 or 13:07 UTC) starts the whole thing again, because the day still has no history rows.
- The `notify` job still runs and sends the failure message, so a broken morning is not silent.

### 4.2 What still needs a person

Nothing in the daily path. The only manual items are housekeeping, listed in section 9.

---

## 5. The notification chain

```
daily.yml  --(notify job, notify.py, POST JSON)-->  ntfy.sh topic  -->  phone
```

Until 4 December the chain went through an n8n webhook, a Code node and an HTTP node. n8n was taken out of it that
morning, because the n8n Cloud trial ends about 16 December and deleting the instance would have ended the alerts.
The `N8N_WEBHOOK_URL` secret and the n8n workflows still exist and are unused by the notify path.

- The topic is kept in the repository secret `NTFY_TOPIC` and is masked in the log. When the secret is unset the job
  prints one line and stops, so a fork does not fail. Any network or parsing error prints a warning and exits 0, so a
  notice can never fail a refresh.
- `pipeline/ops/notify.py` builds the facts: `status`, `skipped`, `run_id`, `run_url` and, for a successful run,
  `postings`, `courses`, `checks_passed`, `checks_total`, `sources_not_ok`, all read from the exports the run
  committed. On a failure the numbers are left out, because the checkout may still hold the previous day's files.
- The same script turns them into a title, message, tags and priority and posts one JSON body to `https://ntfy.sh`.
  The titles and text are the ones the n8n Code node produced, so nothing changed for the reader.
- The step does not take the POST as proof that the message arrived. It requires ntfy's own acknowledgement (a 2xx
  answer carrying a message `id` and `time`), then reads the topic's cache back (`GET /<topic>/json?poll=1&since=<time-2>`)
  and requires the same `id` there. A missing or empty `NTFY_TOPIC` fails too, because posting nowhere is the same
  silence. Exit codes: 0 sent and verified, 1 no topic, 3 send or verification failed. The step carries no
  `continue-on-error`, so a dead alert turns the workflow red.
- Messages: `Skills gap: run green` with postings, courses, model checks and sources not ok; `Skills gap: already
  refreshed` for a same-day guard run; `Skills gap: run FAILED` at priority 5 with the run link.

The second n8n workflow, `Skills gap pipeline: run, follow, report`, is the hand-operated run button. It has no
schedule, starts from a Manual Trigger, and is what to press when a run must be started by hand.

---

## 6. Proof

### 6.1 The previous engine against SQL Server, on the same data

Both engines were run over the same collected data on a branch, before the merge. The figures in this section are the 3 December 2026 migration runs, kept as the record of that comparison; the pipeline has since grown to 116 gates, and the current counts are on the live dashboard.

| Measure | Previous engine | SQL Server |
|---|---|---|
| Notebooks 02 to 06 | 4 m 54 s | 6 m 11 s |
| Model checks | 72 of 72 | 72 of 72, identical `model_verification.csv` |
| Quality gates | 80 of 80 | 80 of 80 |
| Differences found | reference | six, all accounted for |

The six differences, each explained:

| Where | Difference | Why |
|---|---|---|
| `fact_family_path` | one row | tie order in a path ranking, now fixed by an explicit tie-breaker |
| site pages 1, 5, 6, 7 | a few cells | the same tie order |
| `data_dictionary` | column types | SQL Server types instead of the file's affinities |

### 6.2 The first main run

Run [47175777206](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/actions/runs/47175777206), 3 December,
started 18:36:55 UTC, refresh job 29 m 22 s, then build 10 s and deploy 11 s. Every step succeeded:

| Step | Time |
|---|---|
| container start and health check | 16 s |
| `wh.py wait` | under 1 s, SQL Server 2022 CU28 |
| `01_collect` | 1,351 s |
| `02_clean_load` | 107 s |
| `03_skills` | 172 s |
| `04_quality_gates` | 3 s |
| `05_marts` | 8 s |
| `06_site_and_docs` | 4 s |
| tests | 2 s |
| document PDFs | 41 s |
| poster | 15 s |
| commit and push | 4 s |

The commit it produced, `01ccd83`, carried the site, the notebooks, the exports, the history and every PDF.

### 6.3 Numbers from the runs

| Run | When (UTC) | Engine | Postings | Courses | Gates | Result |
|---|---|---|---|---|---|---|
| 47113472956 | 3 Dec, morning | previous engine | 24,375 | 7,996 | 80 of 80 | success |
| 47175777206 | 3 Dec 18:36 | SQL Server | 22,188 | 8,002 | 80 of 80 | success |
| later runs | 3 Dec, evening | SQL Server | see the site | see the site | 80 of 80 | success |

The posting count moved because one source returned less that day, not because of the engine. The evidence is in
section 7.1.

### 6.4 Documents and site

- `docs/pdf/Analysis-and-Design.pdf`: 72 pages before and after the migration, page 2 is the project summary and is
  exactly one page, checked by rendering pages 2 and 3 and looking at them.
- Every other PDF kept its page count.
- The ten site files served by Pages are byte-identical to the files in the repo, and page 7 shows
  `Quality gates (80 passed, 0 failed)`.

---

## 7. Known limits

### 7.1 Himalayas answers 429 partway through, on some days

Himalayas is one source of eight. The collector takes a 1,200 posting unfiltered feed (60 pages of 20, at 2.0 seconds
between requests) and a role-family sample (55 terms, up to 6 pages each, 330 requests maximum). Both stop on HTTP 403
at once, and both retry a 429 with a capped backoff before stopping: four tries per request, 10 s doubling to a 60 s
cap per wait, at most 4 minutes added per source and 15 minutes for the run. Whatever was fetched before the stop is
kept, and the stop is recorded as `partial:429`.

The same behaviour predates the migration, so it is the source, not the load path:

| Run | Feed | Queries | Records per request | Stop |
|---|---|---|---|---|
| 2 Dec 18:42 (previous engine) | 60 requests, 1,200 | 184 requests, 3,680 | 20.0 | HTTP 429 |
| 2 Dec 19:41 (previous engine) | 60, 1,200 | 58, 1,160 | 20.0 | HTTP 429 |
| 2 Dec 20:10 (previous engine) | 60, 1,200 | 155, 3,100 | 20.0 | HTTP 429 |
| 3 Dec 03:37 (previous engine) | 60, 1,200 | 329, 6,505 | 19.8 | HTTP 429 at the last request |
| 3 Dec 13:44 (previous engine) | 60, 1,200 | 330, 6,597 | 20.0 | none, complete |
| 3 Dec 18:37 (SQL Server) | 60, 1,200 | 165, 3,257 | 19.7 | HTTP 429 |

A live re-query on 3 December at 19:18 UTC, at the collector's own 2.0 second cadence, got 36 consecutive HTTP 200
answers with 19 or 20 postings per page, and the feed still served deep pages (`totalCount` 121,727). Page size and
pagination are unchanged; the API simply refuses further requests after a varying number of them. The site is behind
Cloudflare and sends no rate-limit headers, so the refusal is IP and window based, which is consistent with a runner
that shares its address with other tenants.

What this means for the numbers: the 1,200 posting feed, which the family shares and page 2 are built on, is identical
in both runs. The posting total moves with the query sample. Since 3 December the run says so on every page, and the
status is `partial:429` rather than `ok`. Since 4 December the collector retries a 429 with the capped backoff above
before it records the stop, so a block that lifts inside those caps no longer shortens the day; a block that outlasts
them still ends as `partial:429`, stated on every page.

### 7.2 The schedule fires late

Every run before 4 December was started by a dispatch or a push, and a four-slot probe on 3 December saw no
`scheduled` event at all, which at the time looked like a scheduler that never fires. It was a sample that was too
small. On 4 December the 01:17 UTC slot did fire, at 02:00:21Z, 43 minutes late (run 47248184554), and it is the only
`schedule` event in the repository's history. A scheduled event can also be dropped under load, so a slot cannot be
relied on for a particular time.

The automatic trigger is therefore the 01:20 UTC dispatch wake: it checks whether the day already has a refresh run and
dispatches only when it has none, and if a late cron run arrives afterwards the same-day guard in `run.py` stops it from
doing a second refresh. The three cron entries stay in `daily.yml` as the backstop, since they cost nothing and cover a
day on which the wake does not fire.

### 7.3 Smaller limits

- The poster step runs with `continue-on-error: true`, so a broken poster passes the run and the old poster stays.
- `ubuntu-latest` and `mcr.microsoft.com/mssql/server:2022-latest` are moving tags. The second resolved to 16.0.4325.4
  on 3 December.
- The notification path no longer depends on the n8n Cloud trial. It depends on ntfy.sh being reachable, and since 5
  December a send that does not land fails the notify job instead of printing a warning: a run nobody hears about is the
  failure the alert exists to prevent.
- A source that answers 403 stops at once and is stated. A 429 is retried with a capped backoff (four tries per
  request, at most 4 minutes added per source and 15 minutes for the run) and is then stated as `partial:429` if it
  still refuses. Nothing promises a complete pull, and a day that ends short is not re-pulled; the next scheduled run
  starts a fresh sample.

---

## 8. Where everything lives

| Path | What it is |
|---|---|
| `.github/workflows/daily.yml` | the refresh, the deploy call and the notification job |
| `.github/workflows/pages.yml` | uploads `site/` and deploys it |
| `.github/workflows/docs.yml` | builds every PDF on a clean machine, without committing |
| `pipeline/warehouse/wh.py` | the SQL Server connection and the readiness gate |
| `pipeline/ops/run.py` | runs the notebooks in order, with the same-day guard |
| `pipeline/ops/notify.py` | posts the run result to the ntfy topic |
| `pipeline/ops/notices.py` | the notice text for a failed or partial pull |
| `sql/schema/*.sql` | the T-SQL schema, applied on every run |
| `scheduling/n8n_trigger_workflow.json` | the manual run button, importable |
| `n8n.md` | how the two n8n workflows are wired |
| `docs/pdf/Analysis-and-Design.pdf` | the master document |

---

## 9. Housekeeping still open

| Item | Why it is open | What it needs |
|---|---|---|
| Temporary probe cron `17 14 * * *` | proves GitHub fires schedules at all | remove it once the 01:17 UTC run has proved the schedule |
| The schedule path | zero scheduled runs so far | watch the 4 December 01:17 UTC run |
| Power BI file | the guide and the design pages exist, the file does not | build it, then check the measures against the marts |
| n8n trial | about 12 days left, no longer in the notify path | only the manual run button and the unused `N8N_WEBHOOK_URL` secret depend on it |
| Poster step | `continue-on-error: true` | decide whether a broken poster should fail the run |
| Image tags | `ubuntu-latest`, `2022-latest` | pin both if runs must be reproducible byte for byte |
