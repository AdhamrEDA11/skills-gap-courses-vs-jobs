# Power BI build guide (7 pages)

The guide itself is `docs/Power-BI-Dashboard.md` (PDF in `docs/pdf/`), the measure library is `docs/DAX-Measures.md`, and every measure is generated into `measures.dax` from `pipeline/measures_lib.py`.
Power BI Desktop could not be run while building this project, so the DAX is written against the CSV column names and not executed.

1. Load the tables from the private Google Sheet, one tab per table, with the links in `docs/Power-BI-Load-Guide.md`: the pipeline fills that sheet every day, and it is the agreed route. The CSVs in `data/exports/` are still written by a run and are not committed, so the GitHub-folder route is gone; if you want files instead, run `pipeline/run.py` locally and use the folder it writes. Job-level files (`stg_job.csv`, `fact_job_skill.csv`) are never published (job API terms).
2. Types: dates as Date/Time, shares as Decimal, keys as Text.
3. Relationships and measures: top of `measures.dax`.
4. Pages: `docs/analysis-design/03_dashboard_pages.md`. The static site shows the same 7 pages with real numbers.
5. Slicers synced across pages: source_name, role_family, skill family, soft skill flag.
6. Source links: a table visual with source_name and source_url (Web URL category) on every page.
