# Job-level store on a free Postgres, with change rows instead of daily snapshots

Status: design note, local only. Nothing created, nothing committed, no account touched.
Supersedes the recommendation in `job-history-store.md` after the ruling that the project must stay
free with no card and no payment of any kind. The BigQuery-with-billing route in that note is out.

## 1. Why the earlier options are out

- BigQuery sandbox: every dataset, table and partition expires after 60 days
  (https://cloud.google.com/bigquery/docs/sandbox). Not a permanent store.
- BigQuery with billing: a card on the project. Excluded by the ruling.
- Cloud SQL: about $49 a month minimum for the smallest instance (https://cloud.google.com/sql/pricing).
- Partitioned Parquet in Drive: free, but Power BI has no Google Drive connector and the Parquet
  connector reads local files, Azure Blob and ADLS Gen2 only
  (https://learn.microsoft.com/en-us/power-query/connectors/parquet). Archive only, never a live source.

What is left is a free hosted Postgres. Power BI reads Postgres through a native connector, so a
free Postgres is the only $0 route that keeps the postings queryable from the report.

## 2. The free Postgres options

| | Neon Free | Supabase Free | Aiven Free | Prisma Postgres Free |
|---|---|---|---|---|
| Storage included | 1 GB per project, 20 GB per account | 500 MB database | 1 GB total | 2 GB |
| What happens at the limit | inserts, updates and deletes fail; nothing is deleted | service restrictions until the quota resets or you upgrade | service runs until you change plan; no stated hard stop | no usage billing; not stated what stops |
| Card at signup | not stated on the plans page | not stated in the billing docs | "You don't need a credit card to create a free service" | "No credit card." |
| Other binding limits | 100 CU-hours per project per month; compute suspends after 5 min idle; 5 GB egress | 2 active projects; paused after 1 week of inactivity | 1 GB RAM, 20 max connections | 200k operations per month |
| Power BI | native PostgreSQL connector | native PostgreSQL connector | native PostgreSQL connector | native PostgreSQL connector |

Rejected on permanence or cost:

- Render Free Postgres: "Free Render Postgres databases expire 30 days after creation", then a 14-day
  grace period, then deleted (https://render.com/docs/free).
- CockroachDB Cloud: no standing free tier on the pricing page now, only a 30-day trial with credit
  (https://www.cockroachlabs.com/pricing).
- Cloud SQL, BigQuery with billing: cost, as above.

Vendor statements, quoted from the pages read on 5 December 2026:

- Neon, https://neon.com/docs/introduction/plans : "The Free plan costs $0/month and includes 100
  projects, 10 branches per project, 100 CU-hours of compute per project per month ... 1 GB of
  Postgres storage per project (up to 20 GB total across all projects), and 5 GB of public network
  transfer per project per month." At the limit: "Exceeding the 1 GB per-project storage cap, or the
  20 GB total cap across all your projects, causes operations that increase storage (inserts,
  updates, and deletes) to fail until you free space or upgrade... None of these limits delete your
  data." Compute: "when you run out of CU-hours, your compute is suspended until the next billing
  period or until you upgrade", and connections fail with SQLSTATE 53000. Scale to zero: "computes
  suspend after 5 minutes of inactivity".
- Supabase, https://supabase.com/pricing : "Free: $0/month, including 500 MB database size. Free
  projects are paused after 1 week of inactivity." https://supabase.com/docs/guides/platform/billing-faq :
  "What will happen when I exceed the Free Plan quota? You will be notified when you exceed the Free
  Plan quota... If you continue to exceed the limits, service restrictions will apply."
- Aiven, https://aiven.io/pricing : Free Postgres is 1 CPU, 1 GB RAM, 1 GB total storage.
  https://aiven.io/docs/platform/concepts/service-pricing : "You don't need a credit card to create a
  free service and you can use them indefinitely free of charge." Aiven "reserves the right to shut
  down services if Aiven believes they violate the acceptable use policy" or are unused for an
  extended period.
- Prisma, https://www.prisma.io/pricing : "Free $0/mo. Free forever for production apps within its
  limits. No credit card." 200k operations included, 2 GB storage included, "No usage billing" on the
  free plan.
- Power BI, https://learn.microsoft.com/en-us/power-query/connectors/postgresql : the PostgreSQL
  connector is "supported for cloud connection and via virtual network data gateway or on-premises
  data gateway", with supported capabilities "Import" and "DirectQuery (Power BI semantic models)".

## 3. How Power BI reads it

The connector is native and cloud-capable, so no gateway is needed for a hosted database that accepts
public connections. Two modes:

- Import: Power BI copies the result of a query at refresh time. Works with a database that sleeps
  (Neon scale to zero, Supabase pause) because the refresh wakes it. Use this.
- DirectQuery: every visual queries the database live. On Neon that means a cold start after five idle
  minutes and CU-hours spent per interaction. Workable, not the default.

The query the model should use is a view, not the raw table: a view that filters to one run date, or
one that reconstructs "as of" a date from the change rows. Views keep the heavy logic out of Power
Query.

## 4. Change rows instead of a snapshot per day

Most postings do not change from one day to the next: the same board returns the same listing with the
same title, company and salary. Writing every posting every day pays for the same bytes 30 times a
month.

Two tables:

- `job_current`: one row per job, latest derived fields, `first_seen_run`, `last_changed_run`. About
  one day of postings, small.
- `job_change`: append-only. One row per job per change, with `valid_from` and `valid_to`. A row is
  written when the job first appears, when any tracked field changes, and when it disappears
  (`is_active` false). A "as of date D" query is `valid_from <= D and (valid_to is null or valid_to >= D)`.

The change test is a hash over the tracked columns only. `collected_at`, `expires_at` and any other
field the collector refreshes on every run must stay out of the hash, or every row changes every day
and the dedupe saves nothing. `posted_date`, `created_date`, title, company, country, city, work mode,
employment type, category, salary fields, url and skill ids are in.

## 5. Size, measured and projected

Measured, on real text from this repo (the course export shaped into the same 23 job columns, 8,012
rows): 47 bytes per row as ZSTD Parquet, 369 bytes of text per row. Estimated Postgres footprint for
the same row, adding the 24-byte tuple header, alignment, and two indexes on `(job_id, valid_from)`
and `valid_from`: about 570 bytes per row. Both are estimates for the job table, measured on
course-shaped values, not on real postings.

At 21,830 postings per run and a churn rate c (share of postings whose tracked fields change on a
given day):

| c | rows per day | rows per year | Postgres per year | Parquet per year |
|---|---|---|---|---|
| 100% (no dedupe, daily snapshot) | 21,830 | 7.97 M | 4.55 GB | 0.37 GB |
| 30% | 6,549 | 2.39 M | 1.36 GB | 0.11 GB |
| 15% | 3,274 | 1.20 M | 0.68 GB | 0.06 GB |
| 10% | 2,183 | 0.80 M | 0.45 GB | 0.04 GB |
| 5% | 1,092 | 0.40 M | 0.23 GB | 0.02 GB |
| 2% | 437 | 0.16 M | 0.09 GB | 0.01 GB |

c is not measured yet: there has never been job-level data outside the runner. The only day-over-day
figure available is the total posting count, 21,626 on 4 December and 21,830 on 5 December, a net
change of +0.9%, which bounds nothing about gross churn. The writer prints new, changed and unchanged
counts on its first real run, and that number replaces this table's middle rows.

## 6. What breaks first, and when

1. Storage, and it breaks quickly without dedupe. A daily snapshot on Supabase's 500 MB fills in about
   six weeks at today's volume; Neon's 1 GB in about eleven.
2. With dedupe at 5-15% churn, storage lasts between nine months (Supabase, 15%) and about five years
   (Neon, 5%). Neon's 1 GB is the first of the two to matter only after Supabase's 500 MB.
3. Compute is not the binding limit. 100 CU-hours a month at the 0.25 CU default is 400 hours of
   running compute; one load a day plus one Power BI import refresh uses a small fraction of that.
   The failure mode is suspension, not deletion, and an upgrade restores access.
4. Inactivity pausing does not bite, because the pipeline writes every day.
5. Prisma's 200k operations a month is the unknown. If a Power BI import refresh counts as one
   operation per query, it is comfortable; if it counts per row, a single refresh of half a million
   rows ends the free plan. Not verified.
6. Drive Parquet never fills: 0.02 to 0.37 GB a year against 15 GB shared. It is simply not readable
   by Power BI.

## 7. Recommendation

Neon Free, with the change-log tables and Power BI in Import mode. It has the largest no-card storage
of the three that state their terms clearly, the limit fails writes rather than deleting data, and
scale to zero costs nothing while idle. Aiven Free is the fallback if Neon's signup asks for a card: it
says plainly that it does not. Supabase is the third choice because 500 MB is the tightest ceiling of
the four.

Superseded by section 10: MotherDuck Lite has 10 GB with no card and is read by Power BI through the
same native PostgreSQL connector, so it is now the first choice and Neon is the fallback.

Nothing is created until Adham approves: the project needs his account, and creating it is his call.

## 8. Not verified

- Whether Neon or Supabase ask for a card at signup. Neither page states it and I did not sign up.
- Prisma's operations metering, and what stops at the 2 GB or 200k limits.
- Neon's policy on free projects that go unused beyond scale to zero.
- The real churn rate, and therefore every row of the table in section 5 except the 100% line.
- Whether MotherDuck's Postgres endpoint is included on Lite (no page gates it, and I did not sign up).
- How MotherDuck handles a Lite organisation that exceeds 10 GB with no payment method on file.

## 9. Terms

A hosted free Postgres means the postings sit on a vendor's server, not on Adham's machine. The job
boards' terms restrict redistributing postings; keeping them privately for analysis is a different act
from publishing them, but it is still disclosure to a processor, and it is his decision. Nothing here
publishes anything: the public site keeps showing aggregates only.

## 10. MotherDuck Lite, and why the Sheet cannot hold the postings

### MotherDuck Lite

From https://motherduck.com/pricing/ : Lite is "$0 per org / month", "10 GB free storage", "10 hrs Pulse compute per
month included", and the FAQ answers "Does MotherDuck have a free trial?" with "Yes - we offer a free 7-day trial of the
Business plan. We also offer a Lite plan with 10 GB of storage and 10 hours of Pulse compute per month included. A
credit card is not required to sign up for the free trial or use the Lite plan." Lite is a standing plan, not a trial:
the seven days apply to Business.

https://motherduck.com/docs/about-motherduck/billing/pricing/ adds the shape of Lite: Pulse Ducklings only, 3 active
users and 2 service accounts, "10 CU hours on Pulse per month", and storage "Includes 10 GB / month + Pay-as-you-go for
additional usage", so going over 10 GB is billed rather than blocked. At 0.03 to 0.40 GB a year that ceiling is 25 to
345 years away, so the billing edge is not reachable by this project.

Power BI, from https://motherduck.com/docs/integrations/bi-tools/powerbi/powerbi-desktop/ : connect Power BI Desktop
with the built-in PostgreSQL connector to MotherDuck's Postgres endpoint (server pg.<region>-aws.motherduck.com, user
"postgres", password = access token), Import or DirectQuery. No ODBC driver and no custom connector; the ODBC route is
documented as the legacy path. So the client-side story is the same as Neon, and no new driver is installed.

Power BI Service, from https://motherduck.com/docs/integrations/bi-tools/powerbi/powerbi-service/ : scheduled refresh
in the cloud needs a Microsoft On-Premises Data Gateway on a Windows machine and a Power BI Pro or Premium Per User
licence. Both cost money, so the free path is Desktop with Import and a manual refresh.

Limits of the endpoint, from https://motherduck.com/docs/sql-reference/postgres-endpoint/ : it is "a PostgreSQL-wire
interface to MotherDuck. You write DuckDB SQL, not PostgreSQL SQL"; pg_* functions, PostgreSQL indexes, sequences and
stored procedures are not supported; statement_timeout is not supported; SET threads and CREATE TEMP TABLE are
rejected; and "Third-party tool support is in early stages". Nothing on that page gates the endpoint to a paid plan,
and I did not sign up to confirm.

Why it beats Neon on paper: 10 GB against 1 GB, and the pipeline already speaks duckdb, so the daily write is an md:
attach rather than a new driver. With the change log, Neon's 1 GB lasts about 2.5 years at 8.7% churn and MotherDuck's
10 GB about 25 years, so Neon means a migration inside the project's life and MotherDuck does not.

Why Neon stays as the fallback: it is plain Postgres, so no dialect surprise for any tool, and its limit fails writes
instead of producing a bill. The switch costs one replay of the stored raw days, because the change log is rebuilt from
those files, not migrated.

### The Sheet ceiling

Current limit, not the old one: Google raised Sheets from 10 million to 20 million cells per spreadsheet, generally
available 10 September 2026
(https://workspaceupdates.googleblog.com/2026/09/doubled-cell-limits-in-google-sheets-now-generally-available.html :
"we've increased the cell limit in Google Sheets from up to 10 million cells to up to 20 million cells ... applies to
new, existing, and imported files"). The Drive help page states both limits together: "Up to 20 million cells or 100MB
for spreadsheets that are created in or converted to Google Sheets" (https://support.google.com/docs/answer/37603).

At 8.7% churn the change log is 1,907 rows a day, 696,055 rows a year. With 23 columns (job id, 20 tracked fields,
valid_from, valid_to) that is 16.0 million cells for one year: 80% of a whole spreadsheet, with no room for the marts
that already live there. Two years is 32.0 million cells, 1.6 times the ceiling.

The byte limit binds first. Measured text is 369 bytes a row, so one year is about 257 MB against a 100 MB cap for a
spreadsheet created in Sheets. The 100 MB cap holds 271,000 rows, which is 4.7 months of change rows; the 20 million
cell cap holds 869,000 rows, 15 months. A daily snapshot instead of a change log would be 183 million cells a year,
nine times over the ceiling before the first year ends.

So the answer is no, not in any useful sense: the postings do not fit the Sheet at our volume for more than a few
months, and the Sheet is the published marts source, which the terms rule out for job-level rows regardless of size.
The sheet stays the source for the aggregate marts; the postings belong in a database.
