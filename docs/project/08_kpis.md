# KPIs and success measures

> What makes this project good, the measure that shows it, and where each measure is computed. Values change with every daily run, so they are read from the warehouse and the site, not written here.

<!-- toc -->
**Contents**

- [The measures](#the-measures)
- [Success criteria, and whether they are met](#success-criteria-and-whether-they-are-met)
- [What is not a success measure, and why](#what-is-not-a-success-measure-and-why)
- [How to reproduce every number above](#how-to-reproduce-every-number-above)

<!-- /toc -->

## The measures

| Measure | Definition | Where computed |
|---|---|---|
| Current postings | Postings after duplicates and expiry are removed | `v_job_current` |
| Staging postings | Postings loaded before those removals | `stg_job` |
| Duplicate rate | Duplicates divided by staging postings; a small minority | `stg_job.is_duplicate` |
| Requests made | HTTP requests across all sources, kept low by the polite rate | `pipeline_run.requests` |
| Raw records collected | Records returned before cleaning | `pipeline_run.records_raw` |
| Postings with at least one skill | Postings joined to the dictionary, divided by current postings; nearly all | `fact_job_skill` |
| Skills per posting | Mean distinct skills matched per posting | `fact_job_skill` |
| Job-skill and course-skill links | Rows in the two fact tables | `fact_job_skill`, `fact_course_skill` |
| Dictionary size | Skills available to match, hard and soft | `dim_skill` |
| Family coverage | Postings with a family other than unclassified; the large majority | `mart_family_summary` |
| Salary coverage | Postings stating a minimum salary; a minority | `v_job_current` |
| Posting window | Oldest to newest posting date in the run | `v_job_current` |
| Gap rows published | Family and skill pairs with a gap index | `mart_family_skill_gap` |
| Thin-coverage rows | Pairs where few courses mention the skill; a minority of pairs | `mart_family_skill_gap.thin_coverage` |
| Learning-path rows | Ranked courses across all families | `fact_family_path` |
| Gate pass rate | Gates passed divided by gates run; always all of them, or the run stops | `gate_results` |
| Placed share | Current postings placed in exactly one country, divided by current postings; the rest are shown as not placed | `mart_country_reach`, `mart_country_summary` |
| Model checks passed | Checks passed divided by checks run in the final verification; always all of them, or the run stops | `data/exports/model_verification.csv` |
| History blocks | One row per skill per day, growing by one block each run | `data/history/skill_daily.csv` |

## Success criteria, and whether they are met

| Criterion | Target | Met |
|---|---|---|
| Every published row carries a source name and URL | None without them (gate G8) | Yes |
| Every posting has a role family | None without one (gate G7) | Yes |
| Skill extraction reaches most postings | Most current postings, per source (gate G6) | Yes |
| Classification does not collapse | Unclassified below a quarter | Yes |
| Shares are ratios of counted integers | Every share between zero and one | Yes |
| Family counts reconcile | Family totals equal non-duplicate postings | Yes |
| No duplicate keys | None (gate G3 per source, gate G12 for `dedup_key`, model checks for every table) | Yes |
| A run stops on a failed check | Every gate enforced, and a failure raises | Yes |
| The history holds one block per day | No duplicate per day and skill | Yes |
| Country figures reconcile | Placed postings plus not-placed postings equal current postings; the listed-countries count is never added to a total (model checks) | Yes |
| The whole model is consistent | Keys unique, every reference resolves, the bridge and the marts agree with the staging table (model checks) | Yes |
| A full run finishes unattended | Inside the workflow limit | Yes |


## What is not a success measure, and why

| Tempting measure | Why it is not used |
|---|---|
| Number of postings collected | A source can return more rows by loosening a query without improving the answer; rows are a cost, not a result |
| Number of skills in the dictionary | A larger dictionary with weaker patterns lowers precision; the matched share and the negative tests are the real measures |
| Number of courses | The catalogs differ by an order of magnitude; the count says nothing about coverage |
| What the documents state | Documentation is judged by whether a reader can trace a figure, which the gates check by making every published figure reproducible |
| Any single composite score | A weighted score would hide which side moved; the demand share, supply share and gap index are published separately so a reader can see which one changed |

## How to reproduce every number above

```
python pipeline/ops/run.py            # collect, clean, match, gate, marts, site
python tests/test_pipeline.py     # the tests (provenance, gates, country resolution, the bridge, model verification)
python pipeline/docs/build_docs.py     # rebuild the PDFs from the markdown
```

The warehouse is rebuilt by every run, so each figure can be re-derived by querying the SQL Server warehouse during a run. `09_assumptions_limitations.md` states what each figure cannot support.
