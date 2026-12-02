# 3. Dashboard: 7 pages

Global filters (sync across pages): Source, Role family, Seniority, Region group (Remote worldwide / Europe / Other), Skill family, Date range of collection.
Global rule: every page shows a source credit line and the "mentions not depth" note.

## Page 1. Market Overview
- **Insight proved:** how big the two sides are and how they compare at a glance.
- **Visuals:** KPI cards (data jobs, active jobs, courses, data-related courses, distinct skills tracked, skills with zero course coverage); jobs by role family (bar); courses by provider (bar); jobs by source (donut); top 10 skills by demand (bar) next to top 10 by supply.
- **Measures:** `Data Jobs`, `Active Jobs`, `Data Courses`, `Skills Tracked`, `Uncovered Skills`.
- **Drill-through:** click a role family to Page 2, a provider to Page 3.

## Page 2. Skill Demand
- **Insight proved:** which skills employers ask for, and how that changes by role and seniority.
- **Visuals:** ranked bar of skills by demand share; heatmap matrix (skill x role family); stacked bar by seniority; skill-family treemap; co-occurrence table (skills mentioned together); salary range by skill where postings give a salary (with count of postings that have salary).
- **Measures:** `Demand Share`, `Demand Share by Role`, `Avg Salary Min/Max (USD-normalised)`, `Salary Coverage %`.
- **Filters:** Role, Seniority, Region group, Skill family.
- **Drill-through:** skill to Page 5.

## Page 3. Course Supply
- **Insight proved:** what free courses actually teach, at what level, and how current they are.
- **Visuals:** courses by skill family; level mix (intro / intermediate / advanced) by provider; duration distribution; course age by the year taught (not created_on, v1 found it is an import date); provider x skill-family matrix; table of courses with link.
- **Measures:** `Supply Share`, `Courses per Skill`, `Median Duration`, `Share Updated Last 3 Years`.
- **Drill-through:** course to its own detail tooltip; skill to Page 5.

## Page 4. Gap Analysis (the core page)
- **Insight proved:** which skills are under-served by free courses and which are oversupplied.
- **Visuals:** scatter (x = supply share, y = demand share, size = postings, colour = skill family) with a diagonal "balanced" line; ranked bar of Gap Index; diverging bar of rank difference; quadrant labels (High demand / low supply, and so on); table of top 15 gaps with postings count and course count.
- **Measures:** `Gap Index`, `Rank Gap`, `Gap Quadrant`, `Coverage by Level` (how many intro vs advanced courses exist for the skill).
- **Filters:** Role family, Level, Region group. Minimum postings threshold slider (parameter) so tiny samples do not rank.
- **Drill-through:** skill to Page 5.

## Page 5. Skill Detail (drill-through target)
- **Insight proved:** the full story for one chosen skill.
- **Visuals:** skill header cards (postings, courses, gap index, rank in demand and in supply); demand over time (line, collection days); roles asking for it; top co-occurring skills; list of free courses teaching it (provider, level, hours, link); sample job titles with source link.
- **Measures:** reuses Page 2 and 4 measures filtered to the selected skill, plus `Courses at Intro/Advanced Level`.
- **Back button** to the page you came from.

## Page 6. Role Learning Paths
- **Insight proved:** for a chosen role, how much of its demanded skill set is coverable with free courses, and in what order.
- **Visuals:** role selector; required-skill list (top N by demand for the role) with covered / not covered flag; coverage % card; recommended path table (courses chosen to cover the most uncovered skills first, with provider, hours, level); stacked bar of path hours by provider; "skills no free course covers" callout list.
- **Measures:** `Role Required Skills` (skills above a demand threshold), `Role Coverage %`, `Path Hours`, `Marginal Skills Covered` (greedy order computed in the pipeline and stored in `fact_role_path`).
- **Filters:** Role, Level cap, Provider include/exclude, Max hours.

## Page 7. Trends and Pipeline Health
- **Insight proved:** how the picture moves day to day, and whether the data can be trusted.
- **Visuals:** new postings per day by source; demand share of selected skills over time (line); weekly movers (needs 8+ days of data, shown as "collecting" until then); rows collected per source per run; quality-gate results table (pass/fail per gate per run); source freshness (hours since last successful pull); inactive-posting counts.
- **Measures:** `New Postings`, `Share Change vs 7d`, `Hours Since Last Pull`, `Gate Pass Rate`.
- **Drill-through:** a failed gate to the log row.

## Model (star schema)
Facts: `fact_job_posting`, `fact_course`, `fact_job_skill`, `fact_course_skill`, `fact_daily_snapshot`, `fact_role_path`, `fact_pipeline_run`.
Dimensions: `dim_skill`, `dim_source`, `dim_role_family`, `dim_date`, `dim_provider`, `dim_level`, `dim_region`.
Gap measures are computed in DAX over the bridge tables so every filter flows through; a materialised `mart_skill_gap` table is exported as a cross-check.
