-- Builds: mart_family_skill_gap, demand per role family and skill against course supply.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- demand_share = family postings mentioning the skill / family postings.  supply_share as in mart_skill_gap.
-- jobs and courses are not additive across skills (a posting names several skills): never sum them. The family total is
-- family_jobs (country_jobs for countries), one repeated value per family or country.
-- gap_index here uses this table's own demand_share, so it is the one to show on a family or country page; never average
-- mart_skill_gap.gap_index to get one. The 0.005 floor (0.5% of courses) stops division by zero and caps the index.
-- thin_coverage = 1 when fewer than 5 courses in all collected catalogs mention the skill.
drop table if exists mart_family_skill_gap;
GO
with fj as (select role_family, count(*) n from v_job_current group by role_family),
     jd as (select role_family, skill_id, count(*) jobs from v_job_skill group by role_family, skill_id),
     tc as (select count(*) n from stg_course),
     cd as (select skill_id, count(*) courses from v_course_skill group by skill_id),
     b as (select jd.role_family, s.skill_id, s.skill, s.family as skill_family, s.is_soft_skill, jd.jobs, fj.n family_jobs,
                  coalesce(cd.courses,0) courses, (select n from tc) denominator_courses
           from jd join fj on fj.role_family=jd.role_family join dim_skill s on s.skill_id=jd.skill_id left join cd on cd.skill_id=jd.skill_id)
select role_family, skill_id, skill, skill_family, is_soft_skill,
       jobs, family_jobs, round(1e0*jobs/family_jobs,4) demand_share,
       courses, round(1e0*courses/nullif(denominator_courses,0),4) supply_share,
       round((1e0*jobs/family_jobs)/case when 1e0*courses/nullif(denominator_courses,0)>0.005 then 1e0*courses/nullif(denominator_courses,0) else 0.005 end,2) gap_index,
       case when courses<5 then 1 else 0 end thin_coverage
into mart_family_skill_gap
from b;
