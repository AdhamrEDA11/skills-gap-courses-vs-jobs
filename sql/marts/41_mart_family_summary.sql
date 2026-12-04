-- Builds: mart_family_summary, postings per role family, in two samples.
-- Depends on: v_job_current. Run by: notebooks/05_marts.ipynb.
-- Column names carry their denominator. jobs_all_sources is the canonical total: its sum is every current posting (the
-- Total Jobs measure). jobs_unfiltered_feed is a subset and share_of_unfiltered_feed is against that subset's total, not
-- against all postings. jobs_himalayas_feed and share_of_himalayas_feed are against the Himalayas feed only.
-- jobs_unfiltered_feed counts only sources collected without a keyword filter (Himalayas unfiltered feed, Arbeitnow, Jobicy, Remote OK, Remotive).
-- All other postings (jobs_all_sources minus jobs_unfiltered_feed) come from keyword queries whose depth we chose, so they are NOT used to say which family hires most.
drop table if exists mart_family_summary;
GO
with f as (select role_family, count(*) all_jobs,
                  sum(in_unfiltered_feed) feed_jobs,
                  sum(case when source='himalayas' and in_unfiltered_feed=1 then 1 else 0 end) himalayas_feed_jobs,
                  sum(case when salary_min>0 and currency='USD' and salary_period in('annual','yearly') then 1 else 0 end) usd_salary_jobs
           from v_job_current group by role_family)
select role_family, all_jobs jobs_all_sources, feed_jobs jobs_unfiltered_feed,
       round(1e0*feed_jobs/nullif((select sum(feed_jobs) from f),0),4) share_of_unfiltered_feed,
       himalayas_feed_jobs jobs_himalayas_feed,
       round(1e0*himalayas_feed_jobs/nullif((select sum(himalayas_feed_jobs) from f),0),4) share_of_himalayas_feed,
       usd_salary_jobs
into mart_family_summary
from f;
