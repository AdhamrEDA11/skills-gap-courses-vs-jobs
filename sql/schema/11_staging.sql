-- Builds: cleaned staging tables stg_course and stg_job (T-SQL). One row per course / posting, every row keeps its source name and URL.
-- Depends on: dim_source rows (by source id). Run by: notebooks/02_clean_load.ipynb.
create table stg_course(
  course_key nvarchar(450) not null primary key nonclustered with (ignore_dup_key = on), source nvarchar(450), source_id nvarchar(450), title nvarchar(max), description nvarchar(max), provider nvarchar(max), level nvarchar(max),
  duration_hours float, language nvarchar(450), certificate nvarchar(max), price_usd float, is_free int, rating float, popularity float,
  last_modified nvarchar(450), year_taught int, instructors nvarchar(max), has_prerequisites int, topics nvarchar(max),
  source_name nvarchar(max), source_url nvarchar(max), collected_at nvarchar(450));
create table stg_job(
  job_key nvarchar(450) not null primary key nonclustered with (ignore_dup_key = on), source nvarchar(450), source_id nvarchar(450), title nvarchar(max), company nvarchar(max), posted_at nvarchar(450), expires_at nvarchar(450),
  seniority nvarchar(max), employment_type nvarchar(max), location nvarchar(max), region_group nvarchar(450),
  salary_min float, salary_max float, currency nvarchar(450), salary_period nvarchar(450), category nvarchar(max), tags nvarchar(max), description nvarchar(max),
  role_family nvarchar(450), family_rule nvarchar(450), data_role nvarchar(450), is_data_job int, in_unfiltered_feed int, is_duplicate int, is_active int,
  source_name nvarchar(max), source_url nvarchar(max), collected_at nvarchar(450),
  country_iso2 nvarchar(450), country nvarchar(450), country_method nvarchar(450), country_unresolved_reason nvarchar(450),
  employment_type_std nvarchar(450), work_mode nvarchar(450), source_kind nvarchar(450),
  dedup_key nvarchar(max));
