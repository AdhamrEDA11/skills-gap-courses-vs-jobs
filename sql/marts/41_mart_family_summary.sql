-- Builds: mart_family_summary, postings per role family, in two samples.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- feed_jobs counts only sources collected without a keyword filter (Himalayas unfiltered feed, Arbeitnow, Jobicy, Remote OK, Remotive).
-- All other postings come from keyword queries whose depth we chose, so they are NOT used to say which family hires most.
drop table if exists mart_family_summary;
create table mart_family_summary as
with f as (select role_family, count(*) all_jobs,
                  sum(in_unfiltered_feed) feed_jobs,
                  sum(case when source='himalayas' and in_unfiltered_feed=1 then 1 else 0 end) himalayas_feed_jobs,
                  sum(case when salary_min>0 and currency='USD' and salary_period in('annual','yearly') then 1 else 0 end) usd_salary_jobs
           from v_job_current group by 1)
select role_family, all_jobs, feed_jobs,
       round(1.0*feed_jobs/(select sum(feed_jobs) from f),4) feed_share,
       himalayas_feed_jobs,
       round(1.0*himalayas_feed_jobs/(select sum(himalayas_feed_jobs) from f),4) himalayas_feed_share,
       usd_salary_jobs
from f;
