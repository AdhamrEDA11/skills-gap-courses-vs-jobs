# n8n: manual run button and run report

## What it is for
The data refresh itself runs in GitHub Actions (`.github/workflows/daily.yml`). The n8n workflow does not collect or transform any data. It starts that workflow on demand, watches it until it ends, and reports the outcome in one short message. File: `scheduling/n8n_trigger_workflow.json`.

## Design: manual trigger only
- The n8n workflow has no schedule node. It runs only when someone presses Execute.
- The automatic daily refresh is carried by GitHub's own schedule in `daily.yml` (01:17 UTC primary, 05:47 and 13:07 UTC fallbacks). The fallbacks start, see that today is already loaded, and exit before collecting.
- Reason: one automatic trigger, no duplicate triggering, and nothing depends on a laptop being on. n8n is the hand-operated path plus the report.
- Same-day guard: `pipeline/run.py` exits successfully when `data/history/skill_daily.csv` already has rows for today (UTC date). A manual press on a day that is already refreshed collects nothing and duplicates nothing. The message says so and the numbers are from the earlier run. `FORCE_REFRESH=1` (the `force` input of Run workflow on the Actions page) overrides it.
- Status of the GitHub schedule: at the time of writing no run with event `schedule` has been observed yet, so the automatic path is not yet proven. It is being checked against the 01:17 UTC cron.

## The chain (21 nodes, each does real work)
1. Run by hand (manual trigger), then note the start time.
2. Dispatch `daily.yml` through the GitHub REST API (`workflow_dispatch`).
3. Wait, list the runs created since the press, pick the new run id.
4. Loop: wait 60 s, read the run status, repeat until it is completed.
5. Read every step of the run and record which stages passed or failed.
6. Run succeeded:
   - read the postings and courses totals from the run's exports;
   - read `model_verification.csv` (the 72 model checks: referential integrity, unique keys, joins, country bridge, totals);
   - read `pipeline_run.csv` for the status of each source;
   - send one green message with postings, courses, checks passed out of total, sources not ok, and the run link.
7. Run failed: send one red message naming the failed stage and the run link, then a Stop node ends the execution with an error that names the stage.

Tested on n8n Cloud: green path (ending at the same-day guard) and red path (against a failed run); both messages arrived.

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
Both credentials exist and are attached: "Bearer Auth account" on the 7 GitHub nodes and "ntfy topic" (Custom Auth) on Send green message and Send red message. The workflow "Skills gap pipeline: run, follow, report" is saved. It starts from a Manual Trigger, so n8n's Publish button stays disabled for it; that is expected, because the workflow runs only when someone presses Execute. A delivery test published one message to a throwaway topic and one to the private topic, and both arrived.
