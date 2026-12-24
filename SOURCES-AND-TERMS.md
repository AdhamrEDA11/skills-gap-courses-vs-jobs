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
| MIT Learn (OCW) | CC BY-NC-SA, attribution and non-commercial | Course title, subject metadata and link, published in `data/published/`, credited on the Sources page |
| MITx Online | MIT terms, metadata only | Metadata and link, published in `data/published/`, credited on the Sources page |
| Microsoft Learn Catalog | Microsoft API terms, section 3.b: no scraping, no building databases from the data, no copying, no redistribution or resale of data obtained through the API | Aggregate statistics only: courses, free share, hours (average, median, histogram), level mix, certificate share and updated-recently share, by provider and by skill. No Microsoft Learn row, title, source_id, URL, description or free text is published, in `data/published/` or in any history file |
| freeCodeCamp | BSD-3-Clause | Curriculum structure. Counted in the totals; no per-course row is published, which one line in `pipeline/warehouse/publish.py` would change |

Catalogues that block automated access or limit it by their terms are not collected: Kaggle Learn, Google Cloud Skills Boost, Stanford Online, OpenLearn, HarvardX and Saylor Academy. Nothing bypasses a bot challenge.

## The published set

Power BI reads `data/published/` in this repository, not the private spreadsheet. The folder is rebuilt by every successful run from `data/exports/`, and `pipeline/warehouse/publish.py` holds three allowlists: which tables are published, which columns of each, and which course providers may have per-course rows at all. A column that is neither published nor excluded with a written reason stops that table from publishing, and `tests/test_publish.py` fails the run on any column outside those lists, so a new column is a decision rather than a leak.

Published, fifteen tables: the eight dimensions, `dim_catalog`, and then the course catalogue per provider with the aggregates that stand in for a provider whose rows may not be published (`mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`). Everything else the model reads is already committed under `data/history/` - the twelve marts, `gate_results`, `pipeline_run`, `fact_course_skill` and `fact_family_path` - so the manifest points at those files instead of copying them a second time.

Per-course rows are published only for MIT OpenCourseWare and MITx Online. The switch fails closed: a source that is not on it refuses to publish rather than passing through, so a new catalogue cannot become public by appearing in a collector. Job postings are never published in any shape: `stg_job`, `fact_job_skill`, `fact_daily_snapshot` and `job_country` stay in the warehouse, and the daily workflow refuses to commit one if it ever appears in the folder.

A published cell must be a label or a number. The test fails the run on a string over 200 characters, on HTML, and on a cell shaped like a sentence rather than a title, and that guard covers the history files the manifest points at as well as `data/published/`. It catches a title column that starts carrying a summary; it does not catch a short description that fits in one line.

`manifest.json` carries the run date, when it was generated, the row count and sha256 of each published table, and a `history` section with the path, row count and sha256 of every history file the model reads instead.

### Why the course-to-skill mapping stays in the history file

`data/history/fact_course_skill.csv` holds `course_key` to `skill_id` pairs, including those derived from the Microsoft Learn catalogue. This is a stated position, not an oversight: the pair carries no title, no URL, no description and no content, the skill assignment is our own derivation rather than a copy of anything Microsoft publishes, and an internal key is not a copy of their data. Nothing else joins it: no Microsoft Learn title, URL, description or free text may enter a history file, and the cell guard above enforces that on the history files themselves.

What would change our mind: a request from Microsoft, or their terms changing. Either would remove the Microsoft Learn rows from that file, and the derived aggregates would stop covering that source.

### What was published before this switch, and from when

`data/history/fact_family_path.csv` carried Microsoft Learn course titles and source URLs publicly from 2026-12-05, the first day the table was written, to 2026-12-07: 89 rows of its 123 (52 Microsoft Learn (module), 29 (course), 8 (learning path)), each with the course title, the provider label and a `learn.microsoft.com` link. The same rows were rendered on the site's page 5 (courses per skill) and page 6 (learning paths per role family).

From the next run on, the history writers and those two pages publish course rows only for providers on the switch, which is MIT OpenCourseWare and MITx Online. The days already written are left as they are rather than rewritten: rewriting committed history is a bigger risk than a past that is described accurately. `tests/test_history_public.py` fails the run if any history file or either of those pages carries a course row from a provider that is not on the switch.

Takedown path: if Microsoft asks for removal, the Microsoft Learn rows are dropped from `data/history/fact_family_path.csv` and `data/history/fact_course_skill.csv` in one commit, the derived aggregates stop covering that source, and the site pages rebuild from the filtered tables on the next run.

## Notes

- The full register with access findings and decisions is in `docs/analysis-design/03_source_register.md`.
- The project is a non-commercial analysis. Skill matching is by word match and shows mentions, not proficiency.
- Source terms change. If a source asks for removal, its rows can be dropped from the next run.

## A disclosed exposure in the commit history, 16 December 2026

The archive rebuild (`.github/workflows/rebuild-archive.yml`, `pipeline/warehouse/rebuild_course_day.py`) wrote the full per-course
table for seven archived days into `data/history/course/<day>/stg_course.csv` and committed it. That table carries
Microsoft Learn's per-course rows and the catalogues' description and instructor text, which this project's own switch in
`pipeline/warehouse/publish.py` keeps out of everything it publishes. The files were removed from the tree and from `HEAD` in
225bc37, and the rebuild now writes its inputs to an ignored `.work/` directory, stages only the four course marts and the
publish switch's rows, and has a test that fails if a full `stg_course.csv` appears in a committed day again.

They remain in the history of commit a9ecb40. Rewriting published history was considered and deliberately not done: the
run stamp, the released PDFs and every page footer name a head commit, and the external audit checked them by hash, so a
rewrite four days before delivery would make published documents cite commits that no longer exist. The exposure is
disclosed here rather than hidden, and the rewrite is scheduled as a planned job after delivery, with a full re-stamp and
re-release behind it.

The rule that follows, and stands: per-course rows never leave the machine that built them. Aggregates only, except the
providers on the publish switch.
