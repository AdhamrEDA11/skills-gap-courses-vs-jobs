-- Builds: the raw store (data/raw.db), a SQLite file: verbatim API responses and the pull log. This is the only SQLite file left; the warehouse is on SQL Server.
-- Depends on: nothing. Run by: notebooks/01_collect.ipynb.
-- Rule: raw rows are never edited; cleaning happens only in the warehouse.
create table if not exists raw(
  source     text,   -- collector id, e.g. himalayas, mit_ocw
  page_key   text,   -- page or query key within the source
  run_date   text,   -- collection day (YYYY-MM-DD)
  fetched_at text,   -- UTC timestamp of the fetch
  url        text,   -- exact request URL
  body       text,   -- response JSON, verbatim
  primary key(source,page_key,run_date));
create table if not exists pull_log(
  id integer primary key,
  source text, run_date text, started text, finished text,
  requests int, records int, status text, note text);
