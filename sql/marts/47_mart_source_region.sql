-- Builds: mart_source_region, current postings by source and region group.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- region_group is read from the location text for the boards and from the resolved country for the employer boards.
drop table if exists mart_source_region;
create table mart_source_region as
select source, source_kind, region_group, count(*) jobs from v_job_current group by 1,2,3;
