-- Builds: fills dim_role_family, one row per role family found in current postings. It is the key every family table joins to.
-- Depends on: v_job_current, dim_role_family (created by schema/10). Run by: notebooks/05_marts.ipynb, before the marts.
insert into dim_role_family(role_family, is_unclassified)
select distinct role_family, case when role_family='Other / unclassified' then 1 else 0 end
from v_job_current where role_family is not null;
