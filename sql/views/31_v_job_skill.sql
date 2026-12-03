-- Builds: v_job_skill, one row per (current posting, skill) with the skill name, skill family and soft-skill flag.
-- Depends on: v_job_current, fact_job_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
drop view if exists v_job_skill;
GO
create view v_job_skill as
select j.job_key, j.role_family, j.source, s.skill_id, s.skill, s.family as skill_family, s.is_soft_skill
from v_job_current j
join fact_job_skill f on f.job_key=j.job_key
join dim_skill s on s.skill_id=f.skill_id;
