# Power BI build guide

The guide itself is `docs/Power-BI-Dashboard.md` (PDF in `docs/pdf/`), the measure library is `docs/DAX-Measures.md`, and every measure is generated into `measures-model.dax` from `pipeline/model/measures_lib.py`.
Power BI Desktop could not be run while building this project, so the DAX is written against the CSV column names and not executed.

1. Load the tables over the Web connector from the public repository, as `docs/Power-BI-Sheet-Load.md` sets out, one query per table. The private Google Sheet is a mirror the pipeline keeps for reading, not the load route: it is private, so nobody else can open it, and the model does not read it.
2. Types: dates as Date/Time, shares as Decimal, keys as Text.
3. Relationships and measures: top of `measures-model.dax`.
4. Pages: `docs/analysis-design/04_dashboard_pages.md`. The report has 8 analysis pages (Overview, Role families, Skills & pay, Course supply, Skill gaps, Paths, Trends, Geography) plus a separate Model tab; the static site carries the same 8 analysis pages plus a home page, drawn from the same warehouse.
5. Slicers synced across pages: source_name, role_family, skill family, soft skill flag.
6. Source links: a table visual with source_name and source_url (Web URL category) on every page.
