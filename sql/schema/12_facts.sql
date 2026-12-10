-- Builds: fact tables linking postings and courses to skills, the daily snapshot, the per-family coverage paths and the job-country bridge (T-SQL).
-- Depends on: stg_course, stg_job, dim_skill. Run by: notebooks/03_skills.ipynb (fact_*_skill), 02 (snapshot, bridge), 05_marts.ipynb (paths).
create table fact_job_skill(job_key nvarchar(450) not null, skill_id int not null,
  constraint pk_fact_job_skill primary key nonclustered(job_key, skill_id) with (ignore_dup_key = on));
create table fact_course_skill(course_key nvarchar(450) not null, skill_id int not null,
  constraint pk_fact_course_skill primary key nonclustered(course_key, skill_id) with (ignore_dup_key = on));
create table fact_daily_snapshot(run_date nvarchar(10) not null, entity nvarchar(10) not null, entity_key nvarchar(450) not null, source nvarchar(450),
  constraint pk_fact_daily_snapshot primary key nonclustered(run_date, entity, entity_key));
create table fact_family_path(
  role_family nvarchar(450), step int, course_key nvarchar(450), title nvarchar(max), provider nvarchar(max), level nvarchar(max), hours float,
  new_skills nvarchar(max), covered_after int, required int, source_url nvarchar(max));
create table job_country(
  job_key nvarchar(450) not null, country_iso2 nvarchar(10) not null, relation nvarchar(450), n_countries int,
  constraint pk_job_country primary key nonclustered(job_key, country_iso2) with (ignore_dup_key = on));
