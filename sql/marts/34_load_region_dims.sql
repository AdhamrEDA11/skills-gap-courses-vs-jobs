-- Builds: fills dim_country_region and dim_source_region, the two region dimensions.
-- dim_country_region: the groups on dim_country (3 values). It filters countries and nothing else.
-- dim_source_region: the groups read from posting location text (5 values, including Worldwide and Europe + North America).
-- It filters mart_source_region only. They are separate on purpose: picking Worldwide on one shared dimension filtered every
-- country out, because no country has that group.
-- Depends on: dim_country, v_job_current, the two tables (created by schema/10). Run by: notebooks/05_marts.ipynb, before the marts.
insert into dim_country_region(region_group)
select distinct region_group from dim_country where region_group is not null;
insert into dim_source_region(region_group)
select region_group from dim_country where region_group is not null
union
select region_group from v_job_current where region_group is not null;
