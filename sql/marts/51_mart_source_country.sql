-- Builds: mart_source_country, current postings placed in exactly one country, by source and country.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- Lets the job source slicer reach country numbers. Summed over source it equals mart_country_summary.jobs (notebook 05 asserts it).
drop table if exists mart_source_country;
GO
select source, country_iso2, count(*) jobs
into mart_source_country
from v_job_current where country_iso2 is not null
group by source, country_iso2;
