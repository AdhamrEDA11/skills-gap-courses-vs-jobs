# Scheduling
- `.github/workflows/daily.yml` runs every day at 01:17 UTC (and on manual `workflow_dispatch`, or on `repository_dispatch` with event_type `daily-refresh`): installs `requirements.txt`, runs `python pipeline/run.py` (notebooks 01 to 06), runs `tests/test_pipeline.py`, commits the refreshed site, notebooks, public exports and history, then calls `pages.yml` to deploy `site/` to GitHub Pages.
- `.github/workflows/pages.yml` deploys the `site/` folder (also on push to `site/**`).
- `n8n_trigger_workflow.json`: optional. Import into n8n; it calls the workflow dispatch API for `daily.yml`. A POST to `/repos/AdhamrEDA11/skills-gap-courses-vs-jobs/dispatches` with body `{"event_type":"daily-refresh"}` also starts it. Create an HTTP Header Auth credential with header `Authorization` and value `Bearer <token>` (repo + workflow scope).
- Raw data is not stored in git; every run pulls each source fresh. History is `data/history/skill_daily.csv` (aggregated shares per run).
