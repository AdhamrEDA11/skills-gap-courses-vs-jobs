"""The relationships of the Power BI model: (one side table, key, many side table, key, '1' when one to one else '*').
One list, read by the diagram and by the measure document, so they cannot differ. Checked by pipeline/verify_model.py."""
# Every relationship is declared one-to-many, single direction (one side filters the many side), even where the many side happens
# to be unique (mart_skill_gap, mart_family_summary, mart_country_summary, mart_country_reach). Power BI forces one-to-one
# relationships to filter both ways, which lets a filter on a mart climb into the dimension. pipeline_run is deliberately not
# related to anything: it is a stand-alone run log with its own source column.
UNRELATED = ['pipeline_run']
RELS = [('dim_skill','skill_id','mart_skill_gap','skill_id','*'),('dim_skill','skill_id','fact_course_skill','skill_id','*'),
('stg_course','course_key','fact_course_skill','course_key','*'),('dim_skill','skill_id','mart_family_skill_gap','skill_id','*'),
('dim_skill','skill_id','mart_country_skill_gap','skill_id','*'),('dim_role_family','role_family','mart_family_skill_gap','role_family','*'),
('dim_role_family','role_family','mart_family_summary','role_family','*'),('dim_role_family','role_family','mart_source_family','role_family','*'),
('dim_role_family','role_family','fact_family_path','role_family','*'),('stg_course','course_key','fact_family_path','course_key','*'),
('dim_catalog','source','stg_course','source','*'),('dim_source','source','mart_source_family','source','*'),
('dim_source','source','mart_source_region','source','*'),('dim_source','source','mart_country_coverage','source','*'),
('dim_source','source','gate_results','source','*'),
('dim_country_region','region_group','dim_country','region_group','*'),('dim_source_region','region_group','mart_source_region','region_group','*'),
('dim_country','country_iso2','mart_country_summary','country_iso2','*'),('dim_country','country_iso2','mart_country_reach','country_iso2','*'),
('dim_country','country_iso2','mart_country_skill_gap','country_iso2','*'),('dim_employment_type','employment_type_std','mart_job_mix','employment_type_std','*'),
('dim_work_mode','work_mode','mart_job_mix','work_mode','*')]

# Tables in sql/marts but not yet in the published exports (the warehouse has not been re-run). Add these rels to RELS when
# their CSVs exist: mart_source_family_skill (source, role_family, skill_id) and mart_source_country (source, country_iso2).
PENDING_RELS = [('dim_source','source','mart_source_family_skill','source','*'),('dim_role_family','role_family','mart_source_family_skill','role_family','*'),
('dim_skill','skill_id','mart_source_family_skill','skill_id','*'),('dim_source','source','mart_source_country','source','*'),
('dim_country','country_iso2','mart_source_country','country_iso2','*')]
