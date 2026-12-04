-- Builds: mart_country_summary, current postings per country, for the postings that resolve to exactly one country.
-- Depends on: v_job_current (country columns from pipeline/geo.py). Run by: notebooks/05_marts.ipynb.
-- Postings with no single country (a region phrase, several countries, no usable text) are not in this table;
-- mart_country_coverage says how many there are and why. share_of_all_jobs is against all current postings (the canonical
-- total, 21,626 on 4 Dec), so the gap to 1 across the table is the excluded share. share_of_placed_jobs is against the
-- placed postings only (18,786 on 4 Dec) and always sums to 1. The two must never be compared or mixed.
drop table if exists mart_country_summary;
GO
with t as (select count(*) n from v_job_current),
     r as (select count(*) n from v_job_current where country_iso2 is not null)
select country_iso2, country, count(*) jobs,
       sum(case when country_method='named' then 1 else 0 end) named_jobs,
       sum(case when country_method='place' then 1 else 0 end) place_jobs,
       round(1e0*count(*)/nullif((select n from r),0),4) share_of_placed_jobs,
       round(1e0*count(*)/nullif((select n from t),0),4) share_of_all_jobs
into mart_country_summary
from v_job_current where country_iso2 is not null
group by country_iso2, country;
