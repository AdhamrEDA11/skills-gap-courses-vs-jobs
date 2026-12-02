-- Builds: mart_family_skill_gap, demand per role family and skill against course supply.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- demand_share = family postings mentioning the skill / family postings.  supply_share as in mart_skill_gap.
-- thin_coverage = 1 when fewer than 5 courses in all collected catalogs mention the skill.
drop table if exists mart_family_skill_gap;
create table mart_family_skill_gap as
with fj as (select role_family, count(*) n from v_job_current group by 1),
     jd as (select role_family, skill_id, count(*) jobs from v_job_skill group by 1,2),
     tc as (select count(*) n from stg_course),
     cd as (select skill_id, count(*) courses from v_course_skill group by 1)
select jd.role_family, s.skill, s.family as skill_family, s.is_soft_skill,
       jd.jobs, fj.n family_jobs, round(1.0*jd.jobs/fj.n,4) demand_share,
       coalesce(cd.courses,0) courses, round(1.0*coalesce(cd.courses,0)/(select n from tc),4) supply_share,
       round((1.0*jd.jobs/fj.n)/max(1.0*coalesce(cd.courses,0)/(select n from tc),0.005),2) gap_index,
       case when coalesce(cd.courses,0)<5 then 1 else 0 end thin_coverage
from jd join fj using(role_family) join dim_skill s using(skill_id) left join cd using(skill_id);
