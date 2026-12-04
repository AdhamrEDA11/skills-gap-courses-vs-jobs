-- Builds: mart_source_family_skill, postings that name a skill, by source, role family and skill.
-- Depends on: v_job_skill. Run by: notebooks/05_marts.ipynb.
-- Lets the job source slicer reach skill numbers. Summed over source it equals mart_family_skill_gap.jobs, and summed over
-- source and family it equals mart_skill_gap.jobs (notebook 05 asserts both). jobs are not additive across skills.
-- Assumes v_job_skill carries source, role_family and skill_id (it has role_family and skill_id; check source in the view).
drop table if exists mart_source_family_skill;
GO
select source, role_family, skill_id, count(*) jobs
into mart_source_family_skill
from v_job_skill group by source, role_family, skill_id;
