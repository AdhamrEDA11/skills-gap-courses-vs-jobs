# KPIs and success measures

> What makes this project good, the number that shows it, and the value from the last run.

<!-- toc -->
**Contents**

- [1. The measures, from the run of 2026-12-02](#1-the-measures-from-the-run-of-2026-12-02)
- [2. Success criteria, and whether they were met](#2-success-criteria-and-whether-they-were-met)
- [3. What is not a success measure, and why](#3-what-is-not-a-success-measure-and-why)
- [4. How to reproduce every number above](#4-how-to-reproduce-every-number-above)

<!-- /toc -->

## 1. The measures, from the run of 2026-12-02

| Measure | Definition | Last run | Where computed |
|---|---|---|---|
| Current postings | Postings after duplicates and expiry are removed | 10,826 | `v_job_current` |
| Staging postings | Postings loaded before those removals | 11,656 | `stg_job` |
| Duplicate rate | Duplicates divided by staging postings | 7.1% (830 of 11,656) | `stg_job.is_duplicate` |
| Job sources that returned data | Sources with at least one row | 5 of 5 | `pipeline_run` |
| Course sources that returned data | Catalogs with at least one row | 4 of 4 | `pipeline_run` |
| Requests made | HTTP requests across all sources | 668 | `pipeline_run.requests` |
| Raw records collected | Records returned before cleaning | 32,950 | `pipeline_run.records_raw` |
| Postings with at least one skill | Postings joined to the dictionary, divided by current postings | 95.3% (10,317 of 10,826) | `fact_job_skill` |
| Skills per posting | Mean distinct skills matched per posting | 8.03 | `fact_job_skill` |
| Job-skill links | Rows in the fact table | 82,832 | `fact_job_skill` |
| Course-skill links | Rows in the fact table | 7,637 | `fact_course_skill` |
| Dictionary size | Skills available to match | 181 (173 hard, 8 soft) | `dim_skill` |
| Family coverage | Postings with a family other than unclassified | 92.4% (7.57% unclassified, 820 of 10,826) | `mart_family_summary` |
| Salary coverage | Postings stating a minimum salary | 26.6% (2,882 of 10,826) | `v_job_current` |
| Posting window | Oldest to newest posting date in the run | 2026-11-02 to 2026-12-02 | `v_job_current` |
| Gap rows published | Family and skill pairs with a gap index | 2,143 | `mart_family_skill_gap` |
| Thin-coverage rows | Pairs where fewer than 5 courses mention the skill | 690 of 2,143 (32.2%) | `mart_family_skill_gap.thin_coverage` |
| Learning-path rows | Ranked courses across all families | 42 | `fact_family_path` |
| Gate pass rate | Gates passed divided by gates run | 100% (46 of 46) | `gate_results` |
| History blocks | One row per skill per day | 362 rows, 2 days, 181 skills | `data/history/skill_daily.csv` |

## 2. Success criteria, and whether they were met

| Criterion | Target | Actual in the last run | Met |
|---|---|---|---|
| Every published row carries a source name and URL | 100% | 0 rows without them (gate G8) | Yes |
| Every posting has a role family | 100% | 0 null families (gate G7) | Yes |
| Skill extraction reaches most postings | At least 50% of current postings | 95.3% (gate G6 threshold, per source) | Yes |
| Classification does not collapse | Unclassified below 25% | 7.57% | Yes |
| Shares are ratios of counted integers | No share outside 0 and 1 | 0 violations | Yes |
| Family counts reconcile | Family totals equal non-duplicate postings | 10,826 = 10,826 | Yes |
| No duplicate keys | 0 | 0 (gate G3) | Yes |
| A run stops on a failed check | 100% of gates enforced | 46 of 46 passed, and a failure raises | Yes |
| The history holds one block per day | 0 duplicates per day and skill | 0 | Yes |
| A full run finishes unattended | Inside the workflow limit | 15 to 30 minutes, daily run completes | Yes |

## 3. What is not a success measure, and why

| Tempting measure | Why it is not used |
|---|---|
| Number of postings collected | A source can return more rows by loosening a query without improving the answer; rows are a cost, not a result |
| Number of skills in the dictionary | A larger dictionary with weaker patterns lowers precision; the matched share and the negative tests are the real measures |
| Number of courses | The catalogs differ by an order of magnitude; the count says nothing about coverage |
| Number of documents | Documentation is judged by whether a reader can trace a number, which section 2 checks through the gates |
| Any single composite score | A weighted score would hide which side moved; the demand share, supply share and gap index are published separately so a reader can see which one changed |

## 4. How to reproduce every number above

```
python pipeline/run.py            # collect, clean, match, gate, marts, site
python tests/test_pipeline.py     # the seven checks
python pipeline/build_docs.py     # rebuild the PDFs from the markdown
```

The warehouse is rebuilt by every run, so each figure can be re-derived by querying `data/warehouse.db` after a run. `09_assumptions_limitations.md` states what each figure cannot support.
