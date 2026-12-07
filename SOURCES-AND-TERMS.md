# Sources and terms

This repository publishes aggregated results and course catalogue metadata. It does not redistribute job postings.

## Job sources (aggregates only)

Himalayas, Remotive, Arbeitnow, Jobicy, Remote OK, and the public career-board APIs of Greenhouse, Lever and Ashby. Each is read through its public API, within its stated limits (one request per employer per day for the career boards; one call a day for Remotive and Remote OK). Posting text, posting-level exports and raw API responses are not committed: `data/raw.db*`, `data/warehouse.db` and the whole of `data/exports/` are git-ignored (the folder is rebuilt by every run and mirrored into a private spreadsheet), and the daily workflow refuses to commit a posting-level file. What is published are counts, shares and rankings per skill, role family, country and source. Where a source asks for credit or a link back, the site credits it on the Sources page.

## Job sources probed and refused

Probed on 7 December 2026 with the same test as every other job source: a public feed, no key, no payment, no registration, and a country and an employment type in the record. Recorded here so nobody probes them again.

| Source | What the probe found | Decision |
|---|---|---|
| Bundesagentur für Arbeit Jobsuche (Germany), `rest.arbeitsagentur.de/jobboerse/jobsuche-service` | HTTP 403 with the client id its own documentation publishes | Refused: no access |
| ReliefWeb (UN OCHA), `api.reliefweb.int` | v1 answers 410 (retired); v2 answers 403, "not using an approved appname", which is an approval gate | Refused: registration gate |
| EURES (EU), `ec.europa.eu/eures` | the public search endpoint answers 405 to the request shape its own front end uses, and no API is published | Not used: undocumented |
| USAJobs, `data.usajobs.gov` | a free key is required | Refused: key gate |

Verified and parked rather than refused: the Swedish Public Employment Service JobSearch API, `jobsearch.api.jobtechdev.se`, answers without a key, licenses the ads CC0, and carries 39,824 current ads with country, employment type and working hours as fields. It waits on a decision, so it is not collected: a capped pull by occupation, its own segment label, and skills read from its `must_have` and `nice_to_have` concept ids instead of matching Swedish text against an English dictionary.

## Course catalogues (metadata and links)

| Source | Terms as read | Use here |
|---|---|---|
| MIT Learn (OCW) | CC BY-NC-SA, attribution | Course title, subject metadata and link |
| MITx Online | MIT terms, metadata only | Metadata and link |
| Microsoft Learn Catalog | Microsoft API terms, content not to be re-hosted | Metadata and link, credit to Microsoft |
| freeCodeCamp | BSD-3-Clause | Curriculum structure |

Catalogues that block automated access or limit it by their terms are not collected: Kaggle Learn, Google Cloud Skills Boost, Stanford Online, OpenLearn, HarvardX and Saylor Academy. Nothing bypasses a bot challenge.

## The published set

Power BI reads `data/published/` in this repository, not the private spreadsheet. The folder is rebuilt by every successful run from `data/exports/`, and it is an allowlist in code (`pipeline/publish.py`) in two parts: which tables, and which columns of each. A column that is neither published nor excluded with a written reason stops that table from being published, and `tests/test_publish.py` fails the run on any column outside those lists, so a new column is a decision rather than a leak.

From the job side the published set carries counts, shares and rankings per skill, role family, country and source, the dimensions that name them, and the run's gate results. Posting-level rows are never published in any shape: `stg_job`, `fact_job_skill`, `fact_daily_snapshot` and `job_country` stay in the warehouse, and the daily workflow refuses to commit one if it ever appears in the folder.

From the course side the published set carries catalogue metadata and numbers only, per course: `course_key`, title, provider, `source_url`, the licence terms, price, rating, hours, level and language, and the keys that link a course to a skill and to a role-family path. Not published: the catalogue's own description of a course, the names of its instructors, and the free-text topics lifted from its listing. Those stay in the warehouse, and course-side numbers reach the aggregates as counts and shares by skill.

`manifest.json` sits beside the files with the run date, when it was generated, and for each table its row count and sha256, so a reader can tell a stale day from a fresh one and a half-written file from a whole one.

## Notes

- The full register with access findings and decisions is in `docs/analysis-design/03_source_register.md`.
- The project is a non-commercial analysis. Skill matching is by word match and shows mentions, not proficiency.
- Source terms change. If a source asks for removal, its rows can be dropped from the next run.
