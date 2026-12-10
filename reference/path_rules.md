# The coverage-path builder's rules, frozen before the replay

**State of this document (read this first).** The sections up to "The independent optimum" describe the **baseline**
rules, the ones that built the table up to and including the 10 December 2026 run: a step had to add **two** uncovered
target skills. That is no longer what the code does. Variant 1 below (a step adds **one**) is **committed** in
`notebooks/05_marts.ipynb` (commit cc7e553) and is what the next run applies, followed by a leave-one-out post-pass (see the
last section). The historical export `data/history/fact_family_path.csv` has **not** been regenerated: it still holds the
baseline 19-row table for 2026-12-10 until a run rebuilds it, and the structural check on path totals fails on that old
table by design. Variant 2 is a measurement only and is not in the code.

These are the rules `notebooks/05_marts.ipynb` cell 11 actually applies when it builds `fact_family_path`, written down
before any replay runs so the independent optimum is measured against the same rules rather than against a different
question. Nothing in the baseline sections is a proposal: each line was read from that cell as it stood before cc7e553.

**Which families.** `mart_family_summary` rows with `jobs_all_sources >= 30`, excluding `Other / unclassified`.

**Which skills count for a family.** The top 12 skills of `mart_family_skill_gap` for that family, ordered by
`demand_share` descending then `skill` ascending, where `is_soft_skill = 0`, `demand_share >= 0.08` and `jobs >= 5`.
That set is the family's *target*; coverage is measured against it and nothing else.

**Which skills a course brings.** `v_course_skill` rows with `is_soft_skill = 0`. A course may bring skills outside the
family's target; those are ignored for coverage but do not disqualify the course.

**What makes a course eligible.** Two conditions: its source is on the per-course publish switch
(`publish.PROVIDER_PUBLISH[source]` true, which today means `mit_ocw` and `mitx_online`), and it brings at least one
still-uncovered skill from the family's target. A course whose provider is off the switch is not a candidate at all.

**The objective.** Greedy, one step at a time: pick the eligible course with the largest number of still-uncovered target
skills; ties go to the shorter `duration_hours` (a null hour count sorts as 9999); any remaining tie goes to the first
course in sorted `course_key` order, which is what Python's `max(sorted(...), key=...)` returns. The objective is
therefore **coverage per step, not total coverage and not step count**. There is no lookahead and no backtracking.

**When it stops (baseline; superseded by Variant 1).** When the best eligible course brings fewer than two still-uncovered target skills, or when there is no
eligible course at all. So each step adds at least two new target skills, which bounds a path at `required / 2` steps.

**Maximum steps per family.** None is coded. The bound above is the only limit.

**Repeating a course.** Not forbidden. It cannot happen in practice, because a course's contribution to the target is
fixed, so once its skills are covered it can never bring two new ones again.

**Ordering, level, prerequisites, hours limits.** None are applied. `level`, `has_prerequisites` and `duration_hours` are
carried into the table and hours is used only as a tie-break; no rule reads level or prerequisites.

## The independent optimum, under exactly these rules

Maximise the number of target skills covered by a sequence of courses in which every step's course brings at least two
still-uncovered target skills, with no step limit beyond that; among solutions with the maximum coverage, take the fewest
steps. That is the strongest path these rules permit, so it is the right yardstick for "did the builder stop early".

A second, separate question the replay answers without changing the rules: at the point the builder stopped, was there
still an eligible course bringing at least one uncovered target skill? If yes for any family, the builder stopped with
work left on the table even though its own stop rule allowed it to.

## Variant 1: the stop rule relaxed to one new skill per step

**Committed in cc7e553**, and the rule the code applies now. The rules are unchanged except the stop rule: a step is taken when its course brings at least
**one** still-uncovered target skill, and the pick stays greedy (largest gain, ties by hours, then course key).

Result on run 2026-12-10: 83 rows instead of 19, target skills covered 109 of 162 instead of 45, and **0** eligible
courses left unused at the stop. Every family reaches the same coverage the exact search reaches under this rule, so the
greedy pick is not the constraint once the stop rule allows single-skill steps.

## Variant 2: the stop rule relaxed, and the greedy pick replaced by the exact search

Same rules, with the pick replaced by an exact search over covered-skill subsets: maximum coverage, then the fewest
steps. Result on run 2026-12-10: 81 rows, the same 109 of 162 covered, 0 eligible courses unused, and no step that can be
dropped without losing coverage, so no path is padded. Against variant 1 it saves two rows and shortens two families'
paths by a step; it does not cover anything variant 1 misses.

## What neither variant can reach

109 of the 162 target skills are covered and 53 are not, with no eligible course left at the stop. Those 53 are skills no
course on the publish switch teaches at all, so no rule change inside this builder reaches them: that is a gap in the
course pool, not in the path.

## Row counts and the row floor

The table grows from 19 rows to 83 (variant 1) or 81 (variant 2), against 40-42 before the course-pool change. The row
floor only blocks a table that falls **below** its own median, so an improvement cannot trip it; the floor will judge the
new series again once three positive post-change history dates exist (`judge()` counts dates with
`change_date < history_date < run_date`, so with consecutive complete runs from 11 December the first run it can judge
again is 15 December), exactly as it did for the 8 December change. Until then the structural checks, including the
path-totals check, are what stands behind the table.

## The frozen required-skill set, per family

Run 2026-12-10. This is the target each family is measured against: the top 12 skills of `mart_family_skill_gap` for
that family by `demand_share` descending then skill ascending, with `is_soft_skill = 0`, `demand_share >= 0.08`
and `jobs >= 5`. A step is only legitimate if the skill it uniquely contributes is in this set.

| family | required skills | count |
|---|---|---|
| Customer Support & Success | CRM, Account Management, Customer Support, Customer Success, Technical Support, Jira / Confluence, Project Management, Process Improvement, Recruiting, Generative AI, APIs, Excel | 12 |
| Data & AI | SQL, Statistics, Machine Learning, Recruiting, NLP, Generative AI, Python, ETL / ELT, AWS, APIs, Data Science, Artificial Intelligence | 12 |
| Design & Creative | Figma, Adobe Creative Suite, UX Research, UI Design, Wireframing / Prototyping, Branding, Accessibility, Editing / Proofreading, Product Management, Recruiting, Generative AI, HTML / CSS | 12 |
| Education | Project Management, Process Improvement, Learning & Development, Teaching, EdTech, Generative AI | 6 |
| Finance & Accounting | Accounting, Financial Modeling, Financial Reporting, Tax, ERP / Finance Systems, Risk / Investment, CPA / CFA, Process Improvement, Generative AI, Forecasting, Reporting, Excel | 12 |
| Hardware, Research & Engineering | SQL, Recruiting, NLP, Generative AI, Python, AWS, Azure, GCP, APIs, JavaScript, System Design, Monitoring / Observability | 12 |
| Healthcare | Customer Support, Financial Reporting, Project Management, Process Improvement, Supply Chain / Logistics, Administrative / Office, Recruiting, Clinical / Patient Care, Therapy / Counseling, Pharma / Biotech, Microsoft Office, Excel | 12 |
| Legal & Compliance | Negotiation / Closing, Financial Reporting, Risk / Investment, Fintech / Payments, Supply Chain / Logistics, Recruiting, Contract Law, Privacy / GDPR, Intellectual Property, Regulatory Compliance, Therapy / Counseling, Generative AI | 12 |
| Marketing & Content | SEO, SEM / Paid Ads, Content Marketing, Social Media, Email Marketing, Growth Marketing, Brand Strategy, Copywriting, Editing / Proofreading, CRM, Project Management, Generative AI | 12 |
| Operations & Logistics | Data Visualization, Customer Support, ERP / Finance Systems, Jira / Confluence, Project Management, Process Improvement, Supply Chain / Logistics, Operations Management, Administrative / Office, Recruiting, Generative AI, Excel | 12 |
| People & HR | ERP / Finance Systems, Jira / Confluence, Project Management, Process Improvement, Supply Chain / Logistics, Administrative / Office, Recruiting, HR Operations, Therapy / Counseling, Microsoft Office, Generative AI, Excel | 12 |
| Product & Project Management | Brand Strategy, Customer Success, Fintech / Payments, Product Management, Jira / Confluence, Project Management, Supply Chain / Logistics, Recruiting, Therapy / Counseling, Generative AI, APIs, Agile | 12 |
| Sales & Business Development | Brand Strategy, CRM, Lead Generation / Prospecting, Negotiation / Closing, Account Management, B2B / SaaS Sales, Sales Operations, Customer Success, Supply Chain / Logistics, Recruiting, Generative AI, Forecasting | 12 |
| Software Development | SQL, Python, Kubernetes, CI/CD, AWS, Java, APIs, JavaScript, System Design, Code Review, Monitoring / Observability, Site Reliability | 12 |

162 target skills across 14 families.

## Post-pass and the hours tie-break (added with the rename)

- **Hours tie-break is inert today.** `duration_hours` is empty for every published course (0 of 3,261), so every course
  sorts as 9999 and ties are decided by course key. It is not a working rule; it only starts to matter if a provider
  publishes hours.
- **Leave-one-out post-pass.** After the greedy build, any step whose removal leaves coverage unchanged is dropped, repeated
  until none can go. The greedy objective is untouched. On the committed inputs it removes nothing: the greedy path has no
  padding. Finance & Accounting (7 steps against 6) and Legal & Compliance (8 against 7) remain dominated by the exact search
  because the search finds a different path with the same coverage, not because the greedy path carries a redundant step.
- **Required skills are the demand threshold.** Every required skill is in its family's top 12 by demand share, at 8% or
  more and in at least 5 postings, so a one-skill step buys a core requirement, not a long-tail skill.

## What the structural check proves (mart_floor, "every family's path matches the rules, row by row")

From the run's own committed inputs it recomputes, per family, the target set and the eligible published pool, then checks
every row: the course is eligible, it adds at least one still-uncovered target skill, `new_skills` is exactly that set,
`covered_after` and `required` are what the rows add up to; the family's final covered set equals what the rules reach,
the step count is not below what the rules produce, and no family the rules do not cover has rows. A family the rules give
no path to may legitimately have none. It does not prove the builder's pick is the best path (that is the replay's job),
and it fails on a table that predates a rule change, which is intended.
