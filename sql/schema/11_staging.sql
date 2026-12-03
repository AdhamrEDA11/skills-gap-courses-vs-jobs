-- Builds: cleaned staging tables stg_course and stg_job. One row per course / posting, every row keeps its source name and URL.
-- Depends on: dim_source rows (by source id). Run by: notebooks/02_clean_load.ipynb.
create table stg_course(
  course_key text primary key, source text, source_id text, title text, description text, provider text, level text,
  duration_hours real, language text, certificate text, price_usd real, is_free int, rating real, popularity real,
  last_modified text, year_taught int, instructors text, has_prerequisites int, topics text,
  source_name text, source_url text, collected_at text);
create table stg_job(
  job_key text primary key, source text, source_id text, title text, company text, posted_at text, expires_at text,
  seniority text, employment_type text, location text, region_group text,
  salary_min real, salary_max real, currency text, salary_period text, category text, tags text, description text,
  role_family text, family_rule text, data_role text, is_data_job int, in_unfiltered_feed int, is_duplicate int, is_active int,
  source_name text, source_url text, collected_at text,
  country_iso2 text, country text, country_method text, country_unresolved_reason text,
  employment_type_std text, work_mode text, source_kind text,
  dedup_key text);
