# System concept

> The whole system on one page: the sources, the warehouse, what is published, and what runs it.

<img src="analysis-design/diagrams/01-context.png" alt="Context diagram: the system as one process, the parties outside it, and the data that crosses the boundary">

<p class="cap">The system in context. The job feeds and the course catalogs feed one process; the reader receives pages and exports, the maintainer receives the gate report and the documents, and a cron, the watchdog or an n8n dispatch starts a run, which reports its own result to the phone. The note at the left records the sources that refused automated access.</p>

<b>How it runs.</b> One collector per source stores the response verbatim, so every number later can be traced back to it. The later stages clean and classify the rows, match them against one skill dictionary and write the warehouse; the marts turn those tables into shares, a gap index, coverage paths, country aggregates and trend rows.

The gates sit between the facts and the marts: Checks on row counts, duplicates, dates, salary bounds, family coverage, the data dictionary, country fields and the country tables. After the marts, a final set of model checks verifies keys, references and totals. A failure stops the run before a mart, a page or a commit exists. `daily.yml` runs the notebooks on six daily slots (the first after the UTC date turns, the rest exiting early once the day is loaded), then the tests, then these PDFs, then the commit; `pages.yml` publishes `site/`. n8n can start the same run through `repository_dispatch`.
