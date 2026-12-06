# Keeping the postings: a permanent job-level store and the path into Power BI

Design note, 5 December 2026. Nothing here is built into the run yet and nothing was created in any Google account.

## 0. The gap

The model keeps aggregates: `mart_skill_gap` has one row per skill per stored day. Filter the Date table to 2 December
and every visual answers for that day's counts, because the marts now keep every stored day. What no table holds is the
postings themselves, so a report can never say *which* jobs were open on 2 December. That is the thing Adham asked for.

One constraint decides the whole design: the job APIs do not allow passing their postings on to other job boards. The
public site and the public repository may show counts and skill shares. The postings can only ever live in a **private**
store that Adham controls. A public BigQuery dataset, a public bucket or a committed CSV are all out.

## 1. The three options, against the vendor's own documentation

| | BigQuery | Cloud SQL | Partitioned Parquet in Google Drive |
|---|---|---|---|
| What it is | columnar warehouse, SQL, partitioned tables | a managed MySQL/PostgreSQL/SQL Server instance | files in his own Drive folder |
| Permanent history | yes, once billing is enabled | yes | yes, as long as the files are kept |
| Hard limit that decides it | the sandbox deletes tables after 60 days | none technical; it is cost | 15 GB shared with Gmail and Photos |
| Cost at our volume | $0 inside the free tier (see below) | about $49 a month before storage | $0 |
| Needs a card | yes, to leave the sandbox | yes | no |
| Power BI reads it directly | yes | yes, through the engine's connector | **no** |

### BigQuery

- **The 60-day rule is real.** Google's sandbox page says: "All BigQuery datasets have a default table expiration time,
  and all tables, views, and partitions automatically expire after 60 days", and "Running unsupported features without a
  linked Cloud Billing account returns a `billingNotEnabled` error".
  https://cloud.google.com/bigquery/docs/sandbox
- **Billing is required to keep anything.** The same page says you use the sandbox without "providing a credit card or
  creating a billing account", which is exactly why tables expire. The pricing page states "Every project that you create
  has a billing account attached to it. Any charges incurred by BigQuery jobs run in the project are billed to the
  attached billing account." https://cloud.google.com/bigquery/pricing
- **Inside the free tier the bill is $0.** Queries: "The first 1 TiB of query data processed per month is free", then
  $6.25/TiB. Storage: "The first 10 GiB is free each month" (active and long-term), then $0.000031507 per GiB-hour
  active, about $0.023 per GiB-month. Same page.
- **At our size that is years of headroom.** One day of postings is about 1.3 MB of Parquet (section 3). A year is about
  0.5 GB compressed, roughly 1.5-2 GB as BigQuery counts logical bytes. The free 10 GiB covers about five years; queries
  over it scan far less than the free 1 TiB a month.

### Cloud SQL

- No free tier for an instance that stays up. Enterprise edition is priced per vCPU-hour and per GiB-hour: $0.0413 per
  vCPU-hour and $0.007 per GiB-hour in the region table on https://cloud.google.com/sql/pricing. The smallest practical
  instance, 1 vCPU with 3.75 GiB, is about **$49 a month** before storage and network: 730 hours x (0.0413 + 3.75 x 0.007).
- It needs a billing account, a public IP with SSL or a firewall rule, and a gateway or allow-list for Power BI. For half
  a gigabyte a year it is the wrong shape: a server to keep patched in order to hold files that never change.

### Parquet in Google Drive

- Free: "Each Google Account includes up to 15 GB of storage, which is shared across Gmail, Google Drive, and Google
  Photos." https://support.google.com/drive/answer/9312312 . A year of snapshots is about 0.5 GB, so it fits, but it
  spends the same quota his mail and photos use.
- Private by default, no billing, no instance, and the files are readable by any tool that speaks Parquet.
- **Power BI cannot read it.** Microsoft's connector index lists Google Analytics, Google BigQuery, Google BigQuery
  (Microsoft Entra ID) and Google Sheets, and no Google Drive connector:
  https://learn.microsoft.com/en-us/power-query/connectors/ . The Parquet connector itself says: "The Power Query Parquet
  connector only supports reading files from the local filesystem, Azure Blob Storage, and Azure Data Lake Storage Gen2."
  https://learn.microsoft.com/en-us/power-query/connectors/parquet . So Drive is an archive, not a report source.

## 2. How Power BI reads each one

- **BigQuery: directly, and this is the only option where the report itself can list the postings.** The connector page
  lists Power BI (semantic models) and Power Query Online, authentication by Google account or service account, and both
  **Import** and **DirectQuery**: https://learn.microsoft.com/en-us/power-query/connectors/google-bigquery . Import a
  partitioned `fact_job_snapshot` table, relate `run_date` to the same `Date` table the marts already use, and a filter on
  an old date returns that day's postings, with the skill and country columns already in the row.
- **Cloud SQL: directly, through the connector for its engine** (SQL Server, PostgreSQL or MySQL), but the report then
  depends on an instance that has to stay up and reachable.
- **Drive: not directly.** Two workarounds exist and both are worse than they look. Downloading the file by hand breaks
  refresh. A Python script connector can read Drive with a service-account key, but it needs a personal gateway for
  scheduled refresh, and the key becomes another credential to protect.
- **The Sheet stays the source for the marts either way.** It already carries the 27 aggregate tabs that Power BI loads,
  and it is readable by the Google Sheets connector. Detail is a second source, not a replacement.

## 3. The table: `fact_job_snapshot`

One row per posting per run, keyed by `(run_date, job_key)`, partitioned by `run_date`.

| Column group | Columns |
|---|---|
| key | `run_date`, `job_key`, `source`, `source_id` |
| what it was | `title`, `company`, `posted_at`, `expires_at`, `source_url` |
| derived attributes | `seniority`, `employment_type_std`, `work_mode`, `region_group`, `country_iso2`, `country_method`, `role_family`, `is_data_job`, `is_duplicate`, `is_active` |
| pay, as stated | `salary_min`, `salary_max`, `currency`, `salary_period` (no conversion, ever) |
| skills | `skill_count`, `skill_ids` (pipe-joined ids; the long form stays in `fact_job_skill`) |

`description` is never copied. It is the bulk of the row and it is the part that makes a posting a piece of ad copy; the
derived columns plus title, company and url are what a person needs to read a row and click through. `tags` and the raw
source payload are dropped for the same reason.

Size, measured rather than guessed:

- On the real course catalogue, `stg_course` is 8,012 rows at 436 bytes a row as CSV and 63 bytes a row as ZSTD Parquet,
  so Parquet is 14.4% of the CSV bytes (measured tonight with duckdb 1.5.6).
- A posting row without its ad text is about 400 bytes of CSV, so about 58-65 bytes of Parquet.
- At today's 21,830 postings that is **about 1.3 MB a day**: 38 MB for 30 days, 114 MB for 90, 460 MB for a year. The
  skill links add roughly 0.3-0.6 MB a day at the same rate.
- The sizing fixture run tonight (21,830 synthetic rows, real column list, repetitive values) came out at 0.32 MB a day.
  That is a floor, not an estimate: synthetic values repeat and compress far better than real titles and urls.

Retention: keep every day. A year is under half a gigabyte, so the only reason to cut would be a hard limit, and neither
BigQuery's free 10 GiB nor Drive's 15 GB forces one. If a cut is ever needed, drop whole partitions by `run_date`, which
is what partitioning is for.

## 4. What changes in the pipeline and the schedule, and what it costs

1. Notebook 05, immediately after the export step: run `pipeline/job_snapshot.py` to write `data/job_history/<run_date>.parquet`.
   The file is local and git-ignored, exactly like `raw.db` and `stg_job.csv`. The run does not become slower in any way
   that matters: writing 22k rows to Parquet took 1.0 s locally, including reading a 72 MB input CSV.
2. A load step, only once a store exists and a credential is in place: `bq load` (or the BigQuery client) the day's file
   into `job_snapshot.fact_job_snapshot`, partition on `run_date`. That is one command per day and it belongs in the run,
   not in a person's hands.
3. Nothing in the schedule changes. The same 01:17 UTC run does the work; the watchdog and the alert path are untouched.
4. Power BI: one more source (BigQuery), one more relationship (`Date[Date]` to `fact_job_snapshot[run_date]`), and a
   detail page or drill-through that lists postings for the selected day.

Monthly cost at our volume:

| | Fixed | Variable | Total |
|---|---|---|---|
| BigQuery, billing enabled | $0 | $0 inside 10 GiB storage and 1 TiB of queries a month | **$0**, with a card on file |
| Cloud SQL | about $49 | storage and egress | **about $49+** |
| Drive Parquet | $0 | $0 | **$0**, but Power BI cannot read it |

The honest catch in the $0 line: a card on file means a mistake has a price. A query that scans the whole table
repeatedly costs $6.25 a TiB, and the way to avoid that is a partition filter, which is a habit, not a setting.

## 5. The first concrete step, and what was validated tonight

The code is `pipeline/job_snapshot.py`, not wired into the run and not committed. It reads `data/exports/stg_job.csv`,
joins `fact_job_skill.csv` for the skill ids, and writes one ZSTD Parquet file per run date through duckdb, which is
already a dependency of the machine that ran it.

What was actually run tonight, and what it showed:

- With no export present: `nothing to read: data/exports/stg_job.csv does not exist`, exit 2. The real path is honest
  about having nothing to do, which matters because this sandbox has never collected job data.
- With a sizing fixture and no `--allow-sample`: refused, exit 3. A fixture can never be mistaken for real postings.
- With `--allow-sample`: 21,830 rows written, 0.321 MB, 15 bytes a row, and the 30/90/365-day projection printed.
- `--report` over a store directory: per-day sizes and the same projection.

What was **not** validated, and why: this machine holds no job-level data at all. `data/exports/stg_job.csv`,
`data/exports/fact_job_skill.csv` and `data/raw.db` are git-ignored and none of them exists here, and no job-level file
has ever been committed. So the writer has been proven end to end on a fixture whose columns are the real ones (taken
from `sql/schema/11_staging.sql`) but whose values are synthetic. The first real validation is the first run that has
`stg_job.csv` on disk.

## 6. Recommendation

1. **Tonight: nothing.** No account, no upload, no card. The design and the code are the deliverable.
2. **If Adham will put a card on file:** BigQuery, billing enabled, one private dataset, `fact_job_snapshot` partitioned
   by `run_date`. It is the only option where the report itself can answer "show me the postings from 2 December", the
   free tier covers our volume for years, and the monthly bill stays $0 as long as queries stay partition-filtered.
3. **If he will not:** keep the Parquet snapshots in Drive as a private archive, so the postings survive and any future
   question can be answered offline, and accept that the Power BI report shows counts for an old date and not the rows.
   That is a real limit, not a temporary one, and it should be said to him in those words.
4. Either way the snapshot table and the code are the same. Only the destination differs, so the first step costs nothing
   and does not commit him to a paid service.

## Sources

- BigQuery sandbox, table expiration and billing: https://cloud.google.com/bigquery/docs/sandbox
- BigQuery pricing, free tier and rates: https://cloud.google.com/bigquery/pricing
- Cloud SQL pricing: https://cloud.google.com/sql/pricing
- Google Account storage (15 GB shared): https://support.google.com/drive/answer/9312312
- Power Query connector index (no Google Drive connector): https://learn.microsoft.com/en-us/power-query/connectors/
- Power Query Parquet connector, supported locations: https://learn.microsoft.com/en-us/power-query/connectors/parquet
- Power Query Google BigQuery connector, Import and DirectQuery: https://learn.microsoft.com/en-us/power-query/connectors/google-bigquery
