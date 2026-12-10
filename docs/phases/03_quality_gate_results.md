# Quality gate results

> What every quality gate checks and what each one covers. A blocking gate stops the run before anything is published, with one exception: when a source is marked as schema drift, its failing gates are recorded as exempt instead of failing so the other sources can publish, and the site lists them for that run. An advisory gate (a source returning more rows than its own median, or an evergreen board whose postings are old) is recorded and shown on the health page and never stops a run. Every other gate on a published run has passed.

<!-- toc -->
**Contents**

- [1. Summary](#1-summary)
- [2. Gates and what they cover](#2-gates-and-what-they-cover)
- [3. Sources in the run log](#3-sources-in-the-run-log)
- [4. The clean-row floor](#4-the-clean-row-floor)
- [5. Advisory flags in this run](#5-advisory-flags-in-this-run)

<!-- /toc -->

## 1. Summary

**Blocking gates passed: 137 of 137.** 4 advisory flag(s) in this run, named in section 5 and on the health page: recorded, not counted as a pass and not counted as a failure.

Gates are defined in `notebooks/04_quality_gates.ipynb`. Every gate passes on every published run, except the gates recorded as exempt for a source marked as schema drift and the gates recorded as not checked because their source was too small or the history they need was too short; the site lists both, with the source, on the health page for that run. The per-run results are in the `gate_results` table of the warehouse and are not repeated here, because they change daily.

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
| G11 greenhouse metadata block states an employment type for >= 10% of current postings (nothing read it before 7 Dec 2026) | Employment type and work mode are in their closed sets, and the sources that publish an employment field state it | greenhouse |
| G12 dim_country is complete and covers every resolved country | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G12 job_country bridge keeps single-country postings once and lists only countries a posting names | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G12 dedup_key is set, unique among current postings, and every duplicate points at a kept posting | The country dimension is complete, the job-country bridge keeps single-country postings once, and dedup_key is set, unique among current postings and points every duplicate at a kept posting | all |
| G13 pull status is ok or partial and its counts match the rows served |  | each source |
| G14 every served row was collected in this run |  | each source |
| G15 clean rows are at least 60% of the source median of its last 7 runs |  | each source |
| G16 clean rows are no more than twice the source median of its last 7 runs |  | each source |
| G17 median posting age is within 45 days |  | each source |
| G18 clean rows are no more than 10x the source median of its last 7 runs |  | each source |
| G19 posted_at is present and parses on at least 80% of a source postings |  | each source |
| R1 dropped rows with empty title | Rows with an empty title are dropped and recorded | all |

## 3. Sources in the run log

Every source writes one row to `pipeline_run` with its requests, raw records, clean rows and status. A source that loads no rows fails gate G1, so a blocked or empty source can never be published silently.

## 4. The clean-row floor

G15 compares a source's clean rows with the median of its own last seven runs, and needs three earlier days with rows before it compares anything. Until the run history holds three earlier days, G15 is recorded as not checked for that run and listed on the site's health page with the number of earlier runs it had; before that, a source that shrinks is caught only by G1 (rows loaded above 0) and G13 (pull status).

## 5. Advisory flags in this run

These are recorded and shown, and they did not stop the run:

| Gate | Source | What it measured |
|---|---|---|
| G16 clean rows are no more than twice the source median of its last 7 runs | jobicy | 1701 clean rows today against a median of 500 over its last 7 run(s) with rows, 3.40x |
| G17 median posting age is within 45 days | ashby | 2596 postings, 0 without a date (0%); median age 49 days; older than 45 days |
| G17 median posting age is within 45 days | greenhouse | 10987 postings, 0 without a date (0%); median age 52 days; older than 45 days |
| G17 median posting age is within 45 days | lever | 110 postings, 0 without a date (0%); median age 89 days; older than 45 days |
