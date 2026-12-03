-- Builds: mart_source_family, current postings by source and role family.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- Shows how the family mix differs between sources; it is not a hiring volume, because some sources are collected by family query.
drop table if exists mart_source_family;
GO
select source, source_kind, role_family, count(*) jobs
into mart_source_family
from v_job_current group by source, source_kind, role_family;
