-- Builds: fact tables linking postings and courses to skills, the daily snapshot, and the per-family learning paths.
-- Depends on: stg_course, stg_job, dim_skill. Run by: notebooks/03_skills.ipynb (fact_*_skill), 02 (snapshot), 05_marts.ipynb (paths).
create table fact_job_skill(job_key text, skill_id int, primary key(job_key,skill_id));
create table fact_course_skill(course_key text, skill_id int, primary key(course_key,skill_id));
create table fact_daily_snapshot(run_date text, entity text, entity_key text, source text, primary key(run_date,entity,entity_key));
create table fact_family_path(
  role_family text, step int, course_key text, title text, provider text, level text, hours real,
  new_skills text, covered_after int, required int, source_url text);
create table job_country(
  job_key text, country_iso2 text, relation text, n_countries integer,
  primary key(job_key, country_iso2));
