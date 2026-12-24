"""The relationships of the Power BI model: (one side table, key, many side table, key, '1' when one to one else '*').
One list, read by the diagram and by the measure document, so they cannot differ. Checked by pipeline/warehouse/verify_model.py."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
# The two course relationships hang off dim_course, not stg_course: the facts keep one block per run date and a catalogue
# can drop a course an earlier block still names, so a snapshot as the one side orphans that history.
# Every relationship is declared one-to-many, single direction (one side filters the many side), even where the many side happens
# to be unique (mart_skill_gap, mart_family_summary, mart_country_summary, mart_country_reach). Power BI forces one-to-one
# relationships to filter both ways, which lets a filter on a mart climb into the dimension. pipeline_run has no dimension
# relationship: it is a run log with its own source column, and its only relationship is the Date one below, so a selected
# day shows that day's sources and records instead of the newest run's.
# No dimension relationship. pipeline_run is the run log; course_day is the day index the Date table starts from, and
# it carries no measure a slicer would filter.
UNRELATED = ['pipeline_run', 'course_day']
RELS = [('dim_skill','skill_id','mart_skill_gap','skill_id','*'),('dim_skill','skill_id','fact_course_skill','skill_id','*'),
('dim_course','course_key','fact_course_skill','course_key','*'),('dim_skill','skill_id','mart_family_skill_gap','skill_id','*'),
('dim_skill','skill_id','mart_country_skill_gap','skill_id','*'),('dim_role_family','role_family','mart_family_skill_gap','role_family','*'),
('dim_role_family','role_family','mart_family_summary','role_family','*'),('dim_role_family','role_family','mart_source_family','role_family','*'),
('dim_role_family','role_family','fact_family_path','role_family','*'),('dim_course','course_key','fact_family_path','course_key','*'),
('dim_catalog','source','stg_course','source','*'),('dim_source','source','mart_source_family','source','*'),
('dim_source','source','mart_source_region','source','*'),('dim_source','source','mart_country_coverage','source','*'),
('dim_source','source','gate_results','source','*'),
('dim_country_region','region_group','dim_country','region_group','*'),('dim_source_region','region_group','mart_source_region','region_group','*'),
('dim_country','country_iso2','mart_country_summary','country_iso2','*'),('dim_country','country_iso2','mart_country_reach','country_iso2','*'),
('dim_country','country_iso2','mart_country_skill_gap','country_iso2','*'),('dim_employment_type','employment_type_std','mart_job_mix','employment_type_std','*'),
('dim_work_mode','work_mode','mart_job_mix','work_mode','*'),
('dim_skill','skill_id','skill_daily','skill_id','*'),
('dim_source','source','mart_source_family_skill','source','*'),('dim_role_family','role_family','mart_source_family_skill','role_family','*'),
('dim_skill','skill_id','mart_source_family_skill','skill_id','*'),('dim_source','source','mart_source_country','source','*'),
('dim_country','country_iso2','mart_source_country','country_iso2','*')]

# The four published course aggregates: every source at provider and skill level only, so a provider whose per-course rows may
# not be published still appears in a market count. (source, provider) is the key of three of them; the skill summary joins
# dim_skill on skill_id. None of them carries run_date, so none of them is related to Date.
AGG_RELS = [('dim_source','source','mart_course_provider','source','*'),
('dim_source','source','mart_course_level','source','*'),
('dim_source','source','mart_course_hours','source','*'),
('dim_source','source','mart_course_provider_skill','source','*'),
('dim_skill','skill_id','mart_course_provider_skill','skill_id','*')]

# Tables the model reads from the daily history (data/history/<table>.csv) instead of the latest export: one block of rows per
# run date, run_date as the first column. Every one of them relates to the Date table on run_date, so filtering the Date table to
# an earlier day returns that day's rows instead of leaving the slicer dead. build_load_docs.py, history_tables.py and
# model_guard.py all read this list, so the model, the store and the documents cannot disagree about which tables keep history.
HISTORY_TABLES = ['mart_skill_gap', 'mart_family_summary', 'mart_family_skill_gap', 'mart_country_summary',
                  'mart_country_skill_gap', 'mart_country_coverage', 'mart_country_reach', 'mart_source_family',
                  'mart_source_region', 'mart_source_family_skill', 'mart_source_country', 'mart_job_mix',
                  'fact_family_path', 'fact_course_skill', 'gate_results',
                  # the days whose course tables the archive rebuilt. It carries no measure: it is here so the Date table
                  # starts on the first day every page can answer, which is the first rebuilt day. Before 18 December
                  # 2026 the Date table started on 5 December while pages 1 and 4 could only be read from the 10th, so
                  # the slicer offered five days that returned nothing on those pages.
                  'course_day']

# The Date table is not a sheet tab: Power BI builds it in DAX (dashboard/date-table.dax) from skill_daily[run_date]. Its
# relationships are listed here so the diagram and the documents read them from one place; the guard checks them separately
# (every run_date is a real date, the Date table covers them, and every history table is related).
CALC_TABLES = ['Date']
CALC_RELS = [('Date','Date','skill_daily','run_date','*'), ('Date','Date','pipeline_run','run_date','*')] + [('Date','Date',t,'run_date','*') for t in HISTORY_TABLES]

# The local model: the two edges that only exist when the posting-level tables are loaded from a local run. They are declared
# here so the diagram, the documents and the guard read them from one place instead of the diagram alone. stg_job[posted_at]
# is already typed as a date (pipeline/warehouse/export_types.py DATE_COLS), so it can be the many side of a date relationship.
LOCAL_RELS = [('Date','Date','stg_job','posted_at','*'), ('stg_job','job_key','fact_job_skill','job_key','*')]

# pipeline_run's one relationship is the Date one above. published_manifest is the only model table with no relationship:
# it is the publish record (one row per published file, with the run date it declares), not a snapshot to slice. Nothing is
# pending: every published mart is exported, so its relationships are in RELS.
PENDING_RELS = []
