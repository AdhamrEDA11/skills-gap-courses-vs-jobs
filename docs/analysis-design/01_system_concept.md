# System concept

> The whole system on one page: the sources, the warehouse, what is published, and what runs it.

<img src="analysis-design/diagrams/01-context.png" alt="Context diagram: the system as one process, the parties outside it, and the data that crosses the boundary">

<p class="cap">The system in context. Five job sources and four course catalogs feed one process; the reader receives pages and exports, the maintainer receives the gate report and the documents, and a cron or an n8n dispatch starts a run and reads back its status. The note at the left records the nine sources that refused automated access.</p>

<b>How it runs.</b> One collector per source stores the response verbatim, so every number later can be traced back to it. The later stages clean and classify the rows, match them against one 181-skill dictionary and write the warehouse; the marts turn those tables into shares, a gap index, learning paths and trend rows.

The gates sit between the facts and the marts: 46 checks on row counts, duplicates, dates, salary bounds, family coverage and the data dictionary. A failure stops the run before a mart, a page or a commit exists. `daily.yml` runs the notebooks at 01:17 UTC (05:47 and 13:07 as fallbacks), then the tests, then these PDFs, then the commit; `pages.yml` publishes `site/`. n8n can start the same run through `repository_dispatch`.
