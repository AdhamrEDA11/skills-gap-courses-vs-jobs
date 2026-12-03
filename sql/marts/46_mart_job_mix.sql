-- Builds: mart_job_mix, current postings by kind of source, employment type and work mode.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- source_kind separates the remote-first boards from the employer career boards, so no view mixes the two samples.
drop table if exists mart_job_mix;
GO
select source_kind, employment_type_std, work_mode, count(*) jobs
into mart_job_mix
from v_job_current group by source_kind, employment_type_std, work_mode;
