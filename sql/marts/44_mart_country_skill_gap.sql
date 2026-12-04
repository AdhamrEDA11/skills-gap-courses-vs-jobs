-- Builds: mart_country_skill_gap, demand per country and skill against course supply.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- Only postings that resolve to exactly one country count, and only countries with at least 30 such postings are
-- listed, so a share is never read off a handful of postings. demand_share = country postings mentioning the skill /
-- country postings. Supply is global (the catalogs are not country-specific), so supply_share is the same as in
-- mart_skill_gap and the gap index uses the same floor.
-- jobs and courses are not additive across skills (a posting names several skills): never sum them. The country total is
-- country_jobs, one repeated value per country. gap_index uses this table's own demand_share, so it is the one to show on a
-- country page; never average mart_skill_gap.gap_index to get one. The 0.005 floor (0.5% of courses) stops division by zero.
drop table if exists mart_country_skill_gap;
GO
with cj as (select country_iso2, country, count(*) n from v_job_current where country_iso2 is not null group by country_iso2, country having count(*)>=30),
     jd as (select j.country_iso2, f.skill_id, count(*) jobs from v_job_current j join v_job_skill f on f.job_key=j.job_key
            where j.country_iso2 is not null group by j.country_iso2, f.skill_id),
     tc as (select count(*) n from stg_course),
     cd as (select skill_id, count(*) courses from v_course_skill group by skill_id),
     b as (select cj.country_iso2, cj.country, s.skill_id, s.skill, s.family as skill_family, s.is_soft_skill,
                  jd.jobs, cj.n country_jobs, coalesce(cd.courses,0) courses, (select n from tc) denominator_courses
           from jd join cj on cj.country_iso2=jd.country_iso2 join dim_skill s on s.skill_id=jd.skill_id left join cd on cd.skill_id=jd.skill_id)
select country_iso2, country, skill_id, skill, skill_family, is_soft_skill,
       jobs, country_jobs, round(1e0*jobs/country_jobs,4) demand_share,
       courses, round(1e0*courses/nullif(denominator_courses,0),4) supply_share,
       round((1e0*jobs/country_jobs)/case when 1e0*courses/nullif(denominator_courses,0)>0.005 then 1e0*courses/nullif(denominator_courses,0) else 0.005 end,2) gap_index,
       case when courses<5 then 1 else 0 end thin_coverage
into mart_country_skill_gap
from b;
