-- Builds: mart_skill_gap, the market-wide skill table: demand across all current postings vs supply across all free courses.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- demand_share = postings mentioning the skill / all current postings.  supply_share = courses mentioning it / all courses.
-- gap_index = demand_share / max(supply_share, 0.005). The 0.5% floor stops a skill with no course from dividing by zero.
drop table if exists mart_skill_gap;
create table mart_skill_gap as
with tj as (select count(*) n from v_job_current),
     tc as (select count(*) n from stg_course),
     jd as (select skill_id, count(*) jobs from v_job_skill group by 1),
     cd as (select skill_id, count(*) courses from v_course_skill group by 1)
select s.skill_id, s.skill, s.family, s.is_soft_skill,
       coalesce(jd.jobs,0) jobs, (select n from tj) all_jobs,
       round(1.0*coalesce(jd.jobs,0)/(select n from tj),4) demand_share,
       coalesce(cd.courses,0) courses, (select n from tc) all_courses,
       round(1.0*coalesce(cd.courses,0)/(select n from tc),4) supply_share,
       round((1.0*coalesce(jd.jobs,0)/(select n from tj))/max(1.0*coalesce(cd.courses,0)/(select n from tc),0.005),2) gap_index
from dim_skill s left join jd using(skill_id) left join cd using(skill_id);
