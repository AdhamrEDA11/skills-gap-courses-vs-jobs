-- Builds: fills dim_region, one row per region group. It is the union of the groups on dim_country and the groups read from location text
-- on postings (such as Worldwide or Europe + North America), so both dim_country and mart_source_region resolve to it.
-- Depends on: dim_country, v_job_current, dim_region (created by schema/10). Run by: notebooks/05_marts.ipynb, before the marts.
insert into dim_region(region_group)
select region_group from dim_country where region_group is not null
union
select region_group from v_job_current where region_group is not null;
