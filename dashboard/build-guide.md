# Power BI build guide (7 pages)
Get Data > Text/CSV for each file in data/exports. Set types: dates (posted_at, expires_at, last_modified) as Date/Time; share columns as Decimal; keys as Text. Create the relationships listed at the top of measures.dax. `stg_course[is_data_course]` is exported by the pipeline (1 = matches a data skill).
Slicers synced across pages: source_name, role_family, seniority, region_group, skill family.
Page-by-page visuals, measures, drill-through: see docs-pdf/Skills-Gap-Plan-v2.pdf section 3 and 01-analysis-and-design/03_dashboard_pages.md. The static site/ pages show the same pages populated with the real numbers as targets.
Drill-through: create page 5 with a drill-through filter on dim_skill[skill]; add a Back button.
Source links: add a table visual with source_name and source_url (Web URL data category) on every page.
