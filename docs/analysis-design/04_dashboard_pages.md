# Dashboard pages

> The eight dashboard pages: the question each answers, its visuals, the data behind it and the measures.

<!-- toc -->
**Contents**

- [1. Overview](#1-overview)
- [2. Page 1: Market overview](#2-page-1-market-overview)
- [3. Page 2: Role families](#3-page-2-role-families)
- [4. Page 3: Skill demand and pay](#4-page-3-skill-demand-and-pay)
- [5. Page 4: Course supply](#5-page-4-course-supply)
- [6. Page 5: Gap analysis](#6-page-5-gap-analysis)
- [7. Page 6: Coverage paths per role family](#7-page-6-coverage-paths-per-role-family)
- [8. Page 7: Trends and pipeline health](#8-page-7-trends-and-pipeline-health)
- [9. Page 8: Countries](#9-page-8-countries)
- [10. Model behind the pages](#10-model-behind-the-pages)

<!-- /toc -->

## 1. Overview

The static site has eight pages (`site/p1.html` to `p8.html`). The Power BI build guide describes the first seven; page 8 is not part of that guide. Every site page also shows a red notice when a source failed to answer in the latest run. Global filters: source, role family, skill family, soft skills (show or hide) and posting date range. Every page shows source credit links and the note that the skill counts are mentions, not depth.

| Page | Title | Question answered | Main data |
|---|---|---|---|
| 1 | Market overview | How big are the two sides, and what are the limits? | `stg_job`, `stg_course`, `dim_source` |
| 2 | Role families | Which families hire the most? | `mart_family_summary`, `mart_family_skill_gap` |
| 3 | Skill demand and pay | Which skills are asked for most, and what is paid? | `mart_skill_gap`, `stg_job` |
| 4 | Course supply | What do free courses teach? | `stg_course`, `fact_course_skill` |
| 5 | Gap analysis | Which skills are under-served or oversupplied? | `mart_skill_gap`, `mart_family_skill_gap` |
| 6 | Coverage paths per role family | Which publishable courses cover the most required skills? | `fact_family_path` |
| 7 | Trends and pipeline health | How does the picture move, and can the data be trusted? | `skill_daily.csv`, `gate_results`, `pipeline_run` |
| 8 | Countries | Where are the postings placed, how much of the total is not placed, and which skills lead in the larger countries? | `dim_country`, `mart_country_reach`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_source_region`, `job_country` |

<img src="assets/page-wireframes.svg" alt="Wireframes of the eight dashboard pages, showing the layout of each: KPI cards, bars, tables, a scatter plot, path cards, a trend line and a world map">

<p class="cap">The eight pages as wireframes: the layout of each page, not the live numbers. Sections 2 to 9 give the visuals and measures of each one.</p>

## 2. Page 1: Market overview

- **Insight:** size of both sides and the honest limits.
- **Visuals:** KPI cards (current postings, courses, skills, families, skills with no course); postings by source; courses by provider; a limits box (sample, geography, blocked catalogs).
- **Measures:** `Jobs`, `Courses`, `Skills Tracked`, `Uncovered Skills`.

## 3. Page 2: Role families

- **Insight:** which families hire the most, read only from unfiltered feeds.
- **Visuals:** bar of unfiltered-feed postings per family; table with share (all unfiltered sources, Himalayas feed only) and the top five skills of each family; family mix inside each source, which shows each source's own bias.
- **Measures:** `Family Jobs`, `Family Share`.

## 4. Page 3: Skill demand and pay

- **Insight:** the most-asked skills overall and per family, and pay where a salary is stated.
- **Visuals:** ranked bar of demand share (soft skills hidden by default); family by skill matrix; salary table with n. Only USD is shown, with no conversion, and cells under 10 postings are suppressed.
- **Measures:** `Demand Share`, `Salary Coverage %`, `Avg Min Salary USD`.

## 5. Page 4: Course supply

- **Insight:** what free courses teach, by provider and skill family.
- **Visuals:** courses by provider and skill family; level and listed hours; oversupplied skills; link table to the courses.
- **Measures:** `Supply Share`, `Skill Course Count`.

## 6. Page 5: Gap analysis

- **Insight:** which skills are under-served by free courses and which are oversupplied.
- **Visuals:** scatter of supply share against demand share; ranked gap index; oversupplied table; per-family tables with a thin-coverage flag. A skill needs at least 30 postings to be ranked.
- **Measures:** `Gap Index`, `Gap Quadrant`, `Uncovered Skills`, `Thin Coverage Skills`.

## 7. Page 6: Coverage paths per role family

- **Insight:** for each family, how much of its required skill set the publishable courses can cover. A coverage path under a restricted publishable-course pool, not a recommended curriculum: the order is greedy marginal gain, not prerequisites; effort is not totalled because no course states hours; the pool is limited by licence to courses whose rows may be published; a one-skill step buys a skill from the family's demand-threshold set, so it is a core requirement.
- **Visuals:** path table (step, course, provider, hours, skills added, link); coverage card (covered of the top 12 required skills); the required skills no course in the eligible published pool adds.
- **Measures:** `Path Coverage %`, `Path Hours`.

## 8. Page 7: Trends and pipeline health

- **Insight:** how the picture moves by posting date, and whether the data can be trusted.
- **Visuals:** postings by posting date and source; skill share history from `data/history/skill_daily.csv`; rows per source per run; gate results; freshness. Weeks with too few postings are hidden.
- **Measures:** `Postings by Date`, `Gate Pass Rate`, `Days Since Last Pull`.

## 9. Page 8: Countries

- **Insight:** where current postings can be placed, how much of the total cannot be placed in exactly one country and why, and which skills lead in the larger countries.
- **Visuals:** KPI cards; a world map and an enlarged Europe map coloured by placed postings; a ranked bar chart of countries; a table that adds the placed postings by continent to the postings not placed and arrives at the current postings after dedup; the reasons postings are not placed; the placed share per source, with a column saying whether the source was pulled in the latest run; a table of postings that list several countries; per-country skill gap tables for countries with enough postings.
- **Rules:** a posting is placed only when its location text names exactly one country, or a city or region that belongs to exactly one country. Region phrases, country lists and remote-only postings are never guessed. For remote boards the country is where the posting says it can be filled, not where the work is done. The listed-countries column counts a multi-country posting once per country it names, so it is a count of country rows and is never added to the placed postings or to any total. Country codes are kept as text, so Namibia's code `NA` is not read as a missing value. Countries with fewer than 10 postings are suppressed in the skill tables, and the world map shows every country with its own count.
- **Data:** `dim_country`, `job_country` (the bridge from a posting to each country it is placed in or lists), `mart_country_reach`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_source_region`. Map outlines are `reference/world_countries.json` (Natural Earth, public domain).
- **Measures:** none in the Power BI guide; the page is computed by notebook 06.

## 10. Model behind the pages

| Layer | Tables |
|---|---|
| Facts | `fact_job_skill`, `fact_course_skill`, `fact_daily_snapshot`, `fact_family_path`, `job_country` (bridge) |
| Dimensions | `dim_skill`, `dim_source`, `dim_country` |
| Staging | `stg_job`, `stg_course` |
| Marts | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_source_region` |
| Operations | `gate_results`, `pipeline_run` |

The full description is in document 6, the data model. Power BI measures are in `dashboard/measures.dax`; they are written against the exported CSV columns and were not run in Power BI Desktop.
