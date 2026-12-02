# Data skills gap dashboard (data-skills-gap-dashboard)

Live site: https://adhamreda11.github.io/data-skills-gap-dashboard/ . Repo: https://github.com/AdhamrEDA11/data-skills-gap-dashboard

Data skills gap: what data jobs ask for vs what free courses teach.

Question: which data skills do employers ask for, how well do free courses cover them, and where is the gap?

- `01-analysis-and-design/`: target question, source register (allowed and blocked), 7 dashboard pages, architecture
- `02-build-phases/`: phase plan, phase write-ups, quality gate results
- `03-data-dictionary.md`: tables, columns, cleaning rules
- `src/`: collectors, cleaner/loader, skill dictionary, marts, site builder
- `data/`: raw.db (verbatim API responses), warehouse.db (SQLite), exports/ (CSVs for Power BI)
- `dashboard/`: DAX measures and Power BI build guide (not run in Power BI Desktop)
- `site/`: static website (open `site/index.html`, or publish the folder with GitHub Pages)
- `docs-pdf/`: the plan as PDF

Run everything: `./run_daily.sh`. Tests: `python3 tests/test_pipeline.py`.
Every row keeps `source_name` and `source_url`. Job data comes from Himalayas, Arbeitnow, Jobicy, Remote OK and Remotive; follow each one's attribution terms (see site/sources.html). No data is invented or estimated; blanks stay blank.
