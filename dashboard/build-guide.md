# Power BI build guide

The measure library is `docs/DAX-Measures.md`, and every measure is generated into `measures-model.dax` from `pipeline/model/measures_lib.py`. The written build guide, the page spec and the sheet-load document were retired on 24 December 2026: Adham builds the report himself, and the page design it follows is `Analysis-and-Design/04_dashboard_pages.md`.
Power BI Desktop could not be run while building this project, so the DAX is written against the CSV column names and not executed.

1. Load the tables over the Web connector from the public repository, one query per table; the M queries are in `powerbi-sheet-load.txt` beside this file, and they read `data/published/` on `main`. The private Google Sheet is a mirror the pipeline keeps for reading, not the load route: it is private, so nobody else can open it, and the model does not read it.
2. Types: dates as Date/Time, shares as Decimal, keys as Text.
3. Relationships and measures: top of `measures-model.dax`.
4. Pages: `Analysis-and-Design/04_dashboard_pages.md`. The report has the eight analysis views (Overview, Role families, Skills & pay, Course supply, Skill gaps, Paths, Trends, Geography) plus a separate Model view; the interactive dashboard carries the same views, drawn from the same warehouse.
5. Slicers synced across pages: source_name, role_family, skill family, soft skill flag.
6. Source links: a table visual with source_name and source_url (Web URL category) on every page.
