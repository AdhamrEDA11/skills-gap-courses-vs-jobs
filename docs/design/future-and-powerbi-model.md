# Will this project keep going, and how does the dashboard get built

Design note, 6 December 2026. Written for Adham. Every number here was measured on the repository, the run logs or the
live Sheet on 6 December 2026 unless it is marked as an estimate, and every external limit has its source at the end.
Nothing in this note is implemented: no code was pushed for it, the workflow is unchanged and the store was not touched.

## 0. The answer in one paragraph

It keeps going, and it is already cloud only in the parts that matter: the runner is ephemeral, the postings live in Neon,
the marts are in the Sheet and the repo, the site is on Pages, and nothing is stored on a laptop except the Power BI file
itself. What will stop it is not the pipeline. It is two ceilings that arrive at about the same time, in roughly three
months: the Google Sheet runs out of bytes at about 100 MB, and the git repository passes 1 GB of history because all 32
PDFs are rebuilt and committed every single day. Both are fixed with small, separate changes, and neither is urgent this
week. The Neon database, the Power BI model and the Actions minutes are all far from their limits.

## 1. What breaks first, in order

| # | What | The limit | Where it stands today | When it breaks | What Adham sees | The move |
|---|---|---|---|---|---|---|
| 1 | The Google Sheet | 100 MB per spreadsheet | 8.45 MB of text, growing 1.12 MB a day | **about 82 days, end of February 2027** (estimate from the mirrored CSVs) | the sync starts failing, tabs stop updating, the model shows the last good day | stop mirroring full history into the Sheet (section 5) |
| 2 | The git repository | 10 GB on-disk is the recommended maximum; 1 GB is where clones get slow | .git is 126 MB, growing about 11.9 MB a day | 1 GB in **about 73 days**; 10 GB in about 2.3 years | every run's checkout gets slower first, then clones and the Actions UI get sluggish | stop rebuilding and committing every PDF daily (section 5) |
| 3 | The Google Sheet, second ceiling | 20 million cells | 675,163 cells, growing 129,168 a day | about 150 days, early May 2027 | the same as row 1 | the same as row 1 |
| 4 | Neon network transfer | 5 GB a month, then compute is suspended until the next billing period | a few MB a month today | only if the whole job store is imported and refreshed daily, which crosses 5 GB a month once the store passes about 0.17 GB, in **the first year** | Power BI refresh fails with a connection error until the month resets | query the store, do not import all of it (section 5) |
| 5 | Neon storage | 1 GB per project, 20 GB per account, writes fail at the cap and nothing is deleted | empty | about **2.5 years** at the estimated 0.40 GB a year | the nightly load prints a failure, the dashboard keeps working on old data | upgrade, or archive closed versions (section 5) |
| 6 | Neon compute | 100 CU-hours a month per project, then suspended until the next billing period | seconds a day | only with heavy interactive use, 400 hours of running compute a month | the database refuses connections until the month resets | it will not happen from a daily load |
| 7 | The Power BI model | 1 GB per semantic model by default (10 GB upload from Desktop) | not built yet | decades, at roughly 10:1 compression of a 0.40 GB a year store | a refresh fails with a size error | none needed |
| 8 | GitHub Actions minutes | standard runners on a public repository are free | 34 minutes a day on a real run | never; the job timeout is 6 hours against 34 minutes used | nothing | none |
| 9 | Workflow artifacts | 500 MB of artifact storage on the Free plan, 90-day retention here | 1.18 MB per run, 1.5 MB in total right now | steady state about 106 MB, so never | nothing | none |

Two of these arrive together and they are the real answer to "will it fall apart": the Sheet and the repo both run out in
about two and a half months. Everything else has years of room. Neither failure loses data: the CSVs stay in the repo, the
postings stay in Neon, and both are recoverable by changing a source and re-syncing.

The Actions minutes deserve one line because it is the question people usually ask first: on a public repository, standard
GitHub-hosted runners do not draw on any included compute allowance and are not billed. The daily run costs nothing in
Actions minutes, however often it runs.

## 2. Cloud only: what still depends on a machine of his

| Piece | Where it lives | Depends on his machine? |
|---|---|---|
| The pipeline | GitHub-hosted runner, wiped after every run | no |
| The postings | Neon Postgres, Frankfurt | no |
| The marts and history | the repo's CSV files, and a mirror in his Google Sheet | no |
| The site | GitHub Pages | no |
| The documents | PDFs in the repo | no |
| The secrets | GitHub repository secrets | no |
| The dashboard file | Power BI Desktop on Windows | **yes, the .pbix is a file on his PC** |
| Authoring and refreshing the dashboard | Power BI Desktop | **yes, Desktop is a Windows application** |
| Admin of the database | the Neon console in a browser | no, a browser is enough |

Two things are worth saying plainly.

The first: the dashboard file is the one artefact that lives on his machine, and in Import mode it also holds a **copy of
the data** in that file. Microsoft's own description is that imported data "is always stored to disk", compressed by the
VertiPaq engine. If "no data on my machine" is meant strictly, the job store has to be read in DirectQuery mode, which
imports nothing and only keeps metadata. That is the mode I recommend for the postings (section 4), and it also solves the
Neon transfer limit in row 4 above.

The second: nothing else needs a laptop. The pipeline runs on GitHub, the store is Neon, the site is Pages, and the Sheet is
a browser. The only machine-bound step is building the report itself, and that is a Windows application by design, not a
choice this project made.

One thing that exists only on a laptop today is the design notes in `docs/design/`, and they do not matter: they are
documents, not data, and the store they describe is in Neon.

## 3. How the data reaches him, step by step

### 3.1 The marts, and the choice of source

Today the plan is: 27 aggregate tables from the private Google Sheet, through Power BI's Google Sheets connector. That
works and it is the friendliest thing to look at, but it is also the piece that runs out of bytes in 82 days (row 1).

The same 27 tables are already published as CSV files in the public repository, one file per table, committed every day.
They contain aggregates only, no postings, so publishing them is allowed by the job APIs' terms. Power BI can read them
directly over https with no sign-in, no size ceiling and no sync job, and every day's version stays in the git history.

Recommendation: read the marts from the repository CSVs and keep the Sheet as the place a person looks at the numbers. The
model then has no ceiling at all on its aggregate side, and the Sheet can stop carrying history.

### 3.2 The postings

One connection, through the native PostgreSQL connector: server the pooled Neon host, database `neondb`, user
`neondb_owner`, the password from the connection string Adham already has, SSL on. Two tables are loaded from it, and they
are loaded differently:

- `job_current` (about 22,000 rows): **Import**. It is small, it is the "what is open now" table, and imported it makes
  every slicer instant.
- `job_change` (about 1,900 rows a day, 0.40 GB a year): **DirectQuery**. Nothing is copied to his machine, the model
  stays small, and the Neon transfer limit is never touched, because only query results cross the network instead of the
  whole table.

That combination is a composite model, which Power BI supports. The dimensions used against the DirectQuery table should be
set to Dual storage so a single query can be folded to the database.

### 3.3 The steps he clicks

1. Open Power BI Desktop.
2. Get data, then Text/CSV or Web, and paste the repository CSV URL for each of the 27 tables. One query per table, named
   exactly as the tab is named today.
3. Get data, then PostgreSQL, and enter the Neon host, `neondb`, `neondb_owner` and the password. Import `job_current`;
   for `job_change` choose DirectQuery in the navigator.
4. Model view: create the relationships in section 4, including the inactive one.
5. Modelling, then New table: paste `dashboard/date-table.dax`, then Mark as date table on `Date`.
6. Save the .pbix. From then on, Home, then Refresh, is the whole update.
7. Optional and paid: Publish to a workspace, then Settings, then Refresh, then Schedule refresh. That needs a Power BI Pro
   licence (8 refreshes a day); the free licence can only refresh by hand in Desktop.

### 3.4 How long a refresh takes, and what a failure looks like

- The 27 aggregate tables are 88,991 rows in total today (675,163 cells), the largest a single day of 4,680 rows. An Import refresh of
  that is **seconds, not minutes**; I would put the whole model refresh at well under a minute at today's volumes. This is
  an estimate: I have no Power BI here to time it, and the honest way to know is the first refresh he runs.
- `job_current` adds 22,000 rows, a few seconds.
- `job_change` in DirectQuery is not refreshed at all. Each visual issues a query; Neon wakes from scale-to-zero in a few
  hundred milliseconds, and the as-of query is served by an index on `valid_from` and `valid_to`.
- A failed refresh shows a dialog in Desktop naming the table and the source error, for example "the credentials are
  invalid" or "could not connect to the server", and the report keeps the data it had. Nothing is lost and nothing is
  half-written. In the service, the same failure appears in the refresh history and the last good data stays in place. If
  the database is suspended because the month's CU-hours or transfer ran out, the message is a connection failure until the
  next billing period; that is the one failure mode with a wait attached, and it is the reason for the DirectQuery choice.

## 4. The model

### 4.1 The tables

Three groups.

**Dimensions, 9 tables, imported, one row per member:** `dim_skill` (key `skill_id`), `dim_source` (`source`),
`dim_country` (`country_iso2`), `dim_country_region` (`region_group`), `dim_source_region` (`region_group`),
`dim_role_family` (`role_family`), `dim_employment_type` (`employment_type_std`), `dim_work_mode` (`work_mode`),
`dim_catalog` (`source`).

**Aggregate facts and marts, 18 tables, imported, one block of rows per run date with `run_date` first:** `mart_skill_gap`,
`mart_family_summary`, `mart_family_skill_gap`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`,
`mart_country_reach`, `mart_source_family`, `mart_source_region`, `mart_source_country`, `mart_source_family_skill`,
`mart_job_mix`, `fact_family_path`, `fact_course_skill`, `gate_results`, `skill_daily`, plus `stg_course` (course detail,
key `course_key`) and `pipeline_run` (the run log, deliberately unrelated to everything).

**The postings, 2 tables from Neon:** `job_current` (one row per posting open now, key `job_key`) and `job_change` (one row
per posting per version, key `job_key` + `valid_from`). The unpublished bridge `fact_job_skill` (`job_key`, `skill_id`)
belongs to this group: it is job-level, so it is only ever in a private model.

**The Date table** is not a sheet tab. It is a DAX calculated table built from `skill_daily[run_date]`, one row per day,
marked as the date table. Everything that has a `run_date` relates to it.

### 4.2 Every relationship, 1 to many, single direction, one side filters the many side

Dimensions to facts and marts (28):

| One side | Key | Many side | Key |
|---|---|---|---|
| dim_skill | skill_id | mart_skill_gap | skill_id |
| dim_skill | skill_id | fact_course_skill | skill_id |
| dim_skill | skill_id | mart_family_skill_gap | skill_id |
| dim_skill | skill_id | mart_country_skill_gap | skill_id |
| dim_skill | skill_id | skill_daily | skill_id |
| dim_skill | skill_id | mart_source_family_skill | skill_id |
| dim_role_family | role_family | mart_family_skill_gap | role_family |
| dim_role_family | role_family | mart_family_summary | role_family |
| dim_role_family | role_family | mart_source_family | role_family |
| dim_role_family | role_family | fact_family_path | role_family |
| dim_role_family | role_family | mart_source_family_skill | role_family |
| dim_source | source | mart_source_family | source |
| dim_source | source | mart_source_region | source |
| dim_source | source | mart_country_coverage | source |
| dim_source | source | gate_results | source |
| dim_source | source | mart_source_family_skill | source |
| dim_source | source | mart_source_country | source |
| dim_catalog | source | stg_course | source |
| dim_country | country_iso2 | mart_country_summary | country_iso2 |
| dim_country | country_iso2 | mart_country_reach | country_iso2 |
| dim_country | country_iso2 | mart_country_skill_gap | country_iso2 |
| dim_country | country_iso2 | mart_source_country | country_iso2 |
| dim_country_region | region_group | dim_country | region_group |
| dim_source_region | region_group | mart_source_region | region_group |
| dim_employment_type | employment_type_std | mart_job_mix | employment_type_std |
| dim_work_mode | work_mode | mart_job_mix | work_mode |
| stg_course | course_key | fact_course_skill | course_key |
| stg_course | course_key | fact_family_path | course_key |

Date to the 15 history tables (all on `run_date`): `skill_daily`, `mart_skill_gap`, `mart_family_summary`,
`mart_family_skill_gap`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`,
`mart_source_family`, `mart_source_region`, `mart_source_country`, `mart_job_mix`, `fact_family_path`,
`fact_course_skill`, `gate_results`. That is 43 relationships in total, the number the load guide already quotes as 28
plus 15.

New, for the postings:

| One side | Key | Many side | Key | Mode |
|---|---|---|---|---|
| dim_source | source | job_current | source | active |
| dim_country | country_iso2 | job_current | country_iso2 | active |
| dim_role_family | role_family | job_current | role_family | active |
| dim_employment_type | employment_type_std | job_current | employment_type_std | active |
| dim_work_mode | work_mode | job_current | work_mode | active |
| job_current | job_key | fact_job_skill | job_key | active |
| dim_skill | skill_id | fact_job_skill | skill_id | active |
| Date | Date | job_change | valid_from | **inactive** |

### 4.3 The relationships that must not exist

- `job_change[job_key]` to `fact_job_skill[job_key]`. `job_key` is not unique in `job_change`, one posting has a row per
  version, so this would be a many-to-many and a skill filter would silently multiply posting counts. Skills attach to the
  current version through `job_current`, and a skill count for a past day is a measure (below), not a relationship.
- `Date[Date]` to `job_change[valid_to]`. A second active path from Date into the same table makes the filter ambiguous
  and Power BI would either refuse it or pick one and produce a number nobody can explain.
- `job_current` to `job_change`. Same reason: `job_key` is not unique on the many side, and it would let a country filter
  on the current table reach into history.
- Any bidirectional relationship. Every relationship in this model is single direction on purpose, including the ones where
  the many side happens to be unique: bidirectional filtering lets a filter climb from a mart into a dimension and out into
  an unrelated mart, which is how a report starts showing the wrong country.
- `Date` to `pipeline_run`. It is a run log read from the latest export, and its own `run_date` is what the health page
  reads.

### 4.4 The one measure that makes the store worth having

"Postings open on a day" cannot be a relationship, because a posting is open over a span of days, not on one. It is a
measure that reads the selected day and counts the versions that cover it:

```dax
Postings open on the selected day =
VAR d = MAX ( 'Date'[Date] )
RETURN
    COUNTROWS (
        FILTER (
            job_change,
            job_change[valid_from] <= d
                && ( ISBLANK ( job_change[valid_to] ) || job_change[valid_to] >= d )
        )
    )
```

Put `Date[Date]` on an axis and this gives the trend of open postings, one point per day, straight out of the change log.
Put it on a card with a single date selected and it gives that day's count. In DirectQuery it becomes one SQL query with
`valid_from <= d and (valid_to is null or valid_to >= d)`, which the index on `(valid_from, valid_to)` serves.

Two companions: "Postings first seen on the selected day" uses the inactive Date relationship with `USERELATIONSHIP`, and
"Postings gone on the selected day" counts `valid_to` equal to the selected day. Both are cheap.

For skills on a past day the measure needs the bridge, with `TREATAS` to push the selected skills into `job_change`. That is
the one measure that needs a performance test on real data before it goes on a page; if it is slow in DirectQuery, the
answer is a small aggregate view in the database (postings per skill per day), not a bigger model.

### 4.5 Which fields belong on which visual

| Page | Visual | Table and fields | Filter |
|---|---|---|---|
| Today | Cards | `job_current` count, distinct `source`, distinct `country_iso2`, median `salary_min` | none |
| Today | Bar, skill demand | `mart_skill_gap`: `skill`, `postings` | latest `run_date`, top 15 |
| Today | Matrix, source by family | `mart_source_family`: `source`, `role_family`, `postings` | latest `run_date` |
| Today | Slicers | `dim_skill`, `dim_country`, `dim_role_family`, `dim_work_mode`, `dim_employment_type` | n/a |
| Trend | Line, open postings | `Date[Date]` on the axis, the as-of measure | date range |
| Trend | Line, skill share | `skill_daily`: `skill`, `share` | selected skills |
| Skills gap | Matrix | `mart_skill_gap`: `skill`, `demand`, `supply`, `gap` | latest `run_date`, sort by gap |
| Skills gap | Scatter | `mart_skill_gap`: `demand` against `supply`, size `courses` | latest `run_date` |
| Countries | Map or bar | `mart_country_skill_gap`: `country`, `skill`, `postings` | one skill |
| Postings | Table | `job_change`: `title`, `company`, `country`, `salary_min`, `currency`, `posted_at`, `source_url` | the as-of measure = the selected day |
| Courses | Table | `stg_course` with `fact_course_skill`: `title`, `provider`, `level`, `is_free`, `source_url` | one skill |
| Health | Table and cards | `gate_results`, `pipeline_run`: gate, result, rows, `run_date` | latest `run_date` |

Every fact keeps its source name and URL as columns, so a reader can click through to the original posting or course. No
currency conversion anywhere: `currency` is a column, `salary_min` is as stated.

## 5. What I would change now, and what I would not

**Change, in this order, none of it tonight and none of it urgent this week:**

1. **Stop rebuilding all 32 PDFs every day.** It is 10.26 MB of the 12.99 MB site commit, every day, and it is why the
   repository passes 1 GB in about 73 days. `pipeline/build_docs.py` should hash each document's markdown and skip the ones
   that did not change, leaving the bundle plus the one or two documents that actually moved. That cuts the daily commit to
   about 3.5 MB and turns a 73-day problem into a two-and-a-half-year one. It is a small change to one builder and it has a
   test already (`pipeline/check_pdfs.py`) that would catch a document left stale.
2. **Point Power BI's 27 aggregate tables at the repository CSVs, and stop mirroring full history into the Sheet.** The
   Sheet then becomes a snapshot a person can read, roughly constant in size, instead of the thing that stops the model in
   82 days. If the Sheet must keep history, it can hold about 80 days of it at today's growth, and the three biggest tables
   (`fact_course_skill`, `mart_country_skill_gap`, `mart_family_skill_gap`) are 92% of that growth, so keeping only their
   latest day buys decades.
3. **Read `job_change` in DirectQuery and `job_current` in Import.** No copy of the postings on his machine, no model size
   problem, and the 5 GB a month Neon transfer limit is never approached. If he ever prefers Import for speed, refresh
   weekly rather than daily, which keeps a full year of history under the transfer limit.
4. **Measure the real churn on 8 December.** The 0.40 GB a year figure behind every Neon estimate comes from a two-day
   fixture at 8.7%, not from real postings. The second load prints the real number, and if it is 20% instead of 8.7% the
   storage estimate becomes 0.9 GB a year and the 1 GB ceiling arrives in about a year, not two and a half.

**Not change:**

- The published marts and the CSV contract. They are the reason the model can be rebuilt from git alone if Neon ever goes
  away, and they are what makes the aggregate side have no ceiling.
- The same-day guard, and never forcing a run to make a step print something. It is what keeps the run count, the CU-hours
  and the git history honest.
- Aggregates only in public. The postings stay in a private database, out of artifacts, out of commits and out of the site.
- The change-row design itself. A daily snapshot of the postings would be 22,000 rows a day and about 4.5 GB a year in the
  database, which the free tier could not hold for two months.
- The 90-day artifact retention, the three cron entries and the pinned runner image. All three are cheap and they work.

## 6. Sources

- GitHub Actions billing, public repositories free on standard runners:
  https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub Actions limits, 6-hour job, 20 concurrent jobs on Free, artifact storage allowance:
  https://docs.github.com/en/actions/reference/limits
- GitHub repository limits, 10 GB on-disk recommendation, 100 MB per file, 2 GB push:
  https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits
- Neon plans and limits, 1 GB per project, 20 GB per account, 100 CU-hours, 5 GB network transfer, suspension at the limit,
  writes failing at the storage cap, scale to zero after five minutes:
  https://neon.com/pricing and https://neon.com/docs/introduction/plans
- Google Sheets limits, 20 million cells or 100 MB, and the September 2026 doubling from 10 million:
  https://support.google.com/docs/answer/37603 and
  https://workspaceupdates.googleblog.com/2026/09/doubled-cell-limits-in-google-sheets-now-generally-available.html
- Power BI Import stores data on disk, DirectQuery imports nothing, composite models:
  https://learn.microsoft.com/en-us/power-bi/connect-data/service-dataset-modes-understand
- Power BI default semantic model size 1 GB, Desktop upload 10 GB:
  https://learn.microsoft.com/en-us/power-bi/enterprise/service-premium-large-models
- Power BI scheduled refresh, Pro 8 a day, Premium or PPU 48 a day, paused after two months of inactivity:
  https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh
- Power BI Desktop is a Windows application:
  https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop
- Power Query PostgreSQL connector, Import and DirectQuery, cloud connection:
  https://learn.microsoft.com/en-us/power-query/connectors/postgresql
- Power Query connector index, including Google Sheets:
  https://learn.microsoft.com/en-us/power-query/connectors/
