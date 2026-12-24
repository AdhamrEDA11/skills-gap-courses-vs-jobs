# Target question

> What jobs across the whole market ask for, how well free online courses cover it, and where the gap is, per role family.

<!-- toc -->
**Contents**

- [The question](#the-question)
- [Who uses the answer](#who-uses-the-answer)
- [Sub-questions and where they are answered](#sub-questions-and-where-they-are-answered)
- [Definitions](#definitions)
- [Honest limits](#honest-limits)

<!-- /toc -->

## The question

**What do jobs across the market ask for, how well do free online courses cover it, and where is the gap for each role family?**

The data is one slice of the market, not all of it. Every posting is put into one of fourteen named role families (software, data and AI, sales, marketing, finance, operations, design, people and HR, support, healthcare, education, legal, hardware and engineering, product), or into Other / unclassified when no rule matches, so the pages compare families instead of describing one field.

<img src="assets/target-question.svg" alt="The question splits into demand from job APIs and employer career boards and supply from the course catalogs, joined on one skill dictionary, reduced to a gap index, and shown on pages 2 to 8">

<p class="cap">How the question becomes an answer: two sides measured with the same dictionary, one gap index, and the pages that show it.</p>

Two sides are joined on one skill dictionary:

| Side | Source | What is measured |
|---|---|---|
| Demand | Public job APIs | Each posting is classified into a role family and scanned for skills. |
| Supply | Free course catalogs | Each course is scanned for the same skills. |
| Gap | Demand against supply | Demand share against supply share, per skill and per role family. |

## Who uses the answer

A learner choosing what to study next (Adham is the first user), and anyone judging whether free courses prepare people for the current market.

## Sub-questions and where they are answered

| # | Question | Dashboard page | Data |
|---|---|---|---|
| Which role families hire the most? Hiring volume is read only from unfiltered feeds, so the queries we chose cannot inflate a family. | Market overview, Role families | `mart_family_summary` |
| Which skills does each family ask for, and what do they pay where a salary is stated? Salary shows n; cells below a small posting threshold are suppressed. | Role families, Skill demand and pay | `mart_family_skill_gap`, `stg_job` |
| Which skills have many free courses, and which have few or none? | Course supply | `mart_skill_gap` |
| Where is the biggest gap overall and inside each family? | Gap analysis | `mart_skill_gap`, `mart_family_skill_gap` |
| For each family, which courses cover the most required skills with the fewest courses? | Coverage paths | `fact_family_path` |
| How do volumes and shares move by posting date, and is the pipeline healthy? | Trends and pipeline health | `fact_daily_snapshot`, `gate_results`, `pipeline_run` |
| Which countries do postings name, how many postings are placed in one country and how many are not placed? | Countries | `mart_country_summary`, `mart_country_coverage`, `mart_country_reach`, `dim_country` |

## Definitions

| Term | Meaning |
|---|---|
| Role family | Assigned by the rules in `reference/role_families.csv`: the source's own category label first, then title patterns in English and German. No match gives "Other / unclassified" (a small share, shown on the pages). |
| Skill | An entry in `reference/skill_dictionary.csv` A curated base (the data skills of the first version plus market skills for every family) plus terms mined from posting text. Each mined term was reviewed; the decision is in `reference/mined_skill_review.csv`. Soft skills are flagged (`is_soft_skill`) and can be hidden. |
| Demand share | Postings mentioning the skill divided by current postings (duplicates removed; the same role in two countries is two postings). |
| Placed posting | A posting whose location text means exactly one country. Postings that name several countries, only a region or only remote are not placed and stay in the total. |
| Supply share | Courses mentioning the skill divided by courses. |
| Gap index | Demand share divided by the larger of supply share and a small floor. Above one means under-served. |
| Trend date | The posting date, not the collection date. |

## Honest limits

These limits are also stated on the site pages.

| Limit | Effect on the reading |
|---|---|
| Job boards are remote-first and Arbeitnow is Germany and Europe heavy; employer boards cover a curated list of companies, mostly technology. | Results describe these postings, not every job in the world. |
| The unfiltered Himalayas feed is a large sample of the feed. | Family shares come from the sample. |
| Remotive's free API returns a small free feed and allows a few calls a day. | Remotive adds little volume. |
| Collectable course catalogs are technical-heavy. | Few sales, HR or legal courses exist in them, so "thin coverage" in those families partly reflects the catalogs. |
| Skill matching is dictionary based. | It counts mentions, not depth. |
| Some catalogs are blocked or unusable. | They are listed in the source register and not worked around. |
