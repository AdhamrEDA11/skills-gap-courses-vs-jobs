# Dashboard pages

> The dashboard pages: the question each answers, its visuals, the data behind it and the measures.

<!-- toc -->
**Contents**

- [The page set](#the-page-set)
- [Overview](#overview)
- [Role families](#role-families)
- [Skills & pay](#skills--pay)
- [Course supply](#course-supply)
- [Skill gaps](#skill-gaps)
- [Paths](#paths)
- [Trends](#trends)
- [Geography](#geography)
- [Model behind the pages](#model-behind-the-pages)

<!-- /toc -->

## The page set

The dashboard is one interactive page, `site/Dashboard/Skills-Gap-Interactive.html`, opened from the project page `site/index.html`, with one view per question. `site/sources.html` is the sources page. Each view carries its own controls: a source or catalog filter, and a date control that moves through the stored days. Clicking a bar or a point in a chart filters the view it sits in. Every view shows a red notice when a source failed to answer in the latest run, carries the source credit links, and states that the skill counts are mentions, not depth. The Power BI report Adham builds carries the same views as report pages.

| Page | Question answered | Main data |
|---|---|---|
| Overview | How big are the two sides, and what are the limits? | `stg_job`, `stg_course`, `dim_source` |
| Role families | Which families hire the most? | `mart_family_summary`, `mart_family_skill_gap` |
| Skills & pay | Which skills are asked for most, and what is paid? | `mart_skill_gap`, `stg_job` |
| Course supply | What do free courses teach? | `stg_course`, `fact_course_skill` |
| Skill gaps | Which skills are under-served or oversupplied? | `mart_skill_gap`, `mart_family_skill_gap` |
| Paths | Which publishable courses cover the most required skills? | `fact_family_path` |
| Trends | How does the picture move, and can the data be trusted? | `skill_daily.csv`, `gate_results`, `pipeline_run` |
| Geography | Where are the postings placed, how much of the total is not placed, and which skills lead in the larger countries? | `dim_country`, `mart_country_reach`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_source_region`, `job_country` |
| Model | The tables and relationships the report reads, as a model view | the published model and the Date table |

<img src="../docs/assets/page-wireframes.svg" alt="Wireframes of the dashboard pages, showing the layout of each: KPI cards, bars, tables, a scatter plot, path cards, a trend line and a world map">

<p class="cap">The pages as wireframes: the layout of each one, not the live numbers. The sections that follow give the visuals and measures of each page.</p>

## Overview

- **Insight:** size of both sides and the honest limits.
- **Visuals:** KPI cards (current postings, courses, skills, families, skills with no course); postings by source; courses by provider; a limits box (sample, geography, blocked catalogs).
- **Measures:** `Jobs`, `Courses`, `Skills Tracked`, `Uncovered Skills`.

## Role families

- **Insight:** which families hire the most, read only from unfiltered feeds.
- **Visuals:** bar of unfiltered-feed postings per family; table with share (all unfiltered sources, Himalayas feed only) and the top five skills of each family; family mix inside each source, which shows each source's own bias.
- **Measures:** `Family Jobs`, `Family Share`.

## Skills & pay

- **Insight:** the most-asked skills overall and per family, and pay where a salary is stated.
- **Visuals:** ranked bar of demand share (soft skills hidden by default); family by skill matrix; salary table with n. Only USD is shown, with no conversion, and cells below a small posting threshold are suppressed.
- **Measures:** `Demand Share`, `Salary Coverage %`, `Avg Min Salary USD`.

## Course supply

- **Insight:** what free courses teach, by provider and skill family.
- **Visuals:** courses by provider and skill family; level and listed hours; oversupplied skills; link table to the courses.
- **Measures:** `Supply Share`, `Skill Course Count`.

## Skill gaps

- **Insight:** which skills are under-served by free courses and which are oversupplied.
- **Visuals:** scatter of supply share against demand share; ranked gap index; oversupplied table; per-family tables with a thin-coverage flag. A skill needs enough postings behind it to be ranked.
- **Measures:** `Gap Index`, `Gap Quadrant`, `Uncovered Skills`, `Thin Coverage Skills`.

## Paths

- **Insight:** for each family, how much of its required skill set the publishable courses can cover. A coverage path under a restricted publishable-course pool, not a recommended curriculum: the order is greedy marginal gain, not prerequisites; effort is not totalled because no course states hours; the pool is limited by licence to courses whose rows may be published; a one-skill step buys a skill from the family's demand-threshold set, so it is a core requirement.
- **Visuals:** path table (step, course, provider, hours, skills added, link); coverage card (covered of the required skills); the required skills no course in the eligible published pool adds.
- **Measures:** `Path Coverage %`, `Path Hours`.

## Trends

- **Insight:** how the picture moves by posting date, and whether the data can be trusted.
- **Visuals:** postings by posting date and source; skill share history from `data/history/skill_daily.csv`; rows per source per run; gate results; freshness. Weeks with too few postings are hidden.
- **Measures:** `Postings by Date`, `Gate Pass Rate`, `Days Since Last Pull`.

## Geography

- **Insight:** where current postings can be placed, how much of the total cannot be placed in exactly one country and why, and which skills lead in the larger countries.
- **Visuals:** KPI cards; a world map and an enlarged Europe map coloured by placed postings; a ranked bar chart of countries; a table that adds the placed postings by continent to the postings not placed and arrives at the current postings after dedup; the reasons postings are not placed; the placed share per source, with a column saying whether the source was pulled in the latest run; a table of postings that list several countries; per-country skill gap tables for countries with enough postings.
- **Rules:** a posting is placed only when its location text names exactly one country, or a city or region that belongs to exactly one country. Region phrases, country lists and remote-only postings are never guessed. For remote boards the country is where the posting says it can be filled, not where the work is done. The listed-countries column counts a multi-country posting once per country it names, so it is a count of country rows and is never added to the placed postings or to any total. Country codes are kept as text, so Namibia's code `NA` is not read as a missing value. Countries with very few postings are suppressed in the skill tables, and the world map shows every country with its own count.
- **Data:** `dim_country`, `job_country` (the bridge from a posting to each country it is placed in or lists), `mart_country_reach`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_source_region`. Map outlines are `reference/world_countries.json` (Natural Earth, public domain).
- **Measures:** none; the page is computed by notebook 06 and published as aggregates.

## Model behind the pages

| Layer | Tables |
|---|---|
| Facts | `fact_job_skill`, `fact_course_skill`, `fact_daily_snapshot`, `fact_family_path`, `job_country` (bridge) |
| Dimensions | `dim_skill`, `dim_source`, `dim_country` |
| Staging | `stg_job`, `stg_course` |
| Marts | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `mart_country_summary`, `mart_country_skill_gap`, `mart_country_coverage`, `mart_country_reach`, `mart_job_mix`, `mart_source_region`, `mart_source_family`, `mart_source_family_skill`, `mart_source_country` |
| Operations | `gate_results`, `pipeline_run` |

The full description is in the data model document. Power BI measures are in `dashboard/measures-model.dax`; they are written against the exported CSV columns and were not run in Power BI Desktop.
