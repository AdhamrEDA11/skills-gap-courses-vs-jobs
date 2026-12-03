-- Builds: dimension tables dim_source and dim_skill.
-- Depends on: nothing. Run by: notebooks/02_clean_load.ipynb (dim_source) and 03_skills.ipynb (dim_skill).
create table dim_source(
  source text primary key, kind text, source_name text, source_url text, license_terms text, access text);
create table dim_skill(
  skill_id integer primary key, skill text, family text, is_soft_skill int, origin text);
create table dim_employment_type(
  employment_type_std text primary key, label text, sort_order integer);
create table dim_work_mode(
  work_mode text primary key, label text, sort_order integer);
create table dim_country(
  country_iso2 text primary key, country text, continent text, un_region text, un_subregion text, region_group text);
