# Quality gate results

> What every quality gate checks and what each one covers. A blocking gate stops the run before anything is published, with one exception: when a source is marked as schema drift, its failing gates are recorded as exempt instead of failing so the other sources can publish, and the site lists them for that run. An advisory gate (a source returning more rows than its own median, or an evergreen board whose postings are old) is recorded and shown on the health page and never stops a run. Every other gate on a published run has passed.

<!-- toc -->
**Contents**

- [What a gate is for](#what-a-gate-is-for)
- [Gates and what they cover](#gates-and-what-they-cover)
- [Sources in the run log](#sources-in-the-run-log)
- [The clean-row floor](#the-clean-row-floor)
- [Where the results of a run live](#where-the-results-of-a-run-live)

<!-- /toc -->

## What a gate is for

Gates are defined in `notebooks/04_quality_gates.ipynb`. Every gate passes on every published run, except the gates recorded as exempt for a source marked as schema drift and the gates recorded as not checked because their source was too small or the history they need was too short; the site lists both, with the source, on the health page for that run. The per-run results are in the `gate_results` table of the warehouse and are shown on the dashboard, and they are not repeated here: this document describes the checks, not the numbers of one day.

## Gates and what they cover

| Gate | What it checks | Scope |
|---|---|---|
| G1 rows loaded | Every source loaded rows | each source |
| G2 title and url | No empty title or URL | each source |
| G3 duplicate key | No duplicate key | each source |
| G4 posted dates | No posting dated in the future | all |
| G5 salary bounds | Minimum salary never above maximum | all |
| G6 skill hit rate | Skills matched in most postings of each job source | each source |
| G7 family coverage | Enough role families to compare, and the unclassified share stays low | all |
| G8 provenance | Source name and URL on every row | each source |
| G9 data dictionary | Data dictionary matches the warehouse columns | all |
| G10 country fields | Country fields agree with the lookup, and most postings of each larger source resolve to one country | all and each source |
| G11 employment fields | Employment type and work mode are in their closed sets, and the sources that publish an employment field state it | all and each source |
| G12 country tables and keys | The country dimension is complete, the job-country bridge keeps single-country postings once, and `dedup_key` is set, unique among current postings and pointing every duplicate at a kept posting | all |
| G13 pull status | Pull status is ok or partial, and its counts match the rows served | each source |
| G14 served rows | Every served row was collected in this run | each source |
| G15 clean-row floor | Clean rows are not far below the source's own recent median | each source |
| G16 volume ceiling | Clean rows are not far above the source's own recent median | each source |
| G17 listing age | The median listing age of each board is reported | each source |
| G18 volume ceiling, wider | Clean rows are not many times the source's own recent median | each source |
| G19 posted date present | `posted_at` is present and parses on most of a source's postings | each source |
| R1 empty titles | Rows with an empty title are dropped and recorded | all |

## Sources in the run log

Every source writes one row to `pipeline_run` with its requests, raw records, clean rows and status. A source that loads no rows fails gate G1, so a blocked or empty source can never be published silently.

## The clean-row floor

The floor compares a source's clean rows with the median of its own recent runs, and it needs a few earlier days with rows before it compares anything. Until the run history holds that much, the floor is recorded as not checked for that run and listed on the site's health page with how much earlier history it had; before that, a source that shrinks is caught only by G1 (rows loaded above zero) and G13 (pull status).

## Where the results of a run live

The dashboard's trends and quality page carries the checks of the current run and the sources they flagged, and the `gate_results` table carries one row per check per run. The site's health page names every source that was blocked, partial or exempt on the day it was published.
