# Quality gate results

> What every quality gate checks and what each one covers. A failed gate stops the run before anything is published, so a published run has passed all of them.

<!-- toc -->
**Contents**

- [1. Summary](#1-summary)
- [2. Gates and what they cover](#2-gates-and-what-they-cover)
- [3. Sources in the run log](#3-sources-in-the-run-log)

<!-- /toc -->

## 1. Summary

Gates are defined in `notebooks/04_quality_gates.ipynb`. Every gate passes on every published run; the per-run results are in the `gate_results` table of the warehouse and are not repeated here, because they change daily.

## 2. Gates and what they cover

| Gate | What it checks | Scope |
|---|---|---|
| G1 rows loaded > 0 | Every source loaded rows | each source |
| G2 no null/empty title or url | No empty title or URL | each source |
| G3 no duplicate key | No duplicate key | each source |
| G4 no future posted dates | No posting dated in the future | all |
| G5 salary min<=max | Minimum salary never above maximum | all |
| G6 skill hit rate >= 50% of current postings | Skills matched in most postings of each job source | each source |
| G7 role families with 30+ postings >= 3 and unclassified < 25% | Enough role families, and the unclassified share stays low | all |
| G8 source_name and source_url present | Source name and URL on every row | each source |
| G9 data dictionary matches warehouse columns | Data dictionary matches the warehouse columns | all |
| G10 country fields consistent with the lookup | Country fields agree with the lookup, and most postings of each larger source resolve to one country | all |
| G10 country resolved for >= 50% of current postings (sources with 30+ postings) | Country fields agree with the lookup, and most postings of each larger source resolve to one country | each source |
| G11 employment type and work mode are in their closed sets | Employment type and work mode are in their closed sets, and the sources that publish an employment field state it | all |
| G11 employment type stated for >= 20% of current postings (sources with 30+ postings) | Employment type and work mode are in their closed sets, and the sources that publish an employment field state it | each source |
| G12 dim_country is complete and covers every resolved country | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G12 job_country bridge keeps single-country postings once and lists only countries a posting names | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G12 dedup_key is set, unique among current postings, and every duplicate points at a kept posting | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G13 pull status is ok or partial and its counts match the rows served |  | each source |
| G14 every served row was collected in this run |  | each source |
| G15 clean rows are at least 60% of the source median of its last 7 runs |  | each source |
| R1 dropped rows with empty title | Rows with an empty title are dropped and recorded | all |

## 3. Sources in the run log

Every source writes one row to `pipeline_run` with its requests, raw records, clean rows and status. A source that loads no rows fails gate G1, so a blocked or empty source can never be published silently.
