-- Builds: pipeline bookkeeping tables gate_results and pipeline_run (T-SQL).
-- Depends on: nothing. Run by: notebooks/02_clean_load.ipynb; gate rows are written by 04_quality_gates.ipynb.
create table gate_results(run_date nvarchar(10), gate nvarchar(450), scope nvarchar(450), passed int, detail nvarchar(max), source nvarchar(450), severity nvarchar(20));
create table pipeline_run(run_date nvarchar(10), run_ts nvarchar(30), source nvarchar(450), requests int, records_raw int, records_clean int, status nvarchar(max));
