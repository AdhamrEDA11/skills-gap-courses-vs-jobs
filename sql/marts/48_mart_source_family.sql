-- Builds: mart_source_family, current postings by source and role family.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- Shows how the family mix differs between sources; it is not a hiring volume, because some sources are collected by family query.
drop table if exists mart_source_family;
create table mart_source_family as
select source, source_kind, role_family, count(*) jobs from v_job_current group by 1,2,3;
