# System concept

> The whole system on one page: the sources, the warehouse, what is published, and what runs it.

<!-- no-toc -->

<img src="assets/flow.svg" alt="The pipeline from the public sources through the warehouse to the site and the documents, with the quality gates as a checkpoint and the daily automation underneath" style="width:97%">

<p class="legend"><b>Legend.</b> Navy box: a stage of the pipeline, one notebook. White box with a blue edge: the tables that stage writes. Orange band: the quality gates every run must pass before anything is published. Dashed box: a source probed and blocked, so not used. Grey band: the automation.</p>

<b>How it runs.</b> One collector per source stores the response verbatim, so every number later can be traced back to it. The later stages clean and classify the rows, match them against one 181-skill dictionary and write the warehouse; the marts turn those tables into shares, a gap index, learning paths and trend rows.

The gates sit between the facts and the marts: 46 checks on row counts, duplicates, dates, salary bounds, family coverage and the data dictionary. A failure stops the run before a mart, a page or a commit exists. `daily.yml` runs the notebooks at 01:17 UTC (05:47 and 13:07 as fallbacks), then the tests, then these PDFs, then the commit; `pages.yml` publishes `site/`. n8n can start the same run through `repository_dispatch`.
