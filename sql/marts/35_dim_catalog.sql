-- Builds: dim_catalog, the course sources only (the catalogs that stg_course rows come from).
-- Depends on: dim_source. Run by: notebooks/05_marts.ipynb, before the marts.
-- Why it exists: dim_source holds job sources and course sources. If stg_course hung off dim_source, a job source picked in a
-- slicer would filter every course out and a catalog picked would filter every job out. stg_course[source] relates to
-- dim_catalog instead; dim_source stays for the job marts, pipeline_run and gate_results.
drop table if exists dim_catalog;
GO
select source, source_name, source_url, license_terms, access
into dim_catalog
from dim_source where kind = 'course';
