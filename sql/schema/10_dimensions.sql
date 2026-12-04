-- Builds: dimension tables (T-SQL, SQL Server). dim_source, dim_skill, dim_employment_type, dim_work_mode, dim_country, and the empty dim_role_family, dim_country_region, dim_source_region (filled by sql/marts/33 and 34).
-- Depends on: nothing. Run by: notebooks/02_clean_load.ipynb (all dimensions are filled there or in 03_skills.ipynb for dim_skill).
-- Conventions for every table in this folder: keys are nvarchar(450) (the longest a key can be), free text is nvarchar(max), numbers
-- with decimals are float, flags are int. Primary keys are NONCLUSTERED so rows keep their load order, and tables that were loaded
-- with INSERT OR IGNORE on SQLite use IGNORE_DUP_KEY so a repeated key is skipped the same way.
create table dim_source(
  source nvarchar(450) not null primary key nonclustered, kind nvarchar(450), source_name nvarchar(max), source_url nvarchar(max), license_terms nvarchar(max), access nvarchar(max));
create table dim_skill(
  skill_id int not null primary key nonclustered, skill nvarchar(450), family nvarchar(450), is_soft_skill int, origin nvarchar(450));
create table dim_employment_type(
  employment_type_std nvarchar(450) not null primary key nonclustered, label nvarchar(450), sort_order int);
create table dim_work_mode(
  work_mode nvarchar(450) not null primary key nonclustered, label nvarchar(450), sort_order int);
create table dim_role_family(
  role_family nvarchar(450) not null primary key nonclustered, is_unclassified int);
create table dim_source_region(
  region_group nvarchar(450) not null primary key nonclustered);
create table dim_country_region(
  region_group nvarchar(450) not null primary key nonclustered);
create table dim_country(
  country_iso2 nvarchar(450) not null primary key nonclustered, country nvarchar(450), continent nvarchar(450), un_region nvarchar(450), un_subregion nvarchar(450), region_group nvarchar(450));
