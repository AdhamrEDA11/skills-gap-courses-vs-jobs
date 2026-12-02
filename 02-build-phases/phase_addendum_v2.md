# Addendum: depth, trends, salary, soft skills, automation

## Soft skills
Skills in the families `soft` and `business` (Communication, Business Analysis, Reporting, Agile) are matched by common words, so they are shown grey on the gap scatter, left out of the gap ranking, and left out of the role-path required skills. Column `mart_skill_gap.is_technical` marks the rest.

## Posting-date trends (page 7)
Dates cover only about 7 weeks (Himalayas from 14 Oct 2026 to 2 Dec; other sources from late Nov). The page shows each source's date range, then weekly share of Himalayas data postings per skill, weeks with fewer than 30 postings hidden. Fewer than 4 usable weeks, so the reading says "too short to call". No monthly trend is shown because there is no month of coverage that is comparable.

## Salary (page 2)
USD annual postings only (Himalayas and Jobicy), midpoint of posted min and max. Other currencies and periods are not converted. Median and middle 50% per role, seniority and skill; groups under 10 postings are hidden; sample size in every row. Skill medians are not adjusted for seniority.

## Automation
`.github/workflows/daily.yml` runs `run_daily.sh` daily at 01:17 UTC and can be started by hand (workflow_dispatch) or by the n8n workflow in `scheduling/`. `clean_load.py` exits with code 2 when a gate fails, which stops the run before anything is committed. History of daily skill shares is kept in `data/history/skill_daily.csv`.
