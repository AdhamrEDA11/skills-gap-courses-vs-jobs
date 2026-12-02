-- Builds: pipeline bookkeeping tables gate_results and pipeline_run.
-- Depends on: nothing. Run by: notebooks/02_clean_load.ipynb; gate rows are written by 04_quality_gates.ipynb.
create table gate_results(run_date text, gate text, scope text, passed int, detail text);
create table pipeline_run(run_date text, source text, requests int, records_raw int, records_clean int, status text);
