# 3. Dashboard: 7 pages

Same 7 pages in the static site (`site/p1.html` to `p7.html`) and in the Power BI guide. Global filters: Source, Role family, Skill family, Soft skills (show/hide), Posting date range. Every page shows source credit links and the "mentions, not depth" note.

## Page 1. Market overview
Insight: size of both sides and honest limits. Visuals: KPI cards (current postings, courses, skills, families, skills with 0 courses); postings by source; courses by provider; limits box (sample, geography, blocked catalogs). Measures: `Jobs`, `Courses`, `Skills Tracked`, `Uncovered Skills`.

## Page 2. Role families
Insight: which families hire the most. Visuals: bar of unfiltered-feed postings per family; table with share (all unfiltered feeds, Himalayas feed only) and top 5 skills. Source: `mart_family_summary`, `mart_family_skill_gap`. Measures: `Family Jobs`, `Family Share`.

## Page 3. Skill demand and pay
Insight: most-asked skills overall and per family; salary where stated. Visuals: ranked bar of demand share (soft skills hidden by default); family x skill matrix; salary table with n (cells with n < 10 suppressed; USD only, no conversion). Measures: `Demand Share`, `Salary Coverage %`, `Avg Min Salary USD`.

## Page 4. Course supply
Insight: what free courses teach. Visuals: courses by provider and skill family; level and hours; oversupplied skills; link table. Measures: `Supply Share`, `Courses per Skill`.

## Page 5. Gap analysis
Insight: under-served and oversupplied skills. Visuals: scatter (supply vs demand), ranked gap index, over-supplied table, per-family gap tables with thin-coverage flag. Minimum 30 postings to rank. Measures: `Gap Index`, `Gap Quadrant`, `Uncovered Skills`.

## Page 6. Learning paths per family
Insight: for each family, which free courses cover the most required skills. Visuals: path table (step, course, provider, hours, skills added, link); coverage card (n of top 12 required skills covered); list of required skills no collected course adds. Source: `fact_family_path`. Measures: `Path Coverage %`, `Path Hours`.

## Page 7. Trends and pipeline health
Insight: movement by posting date and trust in the data. Visuals: postings by posting date and source; skill share history (`data/history/skill_daily.csv`, one row per run); rows per source per run; gate results; freshness. Measures: `Postings by Date`, `Gate Pass Rate`, `Hours Since Last Pull`.

## Model
Facts: `fact_job_skill`, `fact_course_skill`, `fact_daily_snapshot`, `fact_family_path`. Dimensions: `dim_skill`, `dim_source`. Staging: `stg_job`, `stg_course`. Marts: `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`. Operations: `gate_results`, `pipeline_run`. Full description: `docs/model.md`.
