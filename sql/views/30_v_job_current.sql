-- Builds: v_job_current, the postings every analysis uses: duplicates (same company + title seen in another source) removed.
-- Depends on: stg_job. Run by: notebooks/05_marts.ipynb.
drop view if exists v_job_current;
GO
create view v_job_current as
select * from stg_job where is_duplicate=0;
