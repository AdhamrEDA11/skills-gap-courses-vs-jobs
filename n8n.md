# n8n: manual run button and run report

## What it is for
The data refresh itself runs in GitHub Actions (`.github/workflows/daily.yml`). The n8n workflow does not collect or transform any data. It starts that workflow on demand, watches it until it ends, and reports the outcome in one short message. File: `scheduling/n8n_trigger_workflow.json`.

## Two workflows, two jobs
- **`Skills gap pipeline: run, follow, report`** (21 nodes): the hand-operated run button. It has no schedule node and runs only when someone presses Execute. It dispatches `daily.yml`, follows the run and reports it.
- **`Skills gap: notify on run end`** (3 nodes, active): the automatic reporter. GitHub calls its webhook at the end of every refresh run, whatever the result, and it sends one ntfy message. It has no schedule of its own and never starts a pipeline run.
- The automatic daily refresh is carried by GitHub's own schedule in `daily.yml` (six slots: 00:17, 01:17, 02:17, 03:47, 05:47 and 13:07 UTC; the first one after the UTC date turns does the refresh and the rest exit early when today is already loaded). The fallbacks start, see that today is already loaded, and exit before collecting, and the notify job still reports that outcome.
- Same-day guard: `pipeline/ops/run.py` exits successfully when `data/history/skill_daily.csv` already has rows for today (UTC date). A manual press on a day that is already refreshed collects nothing and duplicates nothing. The message says so and the numbers are from the earlier run. `FORCE_REFRESH=1` (the `force` input of Run workflow on the Actions page) overrides it.
- Status of the GitHub schedule: proved. Runs with event `schedule` have published days unattended since 12 December 2026. A slot can still be delayed or dropped, which is why the day has several slots and a watchdog.

## The chain (21 nodes, each does real work)
1. Run by hand (manual trigger), then note the start time.
2. Dispatch `daily.yml` through the GitHub REST API (`workflow_dispatch`).
3. Wait, list the runs created since the press, pick the new run id.
4. Loop: wait 60 s, read the run status, repeat until it is completed.
5. Read every step of the run and record which stages passed or failed.
6. Run succeeded:
   - read the postings and courses totals from the run's exports;
   - read `model_verification.csv` (the model checks: referential integrity, unique keys, joins, country bridge, totals; the count is read from that file, not typed here);
   - read `pipeline_run.csv` for the status of each source;
   - send one green message with postings, courses, checks passed out of total, sources not ok, and the run link.
7. Run failed: send one red message naming the failed stage and the run link, then a Stop node ends the execution with an error that names the stage.

Tested on n8n Cloud: green path (ending at the same-day guard) and red path (against a failed run); both messages arrived.

## Automatic notification after every run
`daily.yml` ends with a `notify` job. It runs after the refresh job whatever its result (`if: always()`), checks out `main`, and runs `pipeline/ops/notify.py`, which posts one message straight to the ntfy topic (`https://ntfy.sh`). n8n is not in that path: the webhook that used to carry it was taken out on 4 December 2026, and both the secret and the workflows remain unused by it. The topic lives in the repository secret `NTFY_TOPIC`; the job prints a line and stops when the secret is unset. The body carries `status`, `skipped`, `run_id`, `run_url` and, when the run succeeded, `postings`, `courses`, `checks_passed`, `checks_total` and `sources_not_ok`, all read from the exports the run committed. On a failure the numbers are left out, because the checkout may still hold the previous day's files.

Inside n8n the three nodes are: a Webhook (POST, path `skills-gap-run-end`, answers 200 straight away), a Code node that turns the body into a title, message, tag and priority, and one HTTP Request to `https://ntfy.sh` that carries the credential. Green runs send "Skills gap: run green", a same-day-guard run sends "Skills gap: already refreshed", and a failure sends "Skills gap: run FAILED" with priority 5.

## Delivery: ntfy
Messages go by HTTP POST to `https://ntfy.sh`. The topic name is not in the repository, the workflow JSON or this file. It lives in an n8n credential named "ntfy topic" (type Custom Auth) whose JSON is `{"body":{"topic":"<your private topic>"}}`; n8n adds it to the request body of the two Send nodes. A copy is kept as the repository secret `NTFY_TOPIC`. On ntfy.sh anyone who knows a topic name can read and publish to it, so the name must stay private and long; if it leaks, make a new one, update the credential and the secret, and subscribe again. To use email or Telegram instead, replace the two Send nodes.

## Credentials
The 7 nodes that call GitHub need one **Bearer Auth** credential in n8n: Dispatch daily.yml, Find the run, Get run status, Get the stages, Read exported totals, Read model checks, Read source status. The token is a fine-grained personal access token for this repository only, with Actions set to Read and write. It stays inside n8n and is not in the JSON.

## Import and run
1. n8n: menu, Import from file, choose `scheduling/n8n_trigger_workflow.json`.
2. Create the Bearer Auth credential and select it on the 7 nodes.
3. Create the "ntfy topic" credential (Custom Auth, JSON above) and select it on the two Send nodes, then subscribe to the topic in the ntfy app.
4. Press Execute. Arabic step-by-step for a local install: `scheduling/n8n_self_hosted_ar.md`. Generator for the JSON: `scheduling/build_n8n_workflow.py`.

## Current setup in the n8n Cloud account
Both credentials exist: "Bearer Auth account" on the 7 GitHub nodes of the manual workflow, and "ntfy topic" (Custom Auth) on its two Send nodes and on the Send node of the notify workflow. The manual workflow starts from a Manual Trigger, so n8n's Publish button stays disabled for it; that is expected, because it runs only when someone presses Execute. The notify workflow is still published and active, so its production webhook answers if anything posts to it, but nothing in the pipeline has posted to it since 4 December 2026.

The account holds three workflows: the notify workflow, and two saved copies of the manual one. Four older copies were deleted on 3 December because they still contained the retired topic, and the retired topic no longer exists anywhere in the account.

A delivery test on 3 December published one message to a throwaway topic and one to the private topic, and both arrived. The webhook path was proved the same evening: a real GitHub run ended, the notify job posted to the webhook, n8n executed, and the message arrived on the private topic.
