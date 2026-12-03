-- Builds: mart_country_skill_gap, demand per country and skill against course supply.
-- Depends on: v_job_current, v_job_skill, stg_course, v_course_skill, dim_skill. Run by: notebooks/05_marts.ipynb.
-- Only postings that resolve to exactly one country count, and only countries with at least 30 such postings are
-- listed, so a share is never read off a handful of postings. demand_share = country postings mentioning the skill /
-- country postings. Supply is global (the catalogs are not country-specific), so supply_share is the same as in
-- mart_skill_gap and the gap index uses the same floor.
drop table if exists mart_country_skill_gap;
create table mart_country_skill_gap as
with cj as (select country_iso2, country, count(*) n from v_job_current where country_iso2 is not null group by 1,2 having count(*)>=30),
     jd as (select j.country_iso2, f.skill_id, count(*) jobs from v_job_current j join v_job_skill f on f.job_key=j.job_key
            where j.country_iso2 is not null group by 1,2),
     tc as (select count(*) n from stg_course),
     cd as (select skill_id, count(*) courses from v_course_skill group by 1)
select cj.country_iso2, cj.country, s.skill, s.family as skill_family, s.is_soft_skill,
       jd.jobs, cj.n country_jobs, round(1.0*jd.jobs/cj.n,4) demand_share,
       coalesce(cd.courses,0) courses, round(1.0*coalesce(cd.courses,0)/(select n from tc),4) supply_share,
       round((1.0*jd.jobs/cj.n)/max(1.0*coalesce(cd.courses,0)/(select n from tc),0.005),2) gap_index,
       case when coalesce(cd.courses,0)<5 then 1 else 0 end thin_coverage
from jd join cj using(country_iso2) join dim_skill s using(skill_id) left join cd using(skill_id);
