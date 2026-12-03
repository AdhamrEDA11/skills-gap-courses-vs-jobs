-- Builds: mart_country_coverage, how every current posting's location was handled, per source.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- country_method is named, place or unresolved; unresolved_reason says why a posting could not be placed.
-- This is the table that states how much a country map leaves out.
drop table if exists mart_country_coverage;
GO
select source, country_method, coalesce(country_unresolved_reason,'') unresolved_reason, count(*) jobs
into mart_country_coverage
from v_job_current group by source, country_method, coalesce(country_unresolved_reason,'');
