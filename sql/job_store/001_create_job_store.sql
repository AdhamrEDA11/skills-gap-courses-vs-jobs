-- Job store: the postings themselves, kept in a private Postgres as change rows instead of one snapshot a day.
--
-- Not the warehouse. The T-SQL warehouse lives in sql/schema/, is rebuilt from scratch on every run and holds aggregates
-- only. This store is permanent and holds job-level rows: the job APIs do not allow passing postings on, so it is never
-- exported, never committed and never mirrored to the public Sheet or the site.
--
-- Applied once by hand to the Neon project. The daily loader (pipeline/job_store_load.py) only inserts, updates and
-- deletes rows; it never runs DDL.
--
-- Columns and the change hash follow pipeline/job_snapshot.py (TRACK and HASH): one row per posting per version, not one
-- row per posting per day. A version opens on valid_from and closes on valid_to, the last day the posting was still
-- there, so "as of date D" is: valid_from <= D and (valid_to is null or valid_to >= D).

create schema if not exists job_store;

-- Every version of every posting. Append-only in normal operation: the only update is closing valid_to.
create table job_store.job_change (
  job_key              text      not null,
  valid_from           date      not null,
  valid_to             date,
  h                    char(32)  not null,
  source               text,
  source_id            text,
  title                text,
  company              text,
  posted_at            date,
  seniority            text,
  employment_type_std  text,
  work_mode            text,
  region_group         text,
  country_iso2         text,
  country              text,
  role_family          text,
  is_data_job          smallint,
  salary_min           double precision,
  salary_max           double precision,
  currency             text,
  salary_period        text,
  source_url           text,
  skill_count          integer,
  skill_ids            text,
  primary key (job_key, valid_from),
  constraint job_change_dates_ordered check (valid_to is null or valid_to >= valid_from),
  constraint job_change_is_data_job check (is_data_job is null or is_data_job in (0, 1)),
  constraint job_change_skill_count check (skill_count is null or skill_count >= 0)
);

comment on table job_store.job_change is
  'One row per posting per version. valid_to is the last day the posting was still there; null means it is there now.';
comment on column job_store.job_change.h is
  'md5 over the 20 tracked columns (HASH in pipeline/job_snapshot.py). collected_at and expires_at are left out on purpose: the collector refreshes them on every run, so including either would make every row change every day.';

-- At most one open version per posting. With the loader's closing step this makes a second open row impossible, and that
-- is the invariant the as-of query rests on.
create unique index job_change_one_open on job_store.job_change (job_key) where valid_to is null;

-- The as-of query: valid_from <= D and (valid_to is null or valid_to >= D).
create index job_change_as_of on job_store.job_change (valid_from, valid_to);

-- The current state: every posting that is open now, with the day it was first and last seen.
create table job_store.job_current (
  job_key              text      not null primary key,
  valid_from           date      not null,
  h                    char(32)  not null,
  first_seen_run       date      not null,
  last_seen_run        date      not null,
  source               text,
  source_id            text,
  title                text,
  company              text,
  posted_at            date,
  seniority            text,
  employment_type_std  text,
  work_mode            text,
  region_group         text,
  country_iso2         text,
  country              text,
  role_family          text,
  is_data_job          smallint,
  salary_min           double precision,
  salary_max           double precision,
  currency             text,
  salary_period        text,
  source_url           text,
  skill_count          integer,
  skill_ids            text,
  constraint job_current_dates_ordered check (last_seen_run >= first_seen_run)
);

comment on table job_store.job_current is
  'The open version of every posting after the last load, replaced wholesale by each load so it is always exactly the rows in job_change with valid_to null. valid_from is when the live version opened; first_seen_run is the first day the posting was ever seen.';

create index job_current_first_seen on job_store.job_current (first_seen_run);

-- What each load did. Makes "one load per run date" checkable, and gives a load that failed partway somewhere to show.
create table job_store.job_load_run (
  run_date     date        not null primary key,
  rows         integer     not null,
  new_rows     integer     not null,
  changed_rows integer     not null,
  gone_rows    integer     not null,
  loaded_at    timestamptz not null default now()
);

comment on table job_store.job_load_run is
  'One row per run date loaded, written in the same transaction as the rows it describes. A run date already here is not loaded again unless the loader is forced.';
