# Power BI dashboard

> How to rebuild the seven-page report in Power BI Desktop: the question each page answers, every visual with the exact field in each well, the measures in DAX, the filters and slicers, and the layout of each page.

<!-- toc -->
**Contents**

- [1. Before you start](#1-before-you-start)
- [2. Page 1: Market overview](#2-page-1-market-overview)
- [3. Page 2: Role families](#3-page-2-role-families)
- [4. Page 3: Skill demand and pay](#4-page-3-skill-demand-and-pay)
- [5. Page 4: Course supply](#5-page-4-course-supply)
- [6. Page 5: Gap analysis](#6-page-5-gap-analysis)
- [7. Page 6: Learning paths per family](#7-page-6-learning-paths-per-family)
- [8. Page 7: Trends and pipeline health](#8-page-7-trends-and-pipeline-health)
- [9. Model reference](#9-model-reference)
- [10. Rebuild checklist](#10-rebuild-checklist)

<!-- /toc -->

## 1. Before you start

Power BI Desktop was not available while this project was built, so none of this was executed in it. The DAX is written against the column names of `data/exports/*.csv` and the relationships below; it has been checked against the warehouse with the equivalent SQL, not run in the product. Treat this document as the build order, and expect to fix small things on the first pass.

### 1.1 Load the tables

Get Data > Text/CSV, one query per file, then Close & Apply. Name each query after the file without the extension.

| File, and the query name to give it | Rows in the last run | Note |
|---|---|---|
| `dim_skill.csv` as `dim_skill` | {{rows:dim_skill|181}} | One row per skill, with family and the soft-skill flag |
| `dim_source.csv` as `dim_source` | {{rows:dim_source|9}} | Source name, URL and licence terms |
| `stg_course.csv` as `stg_course` | {{rows:stg_course|7,997}} | Free courses, one row per course |
| `mart_skill_gap.csv` as `mart_skill_gap` | {{rows:mart_skill_gap|181}} | Demand and supply per skill with the gap index |
| `mart_family_summary.csv` as `mart_family_summary` | {{rows:mart_family_summary|15}} | Postings per role family |
| `mart_family_skill_gap.csv` as `mart_family_skill_gap` | {{rows:mart_family_skill_gap|2,117}} | Family by skill pairs with the thin-coverage flag |
| `fact_family_path.csv` as `fact_family_path` | varies | Ordered learning path steps per family |
| `fact_course_skill.csv` as `fact_course_skill` | varies | Course to skill bridge |
| `gate_results.csv` as `gate_results` | {{rows:gate_results|46}} | One row per quality gate, latest run |
| `pipeline_run.csv` as `pipeline_run` | {{rows:pipeline_run|9}} | Requests and rows per source per run |
| `data/history/skill_daily.csv` as `skill_daily` | varies | One row per skill per run date |
| `stg_job.csv` and `fact_job_skill.csv` | 9,796 and more | Job-level, not published: run `pipeline/run.py` locally to create them |

The counts in that column are read from `data/exports` when this PDF is built, so they follow the last run; where a file is not published the count stays as written.

Two files carry posting text and are excluded from the repository by the job APIs' terms. Without them pages 1, 2, 3 and 7 lose their posting-level visuals; everything that reads a mart still builds.

### 1.2 Set the column types

| Column | Type | Why |
|---|---|---|
| `stg_job[posted_at]`, `stg_course[last_modified]` | Date/Time | Needed on time axes |
| `stg_job[job_key]`, `stg_course[course_key]`, `dim_skill[skill_id]` | Text | Keys join as text, not numbers |
| `stg_job[is_duplicate]`, `stg_job[is_active]`, `stg_job[in_unfiltered_feed]`, `dim_skill[is_soft_skill]`, `mart_family_skill_gap[thin_coverage]`, `gate_results[passed]` | Whole number | Used as 0/1 filters |
| `stg_job[salary_min]`, `stg_job[salary_max]` | Decimal number | Pay, never converted |
| `dim_source[source_url]`, `stg_job[source_url]`, `stg_course[source_url]`, `fact_family_path[source_url]` | Web URL (Data category) | Makes the link clickable in a table |

### 1.3 Relationships

All single direction, dimension to fact, so filters flow from the dimension into the bridge tables and never back.

| From | To | Cardinality | Cross filter |
|---|---|---|---|
| `dim_skill[skill_id]` | `fact_job_skill[skill_id]` | One to many | Single |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single |
| `stg_job[job_key]` | `fact_job_skill[job_key]` | One to many | Single |
| `stg_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single |
| `dim_source[source]` | `stg_job[source]` | One to many | Single |
| `dim_source[source]` | `stg_course[source]` | One to many | Single |

`mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap`, `fact_family_path`, `gate_results`, `pipeline_run` and `skill_daily` are stand-alone: they are already aggregated per skill, family or run and are filtered by slicers on their own columns. Do not relate them to the detail tables, or the numbers double.

### 1.4 Slicers shared by every page

Put these four on a hidden sync page, then Sync slicers across all seven pages with the eye icon set to show.

| Slicer | Field | Default | Note |
|---|---|---|---|
| Source | `dim_source[source_name]` | All | Nine sources, five job APIs and four catalogs |
| Role family | `mart_family_summary[role_family]` | All | Fifteen families including unclassified |
| Skill family | `dim_skill[family]` | All | The skill's own grouping, not the role family |
| Soft skills | `dim_skill[is_soft_skill]` | 0, hidden | Soft skills are shown only when the reader asks |
| Posting dates | `stg_job[posted_at]` | Last 90 days | Trends read posting dates, never collection dates |

### 1.5 Furniture every page carries

A table visual with `dim_source[source_name]` and `dim_source[source_url]` in the bottom strip, and one line of text: skill counts are mentions, not depth, and no salary is converted between currencies.

## 2. Page 1: Market overview

### The question

How big are the two sides of the comparison, and what are the limits of the sample? A reader who looks at one page only should leave with the size of the market, the size of the catalogue, and the honest caveats.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Current postings | Card | | `[Jobs]` | Counts non-duplicate postings only |
| 2 | Free courses | Card | | `[Courses]` | |
| 3 | Skills tracked | Card | | `[Skills Tracked]` | 181 in the last run |
| 4 | Role families | Card | | `COUNTROWS(mart_family_summary)` | |
| 5 | Skills with no course | Card | | `[Uncovered Skills]` | Skills asked for 30 times or more and taught by nothing collected |
| 6 | Postings by source | Clustered bar | `dim_source[source_name]` | `[Jobs]` | Sort by value, descending |
| 7 | Courses by provider | Clustered bar | `stg_course[provider]` | `[Courses]` | Top 10 by value |
| 8 | Limits of the sample | Text box | | | The five limits with their measured size |
| 9 | Source credit | Table | `dim_source[source_name]`, `dim_source[source_url]` | | One row per source |

### Measures

```
Jobs = CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate]=0)
Courses = COUNTROWS(stg_course)
Skills Tracked = DISTINCTCOUNT(dim_skill[skill])
Uncovered Skills = COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count]>=30 && [Skill Course Count]=0))
```

`Uncovered Skills` reads the two skill counts, so it needs the bridge tables loaded. On a machine without `fact_job_skill`, the card shows blank: replace it with a text box naming the count from the last published run rather than guessing.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `stg_job[is_active]` | 1 | Page |
| Page filter | `stg_job[is_duplicate]` | 0 | Page |
| Visual filter | `stg_course[is_free]` | 1 | Visuals 2 and 7 |
| Slicer | `dim_source[source_name]` | All | Synced, all pages |

### Layout

<img src="assets/powerbi/p1.svg" alt="Wireframe of page 1: five KPI cards across the top, two bar charts below them, a limits text box and a source credit table">

<p class="cap">Page 1 layout. The five cards are the only large numbers on the page; the two bars sit side by side so the reader compares the two sides before reading any caveat.</p>

## 3. Page 2: Role families

### The question

Which role families hire the most, and how much does each job board's own bias move that ranking? Hiring volume is read only from the unfiltered feed, because a family-targeted query returns whatever the query asked for.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Postings per family | Clustered bar | `mart_family_summary[role_family]` | `[Family Jobs]` | Sort by value, descending; unclassified shown, not hidden |
| 2 | Family share | Table | `role_family`, `feed_jobs`, `feed_share`, `himalayas_feed_jobs`, `himalayas_feed_share` | | Share of all unfiltered postings and of the Himalayas feed alone |
| 3 | Family mix inside each source | 100% stacked bar | `dim_source[source_name]` on the axis, `stg_job[role_family]` in the legend | `[Jobs]` | Shows each board's own bias |
| 4 | Top skills of the selected family | Table | `mart_family_skill_gap[skill]`, `jobs`, `demand_share`, `gap_index` | | Filtered by the family slicer |

### Measures

```
Family Jobs = SUM(mart_family_summary[feed_jobs])
Family Share = DIVIDE(SUM(mart_family_summary[feed_jobs]), CALCULATE(SUM(mart_family_summary[feed_jobs]), ALL(mart_family_summary)))
Family Demand Share = AVERAGE(mart_family_skill_gap[demand_share])
```

`Family Jobs` reads `feed_jobs`, not `all_jobs`: `all_jobs` includes postings that arrived through family-targeted queries and would inflate the families those queries named. The KPI on page 1 uses `[Jobs]` over the whole `stg_job`, so the two differ by design.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `stg_job[in_unfiltered_feed]` | 1 | Page, for visuals 1 and 3 |
| Slicer | `mart_family_summary[role_family]` | All | Synced; drives visual 4 |
| Visual filter | `mart_family_summary[feed_jobs]` | Top 15 by value | Visual 1 |

### Layout

<img src="assets/powerbi/p2.svg" alt="Wireframe of page 2: a bar chart of postings per family on the left, a share table on the right, and a wide stacked bar of family mix by source across the bottom">

<p class="cap">Page 2 layout. The bar and the table answer the same question two ways; the wide strip underneath is the bias check, and it is the reason the page exists next to the site.</p>

## 4. Page 3: Skill demand and pay

### The question

Which skills do postings ask for most, overall and inside a family, and what is paid where a salary is stated? Pay is shown only where it is stated, in USD only, with the count beside it.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Demand share by skill | Clustered bar | `mart_skill_gap[skill]` | `[Demand Share]` | Sort descending, top 20; soft skills filtered out by default |
| 2 | Family by skill matrix | Matrix | Rows `mart_family_skill_gap[role_family]`, columns `skill_family` | `[Family Demand Share]` | Conditional formatting on the value, no colour scale below 1% |
| 3 | Salary where stated | Table | `skill`, `n` = `[Skill Job Count]`, `[Avg Min Salary USD]`, `[Salary Coverage %]` | | USD only, no conversion; a blank means the sample is under 10 |

### Measures

```
Demand Share = DIVIDE([Skill Job Count], [Jobs])
Salary Coverage % = DIVIDE(CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate]=0, stg_job[salary_min]>0), [Jobs])
Avg Min Salary USD = IF(CALCULATE(COUNTROWS(stg_job), stg_job[currency]="USD", stg_job[salary_min]>0)>=10, CALCULATE(AVERAGE(stg_job[salary_min]), stg_job[currency]="USD", stg_job[salary_period] IN {"annual","yearly"}, stg_job[salary_min]>0))  // BLANK when n < 10
Skill Job Count = CALCULATE(DISTINCTCOUNT(fact_job_skill[job_key]), stg_job[is_duplicate]=0)
```

`Avg Min Salary USD` returns blank below ten postings. That is the suppression rule, and it is why the table carries the count in its own column: a reader must be able to see that a blank means too few rows, not zero pay.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `dim_skill[is_soft_skill]` | 0 | Page; the reader can clear it from the synced slicer |
| Visual filter | `mart_skill_gap[jobs]` | 30 or more | Visuals 1 and 3 |
| Slicer | `dim_skill[family]` | All | Synced |

### Layout

<img src="assets/powerbi/p3.svg" alt="Wireframe of page 3: a ranked bar of demand share on the left, a family by skill matrix on the right, and a salary table across the bottom">

<p class="cap">Page 3 layout. The ranked bar answers the question at a glance, the matrix answers it inside one family, and the salary strip is deliberately at the bottom so pay is read as a caveat on demand, not as the headline.</p>

## 5. Page 4: Course supply

### The question

What do free courses actually teach, by provider and by skill family, and which skills are oversupplied relative to demand? Every course row keeps its URL, so a reader can open the course.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Courses by provider | Clustered bar | `stg_course[provider]` | `[Courses]` | Four catalogs, one bar each plus long tail |
| 2 | Courses by skill family | Clustered bar | `dim_skill[family]` | `[Skill Course Count]` | Uses the bridge table, so a course counts once per skill |
| 3 | Level and listed hours | Column chart | `stg_course[level]` | `AVERAGE(stg_course[duration_hours])` | Blank hours excluded, not filled with zero |
| 4 | Oversupplied skills | Table | `mart_skill_gap[skill]`, `[Supply Share]`, `[Demand Share]`, `[Gap Index]` | | Filtered to supply share above 5% and demand below 5% |
| 5 | Course links | Table | `stg_course[title]`, `provider`, `level`, `duration_hours`, `source_url` | | URL column as Web URL |

### Measures

```
Courses = COUNTROWS(stg_course)
Skill Course Count = DISTINCTCOUNT(fact_course_skill[course_key])
Supply Share = DIVIDE([Skill Course Count], [Courses])
```

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `stg_course[is_free]` | 1 | Page |
| Visual filter | `mart_skill_gap[supply_share]` | greater than 0.05 | Visual 4 |
| Slicer | `dim_source[source_name]` | All | Synced, filtered to the four catalogs |

### Layout

<img src="assets/powerbi/p4.svg" alt="Wireframe of page 4: two bar charts of courses by provider and by skill family at the top, an oversupplied table and a course link table below">

<p class="cap">Page 4 layout. Provider and skill family sit at the same weight because the question can be read either way: who publishes, or what is taught.</p>

## 6. Page 5: Gap analysis

### The question

Which skills are under-served by free courses, and which are oversupplied? A skill needs at least 30 postings before it is ranked, so the scatter is not dominated by skills that appear twice.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Supply against demand | Scatter | X `mart_skill_gap[supply_share]`, Y `[Demand Share]`, details `skill` | | Reference lines at 1% supply and 5% demand mark the quadrants |
| 2 | Ranked gap index | Clustered bar | `mart_skill_gap[skill]` | `[Gap Index]` | Top 15, sort descending |
| 3 | Quadrant label | Table or slicer | `mart_skill_gap[skill]`, `[Gap Quadrant]` | | The label is a measure, so it filters through the visual only |
| 4 | Oversupplied skills | Table | `skill`, `[Supply Share]`, `[Demand Share]` | | Supply above 5%, demand below 5% |
| 5 | Thin coverage by family | Table | `mart_family_skill_gap[role_family]`, `skill`, `jobs`, `courses` | | Filtered to `thin_coverage = 1` |

### Measures

```
Skill Job Count = CALCULATE(DISTINCTCOUNT(fact_job_skill[job_key]), stg_job[is_duplicate]=0)
Skill Course Count = DISTINCTCOUNT(fact_course_skill[course_key])
Demand Share = DIVIDE([Skill Job Count], [Jobs])
Supply Share = DIVIDE([Skill Course Count], [Courses])
Gap Index = DIVIDE([Demand Share], MAX([Supply Share], 0.005))
Gap Quadrant = SWITCH(TRUE(), [Demand Share]>=0.05 && [Supply Share]<0.01,"High demand, low supply",[Demand Share]>=0.05,"High demand, well supplied",[Supply Share]>=0.05,"Low demand, oversupplied","Low demand, low supply")
Thin Coverage Skills = CALCULATE(COUNTROWS(mart_family_skill_gap), mart_family_skill_gap[thin_coverage]=1)
```

`Gap Index` divides by supply share with a floor of 0.5%, so a skill taught by no collected course ranks high without dividing by zero. The floor is stated here because it changes the ranking of the top few skills and a reader will ask.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `mart_skill_gap[jobs]` | 30 or more | Page, visuals 1 to 4 |
| Page filter | `dim_skill[is_soft_skill]` | 0 | Page |
| Slicer | `mart_family_skill_gap[role_family]` | All | Visual 5 only |

### Layout

<img src="assets/powerbi/p5.svg" alt="Wireframe of page 5: a scatter plot of supply against demand, a ranked gap index bar on the right, and three tables across the bottom">

<p class="cap">Page 5 layout. The scatter is the argument and gets the most space; the ranked bar names the same thing in order, and the three tables underneath carry the detail a reader needs to act.</p>

## 7. Page 6: Learning paths per family

### The question

For one role family, how much of its required skill set can the collected free courses cover, and in what order should a learner take them? A path is built from the family's top required skills, adding the course that covers the most uncovered skills at each step.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Coverage | Card | | `[Path Coverage %]` | Covered of the top 12 required skills |
| 2 | Total hours | Card | | `[Path Hours]` | Sum of listed hours only |
| 3 | Path steps | Table | `step`, `title`, `provider`, `level`, `hours`, `new_skills`, `covered_after`, `source_url` | | Sorted by step; the URL column as Web URL |
| 4 | Required skills no course adds | Table | `mart_family_skill_gap[skill]`, `jobs` | | Filtered to skills with zero courses in the family |
| 5 | Family selector | Slicer | `fact_family_path[role_family]` | One family at a time | Single select, so the path reads as one path |

### Measures

```
Path Coverage % = DIVIDE(MAX(fact_family_path[covered_after]), MAX(fact_family_path[required]))
Path Hours = SUM(fact_family_path[hours])
```

Both measures read the last step through `MAX`: `covered_after` and `required` are cumulative along the path, so the final row carries the total. With the family slicer on single select, the card shows that family's coverage and nothing else.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `fact_family_path[role_family]` | Single select | Page |
| Visual filter | `fact_family_path[hours]` | Not blank | Visual 2, so unknown hours are not counted as zero |

### Layout

<img src="assets/powerbi/p6.svg" alt="Wireframe of page 6: two cards and a missing-skills list at the top, and a wide path table with one row per step below">

<p class="cap">Page 6 layout. The path table is the page; the two cards are a summary of it and sit above it, and the missing-skills list sits beside the cards so a gap is visible before the reader scrolls the steps.</p>

## 8. Page 7: Trends and pipeline health

### The question

How does the picture move over time, and can the numbers be trusted? Trends use posting dates, never the date the pipeline ran, and weeks with too few postings are hidden rather than drawn as a drop.

### Visuals

| # | Visual | Type | Axis or category | Values | Notes |
|---|---|---|---|---|---|
| 1 | Postings by posting date | Line chart | Date table week on the axis, `dim_source[source_name]` in the legend | `[Postings by Date]` | Weeks with fewer than 20 postings filtered out |
| 2 | Skill share history | Line chart | `skill_daily[run_date]`, legend `skill` | `AVERAGE(skill_daily[demand_share])` | One line per selected skill |
| 3 | Rows per source per run | Clustered column | `pipeline_run[source]` | `SUM(pipeline_run[records_clean])` | Latest run only |
| 4 | Gate results | Table | `gate_results[gate]`, `scope`, `passed`, `detail` | | Sorted by gate id |
| 5 | Freshness | Card | | `[Hours Since Last Pull]` | Over 36 hours is amber, over 72 red |
| 6 | Gate pass rate | Card | | `[Gate Pass Rate]` | 46 of 46 in the last run |

### Measures

```
Postings by Date = [Jobs]  // put a Date table (relationship dim_date[date] to stg_job[posted_at] converted to Date in Power Query) on the axis; trends use posting dates
Gate Pass Rate = DIVIDE(CALCULATE(COUNTROWS(gate_results), gate_results[passed]=1), COUNTROWS(gate_results))
Hours Since Last Pull = DATEDIFF(MAX(pipeline_run[run_date]), NOW(), HOUR)
```

`Postings by Date` is `[Jobs]` on a date axis. Build the Date table with `CALENDAR(MIN(stg_job[posted_at]), MAX(stg_job[posted_at]))`, mark it as the date table, and relate it to the posting date; a chart on the collection date would show a spike on every refresh day and nothing in between.

### Filters and slicers

| Filter | Field | Values | Scope |
|---|---|---|---|
| Page filter | `gate_results[run_date]` | Latest run date | Visuals 4 and 6 |
| Page filter | `pipeline_run[run_date]` | Latest run date | Visuals 3 and 5 |
| Visual filter | weekly posting count | 20 or more | Visual 1 |
| Slicer | `skill_daily[skill]` | Top 6 by demand | Visual 2 |

### Layout

<img src="assets/powerbi/p7.svg" alt="Wireframe of page 7: a wide postings trend line, a skill share line beside it, a rows per source column chart, a gate table and two health cards">

<p class="cap">Page 7 layout. The two trend lines share the top half because the page is read left to right; the health block at the bottom is what a reader checks before trusting anything above it.</p>

## 9. Model reference

| Layer | Tables | Rows in the last run |
|---|---|---|
| Facts | `fact_job_skill`, `fact_course_skill`, `fact_family_path`, `fact_daily_snapshot` | Bridge and path rows |
| Dimensions | `dim_skill`, `dim_source` | 181 and 9 |
| Staging | `stg_job`, `stg_course` | 9,796 and 7,997 |
| Marts | `mart_skill_gap`, `mart_family_summary`, `mart_family_skill_gap` | 181, 15 and 2,117 |
| Operations | `gate_results`, `pipeline_run` | 46 and 9 |
| History | `skill_daily` | One row per skill per run |

The column-level description of every table is in the data dictionary, generated from the live warehouse. The site pages (`site/p1.html` to `site/p7.html`) show the same seven pages with real numbers, which is the fastest way to see what each visual should look like before building it.

## 10. Rebuild checklist

1. Run `pipeline/run.py 1 6` locally so `data/exports/` carries today's run, then reload every query.
2. Check the relationships before the measures: a missing one turns a measure blank rather than wrong, which is easier to spot.
3. Add the measures from `dashboard/measures.dax` in one block, then check `[Jobs]` against the postings card on page 1.
4. Build page 1 first and stop: if the five cards and the two bars are right, the model is right.
5. Set the four slicers to sync across all seven pages, then confirm a filter on page 3 reaches page 5.
6. Add the source credit table to every page before calling a page done.
7. Publish, then compare one number per page against the site: postings, the largest family, the top skill by demand, courses by provider, the top gap index, path coverage for one family, and the gate pass rate.
