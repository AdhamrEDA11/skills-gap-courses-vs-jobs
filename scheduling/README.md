# Scheduling
- `.github/workflows/daily.yml` runs `run_daily.sh` every day at 01:17 UTC and commits the refreshed docs/, exports and history. It has workflow_dispatch so it can also be started by hand or by n8n.
- `n8n_trigger_workflow.json`: import into n8n; it only calls the GitHub dispatch API. In n8n create an HTTP Header Auth credential named for GitHub with header `Authorization` and value `Bearer <token>` (token needs repo + workflow scope) and attach it to the HTTP node. n8n is optional: GitHub already runs the schedule.
- Each run pulls every source fresh, so raw data is not stored in git. History lives in data/history/skill_daily.csv (aggregated shares per day).
