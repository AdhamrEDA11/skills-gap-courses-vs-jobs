-- Builds: mart_country_reach, current postings per country, split into postings that name exactly one country and postings that list several.
-- Depends on: v_job_current, job_country, dim_country. Run by: notebooks/05_marts.ipynb.
-- single_jobs counts postings placed in this country (named or place). listed_country_mentions counts postings that list this country among several,
-- so a listed posting appears once in every country it names and the listed column does not add up to a posting total.
drop table if exists mart_country_reach;
GO
select c.country_iso2, c.country, c.continent, c.region_group,
       sum(case when b.relation in ('named','place') then 1 else 0 end) single_jobs,
       sum(case when b.relation='listed' then 1 else 0 end) listed_country_mentions
into mart_country_reach
from job_country b
join v_job_current j on j.job_key=b.job_key
join dim_country c on c.country_iso2=b.country_iso2
group by c.country_iso2, c.country, c.continent, c.region_group;
