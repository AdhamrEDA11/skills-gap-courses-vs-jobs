-- Builds: mart_skill_gap, the market-wide skill table: demand across all current postings vs supply across all free courses.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- demand_share = postings mentioning the skill / all current postings.  supply_share = courses mentioning it / all courses.
-- jobs and courses are NOT additive: one posting names several skills, so sum(jobs) over the table counts each posting once per skill it names. Never sum them; the total is denominator_jobs (one value, repeated on every row) or the Total Jobs
-- measure. denominator_jobs and denominator_courses are constants, so never sum them either.
-- gap_index = demand_share / max(supply_share, 0.005). The 0.5% floor stops a skill with no course from dividing by zero.
drop table if exists mart_skill_gap;
GO
with tj as (select count(*) n from v_job_current),
     tc as (select count(*) n from stg_course),
     jd as (select skill_id, count(*) jobs from v_job_skill group by skill_id),
     cd as (select skill_id, count(*) courses from v_course_skill group by skill_id),
     b as (select s.skill_id, s.skill, s.family, s.is_soft_skill,
                  coalesce(jd.jobs,0) jobs, (select n from tj) denominator_jobs,
                  coalesce(cd.courses,0) courses, (select n from tc) denominator_courses
           from dim_skill s left join jd on jd.skill_id=s.skill_id left join cd on cd.skill_id=s.skill_id)
select skill_id, skill, family, is_soft_skill, jobs, denominator_jobs,
       round(1e0*jobs/nullif(denominator_jobs,0),4) demand_share,
       courses, denominator_courses,
       round(1e0*courses/nullif(denominator_courses,0),4) supply_share,
       round((1e0*jobs/nullif(denominator_jobs,0))/case when 1e0*courses/nullif(denominator_courses,0)>0.005 then 1e0*courses/nullif(denominator_courses,0) else 0.005 end,2) gap_index
into mart_skill_gap
from b;
