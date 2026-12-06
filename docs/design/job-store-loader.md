# The job store loader: what writes the postings into Postgres, and how it is wired

Design note, 6 December 2026. Nothing here is wired into the run, nothing is committed, and no secret was read or written.
The DDL is `sql/job_store/001_create_job_store.sql`. The destination is the Neon project Adham created: Free plan,
`eu-central-1`, database `neondb`, role `neondb_owner`, pooled host `ep-rapid-butterfly-bggxrkoo-pooler.c-9.eu-central-1.aws.neon.tech`.

## 1. What the loader reads, and the trap in the obvious input

The obvious input is the two files the change-row writer already produces: `job_change.parquet` (one row per job per
version) and `job_current.parquet` (the open rows). On a laptop with weeks of stored days that is right. In the runner it
is wrong, and quietly so:

- The runner is a fresh machine. `data/job_store/` is git-ignored, so it arrives empty, and `job_snapshot.py` replays a
  store that holds exactly one day, today. Every posting therefore looks new: `job_change.parquet` holds all ~22k rows
  with `valid_from` = today, and `job_current.parquet` holds all ~22k rows with `first_seen_run` = `last_seen_run` = today.
- Loading that file into Postgres on day 30 would insert a fresh version of all 22k postings, because their hash matches
  but their `valid_from` differs. The store would become a daily snapshot wearing a change log's schema, and it would do
  it without an error.

So the loader reads **`data/job_store/raw/<run_date>.parquet`**, the day's rows exactly as collected (job_key plus the 20
tracked columns, no hash), and decides new, changed and gone against the database. That file is written by
`job_snapshot.py` before the replay, so it is already there in the run. The two output parquets stay what they are: a local
convenience for a machine that holds many days, not the load input.

The hash is computed with the same expression the writer uses, imported rather than retyped:
`from job_snapshot import HASH, TRACK, COLS`, then a duckdb `copy` that adds `HASH as h` to the day's rows. One definition,
so the two sides cannot drift.

## 2. What one load does

Four statements inside one transaction, parameterised by the run date `D` and the previous run date `P` (`max(run_date)`
in `job_store.job_load_run`):

```sql
-- 0. the day's rows, staged with the writer's hash
create temp table stg (...) on commit drop;              -- COPY from the duckdb output, 22k rows

-- 1. close the versions that ended yesterday: changed and gone
update job_store.job_change c
   set valid_to = :P
 where c.valid_to is null
   and not exists (select 1 from stg s where s.job_key = c.job_key and s.h = c.h);

-- 2. open today's versions: new and changed, never the unchanged ones
insert into job_store.job_change (job_key, valid_from, valid_to, h, <20 tracked columns>)
select job_key, :D, null, h, <20 tracked columns> from stg s
 where not exists (select 1 from job_store.job_change c
                    where c.job_key = s.job_key and c.h = s.h and c.valid_to is null);

-- 3. the current table is derived from the change log, so it cannot disagree with it
delete from job_store.job_current;
insert into job_store.job_current (job_key, valid_from, h, first_seen_run, last_seen_run, <20 tracked columns>)
select job_key, valid_from, h, first_seen_run, :D, <20 tracked columns> from (
  select c.*, min(valid_from) over (partition by job_key) as first_seen_run
    from job_store.job_change c where c.valid_to is null) x;

-- 4. what this load did, in the same transaction as the rows
insert into job_store.job_load_run (run_date, rows, new_rows, changed_rows, gone_rows)
values (:D, :rows, :new, :changed, :gone)
on conflict (run_date) do update set rows = excluded.rows, new_rows = excluded.new_rows,
  changed_rows = excluded.changed_rows, gone_rows = excluded.gone_rows, loaded_at = now();
```

Counts, all computed before step 1 so they describe the day rather than the aftermath: `rows` = the day's postings,
`new` = job keys the store has never seen, `changed` = job keys it has seen with no open version carrying the same hash,
`gone` = open versions whose job key is absent from the day. Unchanged is `rows - new - changed` and is printed, not
stored.

Order matters. Step 1 before step 2, because a changed posting's old version must be closed before the new one opens;
`job_change_one_open` (a unique index on `job_key` where `valid_to` is null) refuses the other order instead of letting a
second open row appear.

## 3. Idempotency and the guards

- **Same day twice.** Step 1 finds every open version matching the staged hash, so it closes nothing. Step 2 finds an open
  version for every staged row, so it inserts nothing. Step 3 rebuilds the same current set. The ledger row is updated in
  place. Re-running a day is a no-op, which is what makes a retried job harmless.
- **Already loaded.** If `job_load_run` already holds `D`, the loader prints the stored counts and exits 0 without
  touching anything, unless `--force` is passed.
- **Out of order.** A date earlier than `max(run_date)` is refused with exit 4: closing versions at `P` would be a lie for
  a day that has later days after it. To correct an old day, the days from there forward are replayed, not patched.
- **Open rows but no ledger.** If `job_change` has open rows and `job_load_run` is empty, the loader refuses: it has no
  previous run date to close them at.

## 4. Failing loudly, without failing the refresh

The store is a side effect of the refresh, never a precondition for it. Two different outcomes:

- **No secret.** Prints `NEON_DATABASE_URL is not set: skipping the job store load` and exits 0. The refresh goes green and
  nothing is written. This is the state the workflow ships in until Adham adds the secret.
- **A real failure** (unreachable database, a value the schema rejects, a hash mismatch against the ledger): the exception
  is printed with the statement that failed, the transaction rolls back so the store is unchanged, and the process exits
  1. The step carries `continue-on-error: true`, so the refresh still goes green and the failure is visible as a failed
  step with the reason in its log. Nothing is half-written: the four statements are one transaction.

Two smaller loud checks: a `posted_at` that is not a date (the export writes `YYYY-MM-DD`, so this means the export
changed) is counted and the load stops with the count, and the loader never prints a posting row, only counts, because the
log of a public repository is public.

## 5. The secret, and where the step goes

- **Secret name: `NEON_DATABASE_URL`.** A repository secret holding the pooled connection string Adham copies from the
  Neon console (`postgresql://neondb_owner:...@ep-rapid-butterfly-bggxrkoo-pooler.c-9.eu-central-1.aws.neon.tech/neondb?sslmode=require`).
  Pooled, because the runner opens one short-lived connection a day and pooling costs nothing.
- It is set on the new step only, not at job level, so no other step can see it.
- **Placement: immediately after the pipeline step, before the docs step.** That step has just written
  `data/exports/stg_job.csv` and `data/job_store/raw/<date>.parquet`; the store load depends on both and on nothing else,
  and it keeps a slow database away from the PDF and test steps. The pipeline step's own gates already decide whether the
  day is good: if `run.py` exits non-zero the load never runs.

```yaml
      - name: Job store (Neon): append the day's postings, skipped when the secret is absent
        if: steps.pipeline.outputs.skipped != 'true'
        continue-on-error: true
        env:
          NEON_DATABASE_URL: ${{ secrets.NEON_DATABASE_URL }}
        run: |
          python pipeline/job_snapshot.py
          python pipeline/job_store_load.py
```

`job_snapshot.py` runs first and writes the raw day file the loader reads. It needs no secret, so it still runs, and its
local files stay git-ignored.

Three changes go with the wiring, none of them in the workflow: `data/job_store/` added to `.gitignore`, `psycopg[binary]`
added to `requirements.txt`, and the new `pipeline/job_store_load.py`. The raw day files are **not** added to the workflow
artifact upload: a public repository's artifacts are not a private place for postings, so Postgres is the only permanent
home and the local replay is not available in the cloud. That is why the loader's own idempotency has to hold without it.

## 6. Size, and when the free plan runs out

Measured on the fixture: 8.7% of postings change or appear on a day after the first, which is 1,907 rows a day at 22k
postings, 696,055 rows a year. At roughly 570 bytes a row in Postgres (tuple header, alignment, two indexes), that is
about **0.40 GB a year**. Neon Free is 1 GB per project, so the ceiling arrives around two and a half years, and when it
does, writes fail and no data is deleted.

The 8.7% is a fixture number on two synthetic days. The first real load prints the true figure in the step log, and that
number replaces this paragraph.

## 7. What was proved, and what was not

Proved on a real PostgreSQL server (a throwaway local instance, not Neon):

- The migration applies: 11 statements, parsed as PostgreSQL and executed.
- Two fixture days load to the counts above (5 new; then 1 new, 2 changed, 2 unchanged, 1 gone; 8 change rows, 5 open),
  the as-of query returns 5 postings for each day and 0 before the store began, a changed posting keeps its old title for
  the old day, a gone posting closes at the previous day, and a new posting records its own first day.
- The same day loaded twice changes nothing: no new rows, no closures, same 8 change rows, one ledger row.
- A second open version for one job is rejected by the unique index.
- The Parquet writer and the Postgres loader agree on the same two days: identical new, changed, unchanged and gone counts
  and identical as-of answers, so the two implementations of the change rule match.

Not proved: no real posting has been loaded (this machine has never held `stg_job.csv`), so the real churn rate, the real
byte size per row and the real load time are unknown; the Neon endpoint has not been contacted, since that needs the
secret; and Power BI has not been pointed at the store.
