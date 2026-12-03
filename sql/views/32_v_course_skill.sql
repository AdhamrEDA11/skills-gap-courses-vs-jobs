-- Builds: v_course_skill, one row per (course, skill) with the skill name and family.
-- Depends on: stg_course, fact_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
drop view if exists v_course_skill;
GO
create view v_course_skill as
select c.course_key, c.source, s.skill_id, s.skill, s.family as skill_family, s.is_soft_skill
from stg_course c
join fact_course_skill f on f.course_key=c.course_key
join dim_skill s on s.skill_id=f.skill_id;
