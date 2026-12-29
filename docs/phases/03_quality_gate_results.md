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

**275 of 339 gates passed (0 blocking failures, 62 advisory flags, 2 not checked).** The 62 advisory flags are named in section 5 and on the health page: recorded, not counted as a pass and not counted as a failure. A gate the run did not check covers nothing in that run.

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
| G17 median listing age by board |  | each source |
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
| G17 median listing age by board | ashby: Alchemy | 14 postings, 0 without a date (0%); median age 88 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: Anyscale | 21 postings, 0 without a date (0%); median age 103 days; older than 45 days; newest posting 13 days before the run |
| G17 median listing age by board | ashby: Benchling | 51 postings, 0 without a date (0%); median age 48 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: ClickUp | 41 postings, 0 without a date (0%); median age 60 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | ashby: Cohere | 139 postings, 0 without a date (0%); median age 50 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | ashby: Hex | 40 postings, 0 without a date (0%); median age 48.5 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: Linear | 31 postings, 0 without a date (0%); median age 145 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | ashby: Notion | 173 postings, 0 without a date (0%); median age 62 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: OpenAI | 873 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | ashby: Oyster | 15 postings, 0 without a date (0%); median age 47 days; older than 45 days; newest posting 12 days before the run |
| G17 median listing age by board | ashby: Plaid | 125 postings, 0 without a date (0%); median age 68 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | ashby: Ramp | 177 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: Render | 48 postings, 0 without a date (0%); median age 54 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | ashby: Sentry | 32 postings, 0 without a date (0%); median age 81 days; older than 45 days; newest posting 27 days before the run |
| G17 median listing age by board | ashby: Supabase | 75 postings, 0 without a date (0%); median age 62 days; older than 45 days; newest posting 8 days before the run |
| G17 median listing age by board | ashby: Temporal | 97 postings, 0 without a date (0%); median age 48 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: Adyen | 194 postings, 0 without a date (0%); median age 85 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | greenhouse: Affirm | 197 postings, 0 without a date (0%); median age 54 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Airtable | 10 postings, 0 without a date (0%); median age 49 days; older than 45 days; newest posting 13 days before the run |
| G17 median listing age by board | greenhouse: Anthropic | 735 postings, 0 without a date (0%); median age 70 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Asana | 116 postings, 0 without a date (0%); median age 47 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: Brex | 281 postings, 0 without a date (0%); median age 47 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | greenhouse: Canonical | 319 postings, 0 without a date (0%); median age 897 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | greenhouse: Carta | 60 postings, 0 without a date (0%); median age 74 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: Celonis | 254 postings, 0 without a date (0%); median age 55 days; older than 45 days; newest posting 2 days before the run |
| G17 median listing age by board | greenhouse: Chime | 75 postings, 0 without a date (0%); median age 47 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: CircleCI | 17 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 14 days before the run |
| G17 median listing age by board | greenhouse: Cloudflare | 535 postings, 0 without a date (0%); median age 57 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Cockroach Labs | 7 postings, 0 without a date (0%); median age 85 days; older than 45 days; newest posting 26 days before the run |
| G17 median listing age by board | greenhouse: Coinbase | 210 postings, 0 without a date (0%); median age 70 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | greenhouse: Consensys | 9 postings, 0 without a date (0%); median age 61 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | greenhouse: Contentful | 12 postings, 0 without a date (0%); median age 71 days; older than 45 days; newest posting 29 days before the run |
| G17 median listing age by board | greenhouse: Databricks | 697 postings, 0 without a date (0%); median age 96 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Datadog | 373 postings, 0 without a date (0%); median age 83 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Duolingo | 61 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | greenhouse: Figma | 152 postings, 0 without a date (0%); median age 66 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | greenhouse: Fivetran | 169 postings, 0 without a date (0%); median age 46 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | greenhouse: Flexport | 235 postings, 0 without a date (0%); median age 71 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Gemini | 5 postings, 0 without a date (0%); median age 161 days; older than 45 days; newest posting 22 days before the run |
| G17 median listing age by board | greenhouse: Grafana Labs | 92 postings, 0 without a date (0%); median age 49 days; older than 45 days; newest posting 8 days before the run |
| G17 median listing age by board | greenhouse: Intercom | 171 postings, 0 without a date (0%); median age 56 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Klaviyo | 111 postings, 0 without a date (0%); median age 70 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: LaunchDarkly | 29 postings, 0 without a date (0%); median age 67 days; older than 45 days; newest posting 8 days before the run |
| G17 median listing age by board | greenhouse: Mercury | 54 postings, 0 without a date (0%); median age 58.5 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | greenhouse: MongoDB | 436 postings, 0 without a date (0%); median age 48 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Monzo | 62 postings, 0 without a date (0%); median age 52 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | greenhouse: N26 | 16 postings, 0 without a date (0%); median age 74.5 days; older than 45 days; newest posting 14 days before the run |
| G17 median listing age by board | greenhouse: New Relic | 33 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Okta | 306 postings, 0 without a date (0%); median age 50 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: PagerDuty | 47 postings, 0 without a date (0%); median age 57 days; older than 45 days; newest posting 6 days before the run |
| G17 median listing age by board | greenhouse: PlanetScale | 6 postings, 0 without a date (0%); median age 66 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | greenhouse: Reddit | 167 postings, 0 without a date (0%); median age 49 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Ripple | 100 postings, 0 without a date (0%); median age 57 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Samsara | 314 postings, 0 without a date (0%); median age 64 days; older than 45 days; newest posting 5 days before the run |
| G17 median listing age by board | greenhouse: Scale AI | 151 postings, 0 without a date (0%); median age 127 days; older than 45 days; newest posting 3 days before the run |
| G17 median listing age by board | greenhouse: Stripe | 719 postings, 0 without a date (0%); median age 65 days; older than 45 days; newest posting 1 days before the run |
| G17 median listing age by board | greenhouse: Typeform | left out of this run's sources: nothing newly published since 2026-10-28, more than 30 days before the run (6 roles it still lists are not counted) |
| G17 median listing age by board | greenhouse: Vercel | 80 postings, 0 without a date (0%); median age 101 days; older than 45 days; newest posting 12 days before the run |
| G17 median listing age by board | greenhouse: Wise | 18 postings, 0 without a date (0%); median age 85.5 days; older than 45 days; newest posting 7 days before the run |
| G17 median listing age by board | lever: Felix Construction | 24 postings, 0 without a date (0%); median age 194.5 days; older than 45 days; newest posting 8 days before the run |
| G17 median listing age by board | lever: Pyka | 17 postings, 0 without a date (0%); median age 68 days; older than 45 days; newest posting 11 days before the run |
| G17 median listing age by board | lever: SonarSource | 110 postings, 0 without a date (0%); median age 85.5 days; older than 45 days; newest posting 6 days before the run |
