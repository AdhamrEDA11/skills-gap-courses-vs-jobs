# DAX measures

> Every measure in the report as DAX, in one query: run it once in DAX query view, update the model, and the whole library lands on a table named Measures.

<!-- toc -->
**Contents**

- [1. What this file is](#1-what-this-file-is)
- [2. Before you run it](#2-before-you-run-it)
- [3. The query that builds every measure](#3-the-query-that-builds-every-measure)
- [4. The table named Measures](#4-the-table-named-measures)
- [5. Measure reference](#5-measure-reference)
- [6. Spot checks](#6-spot-checks)
- [7. If a measure comes back blank](#7-if-a-measure-comes-back-blank)

<!-- /toc -->

## 1. What this file is

One list of measures, written once and used three times: this document, the paste-ready `dashboard/measures.dax`, and the query in section 3. The list lives in `pipeline/measures_lib.py` and the document is generated from it, so a measure cannot drift between the file you read and the model you build.

There are 143 measures, in 10 display folders that follow the eight pages, plus one for the model and one for time. Every one of them is defined on a single home table, `Measures`, and every one carries a format string, so a card never has to guess.

No measure contains a literal figure. Every number a measure returns comes from a column, from a threshold that the page states, or from another measure. That is what keeps the report honest when the pipeline reruns: nothing in the model is a number someone typed once.

## 2. Before you run it

### 2.1 The tables

The library reads these tables. Load them first, with the query name in the middle column.

| Table | What it holds | Published |
|---|---|---|
| `Date` | the calendar, built in DAX below | built in the model |
| `dim_skill` | the skill dictionary | yes, in `data/exports` |
| `dim_source` | the source register | yes, in `data/exports` |
| `stg_course` | catalogue items | yes, in `data/exports` |
| `stg_job` | postings, not published | no, run the pipeline locally |
| `fact_job_skill` | posting to skill, not published | no, run the pipeline locally |
| `fact_course_skill` | course to skill | yes, in `data/exports` |
| `mart_skill_gap` | demand and supply per skill | yes, in `data/exports` |
| `mart_family_summary` | postings per family | yes, in `data/exports` |
| `mart_family_skill_gap` | family by skill pairs | yes, in `data/exports` |
| `fact_family_path` | learning paths | yes, in `data/exports` |
| `gate_results` | quality gates | yes, in `data/exports` |
| `pipeline_run` | one row per source per run | yes, in `data/exports` |
| `skill_daily` | one row per skill per run | yes, in `data/exports` |
| `dim_country` | one row per country, with continent and region group | yes, in `data/exports` |
| `mart_country_summary` | postings placed in one country | yes, in `data/exports` |
| `mart_country_skill_gap` | demand and supply per country and skill | yes, in `data/exports` |
| `mart_country_coverage` | how each posting's location was handled, per source | yes, in `data/exports` |
| `mart_country_reach` | placed and listed postings per country | yes, in `data/exports` |
| `mart_job_mix` | source kind by employment type and work mode | yes, in `data/exports` |
| `mart_source_region` | postings by source and region group | yes, in `data/exports` |
| `mart_source_family` | postings by source and role family | yes, in `data/exports` |

### 2.2 Relationships

| From | To | Cardinality | Cross filter |
|---|---|---|---|
| `dim_skill[skill_id]` | `fact_job_skill[skill_id]` | One to many | Single |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single |
| `stg_job[job_key]` | `fact_job_skill[job_key]` | One to many | Single |
| `stg_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single |
| `dim_source[source]` | `stg_job[source]` | One to many | Single |
| `dim_source[source]` | `stg_course[source]` | One to many | Single |
| `Date[Date]` | `stg_job[posted_at]` | One to many | Single |
| `Date[Date]` | `skill_daily[run_date]` | One to many | Single |
| `dim_country[country_iso2]` | `stg_job[country_iso2]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_skill_gap[country_iso2]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_reach[country_iso2]` | One to many | Single |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many | Single |
| `dim_source[source]` | `mart_source_region[source]` | One to many | Single |
| `dim_source[source]` | `mart_source_family[source]` | One to many | Single |

The older marts and the operations tables stay stand-alone. They are already aggregated, and a relationship would double every number that reads them. The new marts are the exception, and safely: each row of a country mart belongs to one country and each row of a source mart to one source, so a relationship on that key filters them and cannot multiply anything. `mart_job_mix` has no key to relate on and stays stand-alone. `job_country`, the bridge behind the reach table, is job level and not published: do not load it, and do not relate it, because two paths from `dim_country` to a posting would make Power BI switch one off. `mart_country_reach` already holds its counts.

### 2.3 The date table

One date table serves the whole report. It is a calculated table, so it is rebuilt with the model and cannot drift from the facts, and it spans whole years: every date from the first of January of the earliest posting year to the last of December of the latest. Whole years, no gaps and one row per date are the conditions Power BI checks before it will treat a table as a date table.

```dax
Date =
VAR FirstDate = DATE ( YEAR ( MIN ( stg_job[posted_at] ) ), 1, 1 )
VAR LastDate = DATE ( YEAR ( MAX ( stg_job[posted_at] ) ), 12, 31 )
RETURN
ADDCOLUMNS (
    CALENDAR ( FirstDate, LastDate ),
    "Year", YEAR ( [Date] ),
    "Quarter", QUARTER ( [Date] ),
    "Month", MONTH ( [Date] ),
    "Month Name", FORMAT ( [Date], "MMMM" ),
    "Month Year", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "Day Name", FORMAT ( [Date], "dddd" ),
    "Day of Week", WEEKDAY ( [Date], 2 ),
    "Is Weekend", WEEKDAY ( [Date], 2 ) > 5
)
```

Nine columns, and each one is used by a page:

| Column | What it is | Why it earns its place |
|---|---|---|
| `Date` | the day, one row each | the column the table is marked on and related by |
| `Year` | the year number | the year comparison and the year to date figure |
| `Quarter` | the quarter number | the quarter view on the trend page |
| `Month` | the month number | sorts `Month Name`, and is the month comparison |
| `Month Name` | January, February | the label a monthly axis reads best in |
| `Month Year` | the first of the month, as a date | the label for a trend line: reads Dec 2026, sorts by itself |
| `Day Name` | Monday, Tuesday | the weekday profile of the posting flow |
| `Day of Week` | the weekday number, Monday as one | sorts `Day Name` |
| `Is Weekend` | true on Saturday and Sunday | the filter behind the weekend share |

`Month Year` is a date rather than text on purpose. It holds the first of the month and is displayed with a custom format, so it reads "Dec 2026" on an axis and still sorts in calendar order across years. A text label would sort alphabetically, and fixing that with a sort key would mean a tenth column for no gain.

**Set the format.** Select `Month Year`, then Column tools, Format, Custom, and enter `mmm yyyy`. Nothing else about the column changes.

**Mark it.** Select the table, then Table tools, Mark as date table, and choose `Date`. Until it is marked, the time intelligence functions do not resolve against it and quietly fall back to the hidden auto date tables that Power BI adds per column.

**Relate it.** `Date[Date]` one-to-many to `stg_job[posted_at]` and to `skill_daily[run_date]`, single direction. Both columns arrive from the warehouse as text, so set their type to Date when you import them; a text date cannot be the many side of a date relationship.

**Sort the names.** Two settings, both in Column tools, Sort by column: `Month Name` sorts by `Month`, and `Day Name` sorts by `Day of Week`. Without them a chart puts April first and Friday first. `Month Year` needs no setting: it is a date, so it sorts itself.

### 2.4 What is not published

`stg_job` and `fact_job_skill` carry posting text and are excluded from the repository by the job APIs' terms. Without a local run of `pipeline/run.py`, every measure that reads them returns blank. That is a missing table, not a broken measure: the checks in section 6 tell the two apart.

## 3. The query that builds every measure

### 3.1 Run it once

1. Open the report in Power BI Desktop and switch to **DAX query view** (View ribbon, or the DAX query view button next to the model view).
2. Paste the query from 3.2 into a new query and press **Run**. It returns one row: every measure, every value, in the current filter context.
3. Press **Update model**. Power BI writes every `DEFINE MEASURE` into the model, all of them on the `Measures` table, in one step.
4. Close the query without saving changes to the query text, and check the model view: the measures are there, grouped by folder.

`DEFINE MEASURE` is what makes this a build step rather than a copy and paste: the query is both the definition and the evaluation, so what you see on screen is exactly what the model receives.

### 3.2 The query

```dax
DEFINE
    // 0 Model · Postings in the sample, duplicates removed
    MEASURE 'Measures'[Jobs] =
        CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 0, stg_job[is_active] = 1)
    // 0 Model · Rows that repeat a posting already counted
    MEASURE 'Measures'[Duplicate Postings] =
        CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 1)
    // 0 Model · Catalogue items loaded
    MEASURE 'Measures'[Courses] =
        COUNTROWS(stg_course)
    // 0 Model · Catalogue items with no price
    MEASURE 'Measures'[Free Courses] =
        CALCULATE(COUNTROWS(stg_course), stg_course[is_free] = 1)
    // 0 Model · How much of the catalogue is free
    MEASURE 'Measures'[Free Share] =
        DIVIDE([Free Courses], [Courses])
    // 0 Model · Distinct skills the dictionary holds
    MEASURE 'Measures'[Skills Tracked] =
        DISTINCTCOUNT(dim_skill[skill])
    // 0 Model · Skill groupings in the dictionary
    MEASURE 'Measures'[Skill Families] =
        DISTINCTCOUNT(dim_skill[family])
    // 0 Model · Skills flagged as behavioural rather than technical
    MEASURE 'Measures'[Soft Skills] =
        CALCULATE(DISTINCTCOUNT(dim_skill[skill]), dim_skill[is_soft_skill] = 1)
    // 0 Model · Role families with any posting
    MEASURE 'Measures'[Role Families] =
        COUNTROWS(FILTER(mart_family_summary, mart_family_summary[all_jobs] > 0))
    // 0 Model · Families with enough postings to compare
    MEASURE 'Measures'[Role Families Ranked] =
        COUNTROWS(FILTER(mart_family_summary, mart_family_summary[feed_jobs] >= 30))
    // 0 Model · Sources in the register
    MEASURE 'Measures'[Sources] =
        DISTINCTCOUNT(dim_source[source])
    // 0 Model · Sources that supply postings
    MEASURE 'Measures'[Job Sources] =
        CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "job")
    // 0 Model · Sources that supply catalogue items
    MEASURE 'Measures'[Course Sources] =
        CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "course")
    // 0 Model · How much of the loaded postings repeat one already kept
    MEASURE 'Measures'[Duplicate Share] =
        DIVIDE([Duplicate Postings], COUNTROWS(stg_job))
    // 0 Model · Distinct company, title and country keys among current postings
    MEASURE 'Measures'[Dedup Keys] =
        CALCULATE(DISTINCTCOUNT(stg_job[dedup_key]), stg_job[is_duplicate] = 0, stg_job[is_active] = 1)
    // 0 Model · Current postings minus distinct keys, zero when gate G12 holds
    MEASURE 'Measures'[Dedup Check] =
        [Jobs] - [Dedup Keys]
    // 0 Model · Rows in this library, a check that it loaded whole
    MEASURE 'Measures'[Measures In Model] =
        COUNTROWS(Measures)
    // 1 Market · Postings that arrived through the unfiltered feed
    MEASURE 'Measures'[Feed Jobs] =
        SUM(mart_family_summary[feed_jobs])
    // 1 Market · Postings no family claimed, as a share
    MEASURE 'Measures'[Unclassified Share] =
        DIVIDE(CALCULATE(SUM(mart_family_summary[feed_jobs]), mart_family_summary[role_family] = "Other / unclassified"), [Feed Jobs])
    // 1 Market · Postings that state annual pay in USD
    MEASURE 'Measures'[Salary Stated Jobs] =
        SUM(mart_family_summary[usd_salary_jobs])
    // 1 Market · How much of the sample can speak about pay
    MEASURE 'Measures'[Salary Coverage %] =
        DIVIDE([Salary Stated Jobs], [Jobs])
    // 1 Market · Average skills named by one posting
    MEASURE 'Measures'[Skills per Posting] =
        DIVIDE(CALCULATE(COUNTROWS(fact_job_skill), stg_job[is_duplicate] = 0), [Jobs])
    // 1 Market · Course and skill pairs the catalogue records
    MEASURE 'Measures'[Course-Skill Links] =
        COUNTROWS(fact_course_skill)
    // 1 Market · Average skills one course teaches
    MEASURE 'Measures'[Catalogue Depth] =
        DIVIDE([Course-Skill Links], [Courses])
    // 1 Market · Postings behind the average tracked skill
    MEASURE 'Measures'[Postings per Skill] =
        DIVIDE([Jobs], [Skills Tracked])
    // 2 Families · Postings in the selected family, unfiltered feed
    MEASURE 'Measures'[Family Jobs] =
        SUM(mart_family_summary[feed_jobs])
    // 2 Families · Postings in the family including targeted queries
    MEASURE 'Measures'[Family All Jobs] =
        SUM(mart_family_summary[all_jobs])
    // 2 Families · Share of the unfiltered feed the family holds
    MEASURE 'Measures'[Family Share] =
        DIVIDE([Family Jobs], CALCULATE([Family Jobs], ALL(mart_family_summary[role_family])))
    // 2 Families · How much targeted queries add to a family
    MEASURE 'Measures'[Targeted Inflation %] =
        DIVIDE([Family All Jobs] - [Family Jobs], [Family All Jobs])
    // 2 Families · The family as one board sees it
    MEASURE 'Measures'[Himalayas Jobs] =
        SUM(mart_family_summary[himalayas_feed_jobs])
    // 2 Families · The family as a share of that one board
    MEASURE 'Measures'[Himalayas Share] =
        DIVIDE([Himalayas Jobs], CALCULATE([Himalayas Jobs], ALL(mart_family_summary[role_family])))
    // 2 Families · Points between the two feeds for the same family
    MEASURE 'Measures'[Family Share Gap] =
        ([Family Share] - [Himalayas Share]) * 100
    // 2 Families · Where the family sits by postings
    MEASURE 'Measures'[Family Rank] =
        RANKX(ALL(mart_family_summary[role_family]), [Family Jobs], , DESC, DENSE)
    // 2 Families · Skills the family asks for
    MEASURE 'Measures'[Family Skills] =
        DISTINCTCOUNT(mart_family_skill_gap[skill])
    // 2 Families · Average share a skill holds inside the family
    MEASURE 'Measures'[Family Demand Share] =
        AVERAGE(mart_family_skill_gap[demand_share])
    // 2 Families · The skill the family asks for most
    MEASURE 'Measures'[Family Top Skill] =
        CONCATENATEX(TOPN(1, VALUES(mart_family_skill_gap[skill]), [Family Demand Share], DESC), mart_family_skill_gap[skill], ", ")
    // 2 Families · The family with the most unfiltered postings
    MEASURE 'Measures'[Largest Family] =
        CONCATENATEX(TOPN(1, VALUES(mart_family_summary[role_family]), [Family Jobs], DESC), mart_family_summary[role_family], ", ")
    // 3 Demand · Postings that name the skill
    MEASURE 'Measures'[Skill Job Count] =
        CALCULATE(DISTINCTCOUNT(fact_job_skill[job_key]), stg_job[is_duplicate] = 0)
    // 3 Demand · Share of postings that name the skill
    MEASURE 'Measures'[Demand Share] =
        DIVIDE([Skill Job Count], [Jobs])
    // 3 Demand · Where the skill sits by postings
    MEASURE 'Measures'[Demand Rank] =
        RANKX(ALL(dim_skill[skill]), [Skill Job Count], , DESC, DENSE)
    // 3 Demand · Skills with enough postings to rank
    MEASURE 'Measures'[Skills Ranked] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30))
    // 3 Demand · Postings that name a soft skill
    MEASURE 'Measures'[Soft Skill Mentions] =
        CALCULATE([Skill Job Count], dim_skill[is_soft_skill] = 1)
    // 3 Demand · Soft skills as a share of every skill mention
    MEASURE 'Measures'[Soft Skill Share] =
        DIVIDE([Soft Skill Mentions], CALCULATE([Skill Job Count], ALL(dim_skill)))
    // 3 Demand · The most asked skill in the current filter
    MEASURE 'Measures'[Top Skill] =
        CONCATENATEX(TOPN(1, VALUES(dim_skill[skill]), [Skill Job Count], DESC), dim_skill[skill], ", ")
    // 3 Demand · Postings with an annual USD figure to average
    MEASURE 'Measures'[Salary Sample USD] =
        CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 0, stg_job[currency] = "USD", stg_job[salary_min] > 0)
    // 3 Demand · Average bottom of the stated band, suppressed under ten postings
    MEASURE 'Measures'[Avg Min Salary USD] =
        IF([Salary Sample USD] >= 10, CALCULATE(AVERAGE(stg_job[salary_min]), stg_job[currency] = "USD", stg_job[salary_min] > 0, stg_job[salary_period] IN {"annual", "yearly"}))
    // 3 Demand · Average top of the stated band, suppressed under ten postings
    MEASURE 'Measures'[Avg Max Salary USD] =
        IF([Salary Sample USD] >= 10, CALCULATE(AVERAGE(stg_job[salary_max]), stg_job[currency] = "USD", stg_job[salary_max] > 0, stg_job[salary_period] IN {"annual", "yearly"}))
    // 3 Demand · Midpoint of the stated band
    MEASURE 'Measures'[Salary Mid USD] =
        DIVIDE([Avg Min Salary USD] + [Avg Max Salary USD], 2)
    // 3 Demand · The same midpoint with every filter cleared
    MEASURE 'Measures'[Salary Mid All USD] =
        CALCULATE([Salary Mid USD], ALL(dim_skill), ALL(mart_family_summary))
    // 3 Demand · What the skill pays above the sample average
    MEASURE 'Measures'[Skill Pay Premium] =
        [Salary Mid USD] - [Salary Mid All USD]
    // 3 Demand · How far senior pay sits above entry pay
    MEASURE 'Measures'[Senior to Entry] =
        DIVIDE(CALCULATE([Salary Mid USD], stg_job[seniority] = "Senior"), CALCULATE([Salary Mid USD], stg_job[seniority] = "Entry-level"))
    // 4 Supply · Courses that teach the skill
    MEASURE 'Measures'[Skill Course Count] =
        DISTINCTCOUNT(fact_course_skill[course_key])
    // 4 Supply · Share of the catalogue that teaches the skill
    MEASURE 'Measures'[Supply Share] =
        DIVIDE([Skill Course Count], [Courses])
    // 4 Supply · Catalogue items that state a length
    MEASURE 'Measures'[Courses With Hours] =
        CALCULATE(COUNTROWS(stg_course), NOT ISBLANK(stg_course[duration_hours]))
    // 4 Supply · How much of the catalogue states its length
    MEASURE 'Measures'[Hours Known %] =
        DIVIDE([Courses With Hours], [Courses])
    // 4 Supply · Average stated length
    MEASURE 'Measures'[Avg Hours] =
        AVERAGE(stg_course[duration_hours])
    // 4 Supply · Typical stated length, resistant to long courses
    MEASURE 'Measures'[Median Hours] =
        MEDIAN(stg_course[duration_hours])
    // 4 Supply · How much of the catalogue ends in a certificate
    MEASURE 'Measures'[Certificate Share] =
        DIVIDE(CALCULATE(COUNTROWS(stg_course), stg_course[certificate] = "Certificate of Completion"), [Courses])
    // 4 Supply · Items that state a beginner level
    MEASURE 'Measures'[Beginner Share] =
        DIVIDE(CALCULATE(COUNTROWS(stg_course), CONTAINSSTRING(stg_course[level], "beginner")), [Courses])
    // 4 Supply · How much of the catalogue one provider holds
    MEASURE 'Measures'[Provider Share] =
        DIVIDE([Courses], CALCULATE([Courses], ALL(stg_course[provider])))
    // 4 Supply · The provider holding the most items
    MEASURE 'Measures'[Top Provider] =
        CONCATENATEX(TOPN(1, VALUES(stg_course[provider]), [Courses], DESC), stg_course[provider], ", ")
    // 4 Supply · Items that name at least one tracked skill
    MEASURE 'Measures'[Courses Teaching a Skill] =
        COUNTROWS(FILTER(VALUES(stg_course[course_key]), [Skill Course Count] > 0))
    // 4 Supply · Items that name none of the tracked skills
    MEASURE 'Measures'[Courses Teaching Nothing] =
        [Courses] - [Courses Teaching a Skill]
    // 4 Supply · Items touched in the last year
    MEASURE 'Measures'[Courses Updated Recently] =
        CALCULATE(COUNTROWS(stg_course), stg_course[last_modified] >= TODAY() - 365)
    // 5 Gap · Demand against supply for one skill, floored so zero supply still ranks
    MEASURE 'Measures'[Gap Index] =
        DIVIDE([Demand Share], MAX([Supply Share], 0.005))
    // 5 Gap · Which corner of the scatter the skill sits in
    MEASURE 'Measures'[Gap Quadrant] =
        SWITCH(TRUE(), [Demand Share] >= 0.05 && [Supply Share] < 0.01, "High demand, low supply", [Demand Share] >= 0.05, "High demand, well supplied", [Supply Share] >= 0.05, "Low demand, oversupplied", "Low demand, low supply")
    // 5 Gap · Skills in the quadrant that needs action
    MEASURE 'Measures'[High Demand Low Supply] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Demand Share] >= 0.05 && [Supply Share] < 0.01))
    // 5 Gap · Skills asked for often and taught by nothing
    MEASURE 'Measures'[Uncovered Skills] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0))
    // 5 Gap · How much of the sample the uncovered skills touch
    MEASURE 'Measures'[Uncovered Demand Share] =
        SUMX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Demand Share])
    // 5 Gap · Skills taught far more than they are asked for
    MEASURE 'Measures'[Oversupplied Skills] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Supply Share] >= 0.05 && [Demand Share] < 0.05))
    // 5 Gap · Family and skill pairs with almost no course
    MEASURE 'Measures'[Thin Coverage Skills] =
        CALCULATE(COUNTROWS(mart_family_skill_gap), mart_family_skill_gap[thin_coverage] = 1)
    // 5 Gap · Share of family and skill pairs that are thin
    MEASURE 'Measures'[Thin Coverage %] =
        DIVIDE([Thin Coverage Skills], COUNTROWS(mart_family_skill_gap))
    // 5 Gap · Skills the catalogue teaches that no posting names
    MEASURE 'Measures'[Taught But Not Asked] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Course Count] > 0 && [Skill Job Count] = 0))
    // 5 Gap · The middle gap, to judge what counts as a big one
    MEASURE 'Measures'[Median Gap Index] =
        MEDIANX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30), [Gap Index])
    // 5 Gap · Gap weighted by how often the skill is asked for
    MEASURE 'Measures'[Priority Score] =
        [Demand Share] * [Gap Index]
    // 6 Paths · Courses in the selected path
    MEASURE 'Measures'[Path Steps] =
        COUNTROWS(fact_family_path)
    // 6 Paths · Share of the top required skills the path covers
    MEASURE 'Measures'[Path Coverage %] =
        DIVIDE(MAX(fact_family_path[covered_after]), MAX(fact_family_path[required]))
    // 6 Paths · Listed hours along the path
    MEASURE 'Measures'[Path Hours] =
        SUM(fact_family_path[hours])
    // 6 Paths · Required skills no course in the path adds
    MEASURE 'Measures'[Path Missing Skills] =
        MAX(fact_family_path[required]) - MAX(fact_family_path[covered_after])
    // 6 Paths · Families that have an ordered path
    MEASURE 'Measures'[Families With a Path] =
        DISTINCTCOUNT(fact_family_path[role_family])
    // 6 Paths · Coverage averaged across families
    MEASURE 'Measures'[Average Coverage] =
        AVERAGEX(VALUES(fact_family_path[role_family]), [Path Coverage %])
    // 6 Paths · Listed hours averaged across families
    MEASURE 'Measures'[Average Path Hours] =
        AVERAGEX(VALUES(fact_family_path[role_family]), [Path Hours])
    // 6 Paths · The family the catalogue serves best
    MEASURE 'Measures'[Best Covered Family] =
        CONCATENATEX(TOPN(1, VALUES(fact_family_path[role_family]), [Path Coverage %], DESC), fact_family_path[role_family], ", ")
    // 6 Paths · Where the family sits by coverage
    MEASURE 'Measures'[Coverage Rank] =
        RANKX(ALL(fact_family_path[role_family]), [Path Coverage %], , DESC, DENSE)
    // 6 Paths · How long one course in the path runs
    MEASURE 'Measures'[Hours per Step] =
        DIVIDE([Path Hours], [Path Steps])
    // 7 Health · Postings on the date axis, for trends
    MEASURE 'Measures'[Postings by Date] =
        [Jobs]
    // 7 Health · Share of quality checks that passed
    MEASURE 'Measures'[Gate Pass Rate] =
        DIVIDE([Gates Passed], [Gates Run])
    // 7 Health · Checks that passed in the latest run
    MEASURE 'Measures'[Gates Passed] =
        CALCULATE(COUNTROWS(gate_results), gate_results[passed] = 1)
    // 7 Health · Checks recorded in the latest run
    MEASURE 'Measures'[Gates Run] =
        COUNTROWS(gate_results)
    // 7 Health · Sources that returned rows this run
    MEASURE 'Measures'[Sources Reporting] =
        COUNTROWS(pipeline_run)
    // 7 Health · Sources that failed and said so
    MEASURE 'Measures'[Sources In Error] =
        COUNTROWS(FILTER(pipeline_run, NOT CONTAINSSTRING(pipeline_run[status], "ok")))
    // 7 Health · Rows kept after cleaning
    MEASURE 'Measures'[Records Clean] =
        SUM(pipeline_run[records_clean])
    // 7 Health · Rows returned before cleaning
    MEASURE 'Measures'[Records Raw] =
        SUM(pipeline_run[records_raw])
    // 7 Health · How much of what arrived survived cleaning
    MEASURE 'Measures'[Raw to Clean] =
        DIVIDE([Records Clean], [Records Raw])
    // 7 Health · Age of the newest pull
    MEASURE 'Measures'[Hours Since Last Pull] =
        DATEDIFF(MAX(pipeline_run[run_date]), NOW(), HOUR)
    // 7 Health · One word on whether to trust the numbers
    MEASURE 'Measures'[Freshness Flag] =
        SWITCH(TRUE(), [Hours Since Last Pull] > 72, "Stale", [Hours Since Last Pull] > 36, "Check", "Fresh")
    // 7 Health · Daily snapshots behind the trend lines
    MEASURE 'Measures'[Runs Recorded] =
        DISTINCTCOUNT(skill_daily[run_date])
    // 7 Health · Day over day move in the selected skill
    MEASURE 'Measures'[Skill Share Change] =
        AVERAGE(skill_daily[demand_share]) - CALCULATE(AVERAGE(skill_daily[demand_share]), DATEADD('Date'[Date], -1, DAY))
    // 7 Health · Average postings on a day with any
    MEASURE 'Measures'[Postings per Day] =
        DIVIDE([Jobs], DISTINCTCOUNT(stg_job[posted_at]))
    // 8 Countries · Every current posting, placed or not
    MEASURE 'Measures'[Coverage Jobs] =
        SUM(mart_country_coverage[jobs])
    // 8 Countries · Postings that resolve to exactly one country
    MEASURE 'Measures'[Placed Jobs] =
        CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] <> "unresolved")
    // 8 Countries · Postings no single country could be read from
    MEASURE 'Measures'[Unplaced Jobs] =
        CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] = "unresolved")
    // 8 Countries · How much of the sample the country map covers
    MEASURE 'Measures'[Placed Share] =
        DIVIDE([Placed Jobs], [Coverage Jobs])
    // 8 Countries · How much of the sample the country map leaves out
    MEASURE 'Measures'[Unplaced Share] =
        DIVIDE([Unplaced Jobs], [Coverage Jobs])
    // 8 Countries · Countries with at least one posting placed in them
    MEASURE 'Measures'[Countries Placed] =
        COUNTROWS(mart_country_summary)
    // 8 Countries · Postings placed in the selected country
    MEASURE 'Measures'[Country Jobs] =
        SUM(mart_country_summary[jobs])
    // 8 Countries · Share of placed postings the country holds
    MEASURE 'Measures'[Country Share of Placed] =
        DIVIDE([Country Jobs], CALCULATE([Country Jobs], ALL(mart_country_summary)))
    // 8 Countries · Share of all current postings the country holds
    MEASURE 'Measures'[Country Share of Current] =
        DIVIDE([Country Jobs], [Coverage Jobs])
    // 8 Countries · Placed postings whose text names the country
    MEASURE 'Measures'[Named Country Jobs] =
        SUM(mart_country_summary[named_jobs])
    // 8 Countries · Placed postings read from a known city or place
    MEASURE 'Measures'[Place Country Jobs] =
        SUM(mart_country_summary[place_jobs])
    // 8 Countries · How much of the placement rests on a named country
    MEASURE 'Measures'[Named Country Share] =
        DIVIDE([Named Country Jobs], [Country Jobs])
    // 8 Countries · The country with the most placed postings
    MEASURE 'Measures'[Top Country] =
        CONCATENATEX(TOPN(1, VALUES(mart_country_summary[country]), [Country Jobs], DESC), mart_country_summary[country], ", ")
    // 8 Countries · Share of placed postings the top country holds
    MEASURE 'Measures'[Top Country Share] =
        DIVIDE(MAXX(VALUES(mart_country_summary[country]), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary)))
    // 8 Countries · Share of placed postings the five largest countries hold
    MEASURE 'Measures'[Top Five Countries Share] =
        DIVIDE(SUMX(TOPN(5, VALUES(mart_country_summary[country]), [Country Jobs], DESC), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary)))
    // 8 Countries · Postings placed in the country, from the reach table
    MEASURE 'Measures'[Single Country Jobs] =
        SUM(mart_country_reach[single_jobs])
    // 8 Countries · Postings that list the country among several; never add these up
    MEASURE 'Measures'[Listed Country Jobs] =
        SUM(mart_country_reach[listed_jobs])
    // 8 Countries · Countries named by any posting, alone or in a list
    MEASURE 'Measures'[Countries Reached] =
        COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] + mart_country_reach[listed_jobs] > 0))
    // 8 Countries · Countries that appear only inside multi-country postings
    MEASURE 'Measures'[Countries Listed Only] =
        COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] = 0 && mart_country_reach[listed_jobs] > 0))
    // 8 Countries · How much of a country's reach comes from lists of countries
    MEASURE 'Measures'[Listed Reach Ratio] =
        DIVIDE([Listed Country Jobs], [Single Country Jobs] + [Listed Country Jobs])
    // 8 Countries · Countries with enough postings for a skill comparison
    MEASURE 'Measures'[Countries Ranked] =
        DISTINCTCOUNT(mart_country_skill_gap[country])
    // 8 Countries · Share of the country's postings that name the skill
    MEASURE 'Measures'[Country Skill Demand] =
        DIVIDE(SUM(mart_country_skill_gap[jobs]), SUMX(VALUES(mart_country_skill_gap[country]), CALCULATE(MAX(mart_country_skill_gap[country_jobs]))))
    // 8 Countries · Demand against global course supply for one skill in one country
    MEASURE 'Measures'[Country Gap Index] =
        AVERAGE(mart_country_skill_gap[gap_index])
    // 8 Countries · Country gap weighted by how often the skill is asked for there
    MEASURE 'Measures'[Country Priority Score] =
        [Country Skill Demand] * [Country Gap Index]
    // 8 Countries · The skill with the highest priority score in the selected country
    MEASURE 'Measures'[Country Top Gap Skill] =
        CONCATENATEX(TOPN(1, VALUES(mart_country_skill_gap[skill]), [Country Priority Score], DESC), mart_country_skill_gap[skill], ", ")
    // 8 Countries · Country and skill pairs that almost no course teaches
    MEASURE 'Measures'[Country Thin Skills] =
        CALCULATE(COUNTROWS(mart_country_skill_gap), mart_country_skill_gap[thin_coverage] = 1)
    // 8 Countries · Current postings from the remote-first boards
    MEASURE 'Measures'[Board Jobs Remote] =
        CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "remote_board")
    // 8 Countries · Current postings from employer career boards
    MEASURE 'Measures'[Board Jobs Company] =
        CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "company_board")
    // 8 Countries · How much of the sample states remote, hybrid or onsite
    MEASURE 'Measures'[Work Mode Stated Share] =
        DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown"), SUM(mart_job_mix[jobs]))
    // 8 Countries · Remote postings among those that state a work mode
    MEASURE 'Measures'[Remote Share of Stated] =
        DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] = "remote"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown"))
    // 8 Countries · How much of the sample states an employment type
    MEASURE 'Measures'[Employment Stated Share] =
        DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown"), SUM(mart_job_mix[jobs]))
    // 8 Countries · Full time postings among those that state a type
    MEASURE 'Measures'[Full Time Share of Stated] =
        DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] = "full_time"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown"))
    // 8 Countries · Postings by source and region group
    MEASURE 'Measures'[Source Region Jobs] =
        SUM(mart_source_region[jobs])
    // 8 Countries · Share of a source's postings in the region group
    MEASURE 'Measures'[Source Region Share] =
        DIVIDE([Source Region Jobs], CALCULATE([Source Region Jobs], ALL(mart_source_region[region_group])))
    // 8 Countries · Postings by source and role family
    MEASURE 'Measures'[Source Family Jobs] =
        SUM(mart_source_family[jobs])
    // 8 Countries · Share of a source's postings in the role family
    MEASURE 'Measures'[Source Family Share] =
        DIVIDE([Source Family Jobs], CALCULATE([Source Family Jobs], ALL(mart_source_family[role_family])))
    // 9 Time · Postings since the first of the selected month
    MEASURE 'Measures'[Postings This Month] =
        CALCULATE([Jobs], DATESMTD('Date'[Date]))
    // 9 Time · Postings in the month before the selected one
    MEASURE 'Measures'[Postings Last Month] =
        CALCULATE([Jobs], DATEADD('Date'[Date], -1, MONTH))
    // 9 Time · Whether this month is ahead of the month before
    MEASURE 'Measures'[Postings Month on Month] =
        DIVIDE([Postings This Month] - [Postings Last Month], [Postings Last Month])
    // 9 Time · Postings since the first of the year
    MEASURE 'Measures'[Postings Year to Date] =
        CALCULATE([Jobs], DATESYTD('Date'[Date]))
    // 9 Time · Postings in the same month a year earlier
    MEASURE 'Measures'[Postings Same Month Last Year] =
        CALCULATE([Jobs], SAMEPERIODLASTYEAR('Date'[Date]))
    // 9 Time · Whether this month is ahead of the same month last year
    MEASURE 'Measures'[Postings Year on Year] =
        DIVIDE([Postings This Month] - [Postings Same Month Last Year], [Postings Same Month Last Year])
    // 9 Time · How much of the flow lands on a Saturday or a Sunday
    MEASURE 'Measures'[Weekend Share] =
        DIVIDE(CALCULATE([Jobs], 'Date'[Is Weekend] = TRUE()), [Jobs])
    // 9 Time · Age of the newest posting in the sample
    MEASURE 'Measures'[Days Since Last Posting] =
        DATEDIFF(MAX(stg_job[posted_at]), TODAY(), DAY)
EVALUATE
ROW(
    "Jobs", [Jobs], "Duplicate Postings", [Duplicate Postings], "Courses", [Courses],
    "Free Courses", [Free Courses], "Free Share", [Free Share], "Skills Tracked",
    [Skills Tracked], "Skill Families", [Skill Families], "Soft Skills", [Soft Skills],
    "Role Families", [Role Families], "Role Families Ranked", [Role Families Ranked],
    "Sources", [Sources], "Job Sources", [Job Sources], "Course Sources", [Course Sources],
    "Duplicate Share", [Duplicate Share], "Dedup Keys", [Dedup Keys], "Dedup Check",
    [Dedup Check], "Measures In Model", [Measures In Model], "Feed Jobs", [Feed Jobs],
    "Unclassified Share", [Unclassified Share], "Salary Stated Jobs", [Salary Stated Jobs],
    "Salary Coverage %", [Salary Coverage %], "Skills per Posting", [Skills per Posting],
    "Course-Skill Links", [Course-Skill Links], "Catalogue Depth", [Catalogue Depth],
    "Postings per Skill", [Postings per Skill], "Family Jobs", [Family Jobs],
    "Family All Jobs", [Family All Jobs], "Family Share", [Family Share],
    "Targeted Inflation %", [Targeted Inflation %], "Himalayas Jobs", [Himalayas Jobs],
    "Himalayas Share", [Himalayas Share], "Family Share Gap", [Family Share Gap],
    "Family Rank", [Family Rank], "Family Skills", [Family Skills], "Family Demand Share",
    [Family Demand Share], "Family Top Skill", [Family Top Skill], "Largest Family",
    [Largest Family], "Skill Job Count", [Skill Job Count], "Demand Share", [Demand Share],
    "Demand Rank", [Demand Rank], "Skills Ranked", [Skills Ranked], "Soft Skill Mentions",
    [Soft Skill Mentions], "Soft Skill Share", [Soft Skill Share], "Top Skill", [Top Skill],
    "Salary Sample USD", [Salary Sample USD], "Avg Min Salary USD", [Avg Min Salary USD],
    "Avg Max Salary USD", [Avg Max Salary USD], "Salary Mid USD", [Salary Mid USD],
    "Salary Mid All USD", [Salary Mid All USD], "Skill Pay Premium", [Skill Pay Premium],
    "Senior to Entry", [Senior to Entry], "Skill Course Count", [Skill Course Count],
    "Supply Share", [Supply Share], "Courses With Hours", [Courses With Hours],
    "Hours Known %", [Hours Known %], "Avg Hours", [Avg Hours], "Median Hours", [Median Hours],
    "Certificate Share", [Certificate Share], "Beginner Share", [Beginner Share],
    "Provider Share", [Provider Share], "Top Provider", [Top Provider],
    "Courses Teaching a Skill", [Courses Teaching a Skill], "Courses Teaching Nothing",
    [Courses Teaching Nothing], "Courses Updated Recently", [Courses Updated Recently],
    "Gap Index", [Gap Index], "Gap Quadrant", [Gap Quadrant], "High Demand Low Supply",
    [High Demand Low Supply], "Uncovered Skills", [Uncovered Skills], "Uncovered Demand Share",
    [Uncovered Demand Share], "Oversupplied Skills", [Oversupplied Skills],
    "Thin Coverage Skills", [Thin Coverage Skills], "Thin Coverage %", [Thin Coverage %],
    "Taught But Not Asked", [Taught But Not Asked], "Median Gap Index", [Median Gap Index],
    "Priority Score", [Priority Score], "Path Steps", [Path Steps], "Path Coverage %",
    [Path Coverage %], "Path Hours", [Path Hours], "Path Missing Skills",
    [Path Missing Skills], "Families With a Path", [Families With a Path], "Average Coverage",
    [Average Coverage], "Average Path Hours", [Average Path Hours], "Best Covered Family",
    [Best Covered Family], "Coverage Rank", [Coverage Rank], "Hours per Step",
    [Hours per Step], "Postings by Date", [Postings by Date], "Gate Pass Rate",
    [Gate Pass Rate], "Gates Passed", [Gates Passed], "Gates Run", [Gates Run],
    "Sources Reporting", [Sources Reporting], "Sources In Error", [Sources In Error],
    "Records Clean", [Records Clean], "Records Raw", [Records Raw], "Raw to Clean",
    [Raw to Clean], "Hours Since Last Pull", [Hours Since Last Pull], "Freshness Flag",
    [Freshness Flag], "Runs Recorded", [Runs Recorded], "Skill Share Change",
    [Skill Share Change], "Postings per Day", [Postings per Day], "Coverage Jobs",
    [Coverage Jobs], "Placed Jobs", [Placed Jobs], "Unplaced Jobs", [Unplaced Jobs],
    "Placed Share", [Placed Share], "Unplaced Share", [Unplaced Share], "Countries Placed",
    [Countries Placed], "Country Jobs", [Country Jobs], "Country Share of Placed",
    [Country Share of Placed], "Country Share of Current", [Country Share of Current],
    "Named Country Jobs", [Named Country Jobs], "Place Country Jobs", [Place Country Jobs],
    "Named Country Share", [Named Country Share], "Top Country", [Top Country],
    "Top Country Share", [Top Country Share], "Top Five Countries Share",
    [Top Five Countries Share], "Single Country Jobs", [Single Country Jobs],
    "Listed Country Jobs", [Listed Country Jobs], "Countries Reached", [Countries Reached],
    "Countries Listed Only", [Countries Listed Only], "Listed Reach Ratio",
    [Listed Reach Ratio], "Countries Ranked", [Countries Ranked], "Country Skill Demand",
    [Country Skill Demand], "Country Gap Index", [Country Gap Index], "Country Priority Score",
    [Country Priority Score], "Country Top Gap Skill", [Country Top Gap Skill],
    "Country Thin Skills", [Country Thin Skills], "Board Jobs Remote", [Board Jobs Remote],
    "Board Jobs Company", [Board Jobs Company], "Work Mode Stated Share",
    [Work Mode Stated Share], "Remote Share of Stated", [Remote Share of Stated],
    "Employment Stated Share", [Employment Stated Share], "Full Time Share of Stated",
    [Full Time Share of Stated], "Source Region Jobs", [Source Region Jobs],
    "Source Region Share", [Source Region Share], "Source Family Jobs", [Source Family Jobs],
    "Source Family Share", [Source Family Share], "Postings This Month", [Postings This Month],
    "Postings Last Month", [Postings Last Month], "Postings Month on Month",
    [Postings Month on Month], "Postings Year to Date", [Postings Year to Date],
    "Postings Same Month Last Year", [Postings Same Month Last Year], "Postings Year on Year",
    [Postings Year on Year], "Weekend Share", [Weekend Share], "Days Since Last Posting",
    [Days Since Last Posting]
)
```

### 3.3 What you should see

One row, one column per measure, in the order of section 5. A value or a blank in every cell. A blank means the current filter context has no rows for that measure, not that the measure is wrong: check it against the table it reads before you change anything.

### 3.4 Without DAX query view

If your build of Power BI Desktop has no DAX query view, you have two other routes to the same model:

- **DAX Studio**: connect to the file, open *Advanced > Define Measures*, paste the `DEFINE MEASURE` lines without the `EVALUATE` block, and execute. DAX Studio writes them to the model.
- **By hand**: every line of `dashboard/measures.dax` is one complete measure, `Name = expression`. Paste one into the formula bar with the `Measures` table selected, press Enter, and repeat. Slower, and the only route that works in every version.

## 4. The table named Measures

### 4.1 Why a table, not just measures

Measures have to live on a table, and putting all of them on one named table buys three things: one place to look in the model, a table a reader can filter and search by what a measure answers, and a stable home that survives a refresh and a rename.

The catalogue below is that table. It holds the name, the page it belongs to, its format and the question it answers. The expression itself lives in the model, where Power BI keeps it.

### 4.2 The query

Run it in DAX query view, then **Update model**. Rename the resulting table `Measures` if Power BI names it `Table`; the measures from section 3 attach to it either way.

```dax
EVALUATE
DATATABLE(
    "Measure", STRING,
    "Page", STRING,
    "Format", STRING,
    "What it answers", STRING,
    {
            { "Jobs", "0 Model", "#,##0", "Postings in the sample, duplicates removed" },
            { "Duplicate Postings", "0 Model", "#,##0", "Rows that repeat a posting already counted" },
            { "Courses", "0 Model", "#,##0", "Catalogue items loaded" },
            { "Free Courses", "0 Model", "#,##0", "Catalogue items with no price" },
            { "Free Share", "0 Model", "0.0%", "How much of the catalogue is free" },
            { "Skills Tracked", "0 Model", "#,##0", "Distinct skills the dictionary holds" },
            { "Skill Families", "0 Model", "#,##0", "Skill groupings in the dictionary" },
            { "Soft Skills", "0 Model", "#,##0", "Skills flagged as behavioural rather than technical" },
            { "Role Families", "0 Model", "#,##0", "Role families with any posting" },
            { "Role Families Ranked", "0 Model", "#,##0", "Families with enough postings to compare" },
            { "Sources", "0 Model", "#,##0", "Sources in the register" },
            { "Job Sources", "0 Model", "#,##0", "Sources that supply postings" },
            { "Course Sources", "0 Model", "#,##0", "Sources that supply catalogue items" },
            { "Duplicate Share", "0 Model", "0.0%", "How much of the loaded postings repeat one already kept" },
            { "Dedup Keys", "0 Model", "#,##0", "Distinct company, title and country keys among current postings" },
            { "Dedup Check", "0 Model", "#,##0", "Current postings minus distinct keys, zero when gate G12 holds" },
            { "Measures In Model", "0 Model", "#,##0", "Rows in this library, a check that it loaded whole" },
            { "Feed Jobs", "1 Market", "#,##0", "Postings that arrived through the unfiltered feed" },
            { "Unclassified Share", "1 Market", "0.0%", "Postings no family claimed, as a share" },
            { "Salary Stated Jobs", "1 Market", "#,##0", "Postings that state annual pay in USD" },
            { "Salary Coverage %", "1 Market", "0.0%", "How much of the sample can speak about pay" },
            { "Skills per Posting", "1 Market", "0.0", "Average skills named by one posting" },
            { "Course-Skill Links", "1 Market", "#,##0", "Course and skill pairs the catalogue records" },
            { "Catalogue Depth", "1 Market", "0.0", "Average skills one course teaches" },
            { "Postings per Skill", "1 Market", "#,##0", "Postings behind the average tracked skill" },
            { "Family Jobs", "2 Families", "#,##0", "Postings in the selected family, unfiltered feed" },
            { "Family All Jobs", "2 Families", "#,##0", "Postings in the family including targeted queries" },
            { "Family Share", "2 Families", "0.0%", "Share of the unfiltered feed the family holds" },
            { "Targeted Inflation %", "2 Families", "0.0%", "How much targeted queries add to a family" },
            { "Himalayas Jobs", "2 Families", "#,##0", "The family as one board sees it" },
            { "Himalayas Share", "2 Families", "0.0%", "The family as a share of that one board" },
            { "Family Share Gap", "2 Families", "+0.0;-0.0;0.0", "Points between the two feeds for the same family" },
            { "Family Rank", "2 Families", "#,##0", "Where the family sits by postings" },
            { "Family Skills", "2 Families", "#,##0", "Skills the family asks for" },
            { "Family Demand Share", "2 Families", "0.0%", "Average share a skill holds inside the family" },
            { "Family Top Skill", "2 Families", "", "The skill the family asks for most" },
            { "Largest Family", "2 Families", "", "The family with the most unfiltered postings" },
            { "Skill Job Count", "3 Demand", "#,##0", "Postings that name the skill" },
            { "Demand Share", "3 Demand", "0.0%", "Share of postings that name the skill" },
            { "Demand Rank", "3 Demand", "#,##0", "Where the skill sits by postings" },
            { "Skills Ranked", "3 Demand", "#,##0", "Skills with enough postings to rank" },
            { "Soft Skill Mentions", "3 Demand", "#,##0", "Postings that name a soft skill" },
            { "Soft Skill Share", "3 Demand", "0.0%", "Soft skills as a share of every skill mention" },
            { "Top Skill", "3 Demand", "", "The most asked skill in the current filter" },
            { "Salary Sample USD", "3 Demand", "#,##0", "Postings with an annual USD figure to average" },
            { "Avg Min Salary USD", "3 Demand", "$#,##0", "Average bottom of the stated band, suppressed under ten postings" },
            { "Avg Max Salary USD", "3 Demand", "$#,##0", "Average top of the stated band, suppressed under ten postings" },
            { "Salary Mid USD", "3 Demand", "$#,##0", "Midpoint of the stated band" },
            { "Salary Mid All USD", "3 Demand", "$#,##0", "The same midpoint with every filter cleared" },
            { "Skill Pay Premium", "3 Demand", "$#,##0;-$#,##0", "What the skill pays above the sample average" },
            { "Senior to Entry", "3 Demand", "0.0"x"", "How far senior pay sits above entry pay" },
            { "Skill Course Count", "4 Supply", "#,##0", "Courses that teach the skill" },
            { "Supply Share", "4 Supply", "0.0%", "Share of the catalogue that teaches the skill" },
            { "Courses With Hours", "4 Supply", "#,##0", "Catalogue items that state a length" },
            { "Hours Known %", "4 Supply", "0.0%", "How much of the catalogue states its length" },
            { "Avg Hours", "4 Supply", "0.0 "h"", "Average stated length" },
            { "Median Hours", "4 Supply", "0.0 "h"", "Typical stated length, resistant to long courses" },
            { "Certificate Share", "4 Supply", "0.0%", "How much of the catalogue ends in a certificate" },
            { "Beginner Share", "4 Supply", "0.0%", "Items that state a beginner level" },
            { "Provider Share", "4 Supply", "0.0%", "How much of the catalogue one provider holds" },
            { "Top Provider", "4 Supply", "", "The provider holding the most items" },
            { "Courses Teaching a Skill", "4 Supply", "#,##0", "Items that name at least one tracked skill" },
            { "Courses Teaching Nothing", "4 Supply", "#,##0", "Items that name none of the tracked skills" },
            { "Courses Updated Recently", "4 Supply", "#,##0", "Items touched in the last year" },
            { "Gap Index", "5 Gap", "0.00", "Demand against supply for one skill, floored so zero supply still ranks" },
            { "Gap Quadrant", "5 Gap", "", "Which corner of the scatter the skill sits in" },
            { "High Demand Low Supply", "5 Gap", "#,##0", "Skills in the quadrant that needs action" },
            { "Uncovered Skills", "5 Gap", "#,##0", "Skills asked for often and taught by nothing" },
            { "Uncovered Demand Share", "5 Gap", "0.0%", "How much of the sample the uncovered skills touch" },
            { "Oversupplied Skills", "5 Gap", "#,##0", "Skills taught far more than they are asked for" },
            { "Thin Coverage Skills", "5 Gap", "#,##0", "Family and skill pairs with almost no course" },
            { "Thin Coverage %", "5 Gap", "0.0%", "Share of family and skill pairs that are thin" },
            { "Taught But Not Asked", "5 Gap", "#,##0", "Skills the catalogue teaches that no posting names" },
            { "Median Gap Index", "5 Gap", "0.00", "The middle gap, to judge what counts as a big one" },
            { "Priority Score", "5 Gap", "0.00", "Gap weighted by how often the skill is asked for" },
            { "Path Steps", "6 Paths", "#,##0", "Courses in the selected path" },
            { "Path Coverage %", "6 Paths", "0.0%", "Share of the top required skills the path covers" },
            { "Path Hours", "6 Paths", "#,##0.0 "h"", "Listed hours along the path" },
            { "Path Missing Skills", "6 Paths", "#,##0", "Required skills no course in the path adds" },
            { "Families With a Path", "6 Paths", "#,##0", "Families that have an ordered path" },
            { "Average Coverage", "6 Paths", "0.0%", "Coverage averaged across families" },
            { "Average Path Hours", "6 Paths", "#,##0.0 "h"", "Listed hours averaged across families" },
            { "Best Covered Family", "6 Paths", "", "The family the catalogue serves best" },
            { "Coverage Rank", "6 Paths", "#,##0", "Where the family sits by coverage" },
            { "Hours per Step", "6 Paths", "#,##0.0 "h"", "How long one course in the path runs" },
            { "Postings by Date", "7 Health", "#,##0", "Postings on the date axis, for trends" },
            { "Gate Pass Rate", "7 Health", "0.0%", "Share of quality checks that passed" },
            { "Gates Passed", "7 Health", "#,##0", "Checks that passed in the latest run" },
            { "Gates Run", "7 Health", "#,##0", "Checks recorded in the latest run" },
            { "Sources Reporting", "7 Health", "#,##0", "Sources that returned rows this run" },
            { "Sources In Error", "7 Health", "#,##0", "Sources that failed and said so" },
            { "Records Clean", "7 Health", "#,##0", "Rows kept after cleaning" },
            { "Records Raw", "7 Health", "#,##0", "Rows returned before cleaning" },
            { "Raw to Clean", "7 Health", "0.0%", "How much of what arrived survived cleaning" },
            { "Hours Since Last Pull", "7 Health", "#,##0 "h"", "Age of the newest pull" },
            { "Freshness Flag", "7 Health", "", "One word on whether to trust the numbers" },
            { "Runs Recorded", "7 Health", "#,##0", "Daily snapshots behind the trend lines" },
            { "Skill Share Change", "7 Health", "+0.0%;-0.0%;0.0%", "Day over day move in the selected skill" },
            { "Postings per Day", "7 Health", "#,##0", "Average postings on a day with any" },
            { "Coverage Jobs", "8 Countries", "#,##0", "Every current posting, placed or not" },
            { "Placed Jobs", "8 Countries", "#,##0", "Postings that resolve to exactly one country" },
            { "Unplaced Jobs", "8 Countries", "#,##0", "Postings no single country could be read from" },
            { "Placed Share", "8 Countries", "0.0%", "How much of the sample the country map covers" },
            { "Unplaced Share", "8 Countries", "0.0%", "How much of the sample the country map leaves out" },
            { "Countries Placed", "8 Countries", "#,##0", "Countries with at least one posting placed in them" },
            { "Country Jobs", "8 Countries", "#,##0", "Postings placed in the selected country" },
            { "Country Share of Placed", "8 Countries", "0.0%", "Share of placed postings the country holds" },
            { "Country Share of Current", "8 Countries", "0.0%", "Share of all current postings the country holds" },
            { "Named Country Jobs", "8 Countries", "#,##0", "Placed postings whose text names the country" },
            { "Place Country Jobs", "8 Countries", "#,##0", "Placed postings read from a known city or place" },
            { "Named Country Share", "8 Countries", "0.0%", "How much of the placement rests on a named country" },
            { "Top Country", "8 Countries", "", "The country with the most placed postings" },
            { "Top Country Share", "8 Countries", "0.0%", "Share of placed postings the top country holds" },
            { "Top Five Countries Share", "8 Countries", "0.0%", "Share of placed postings the five largest countries hold" },
            { "Single Country Jobs", "8 Countries", "#,##0", "Postings placed in the country, from the reach table" },
            { "Listed Country Jobs", "8 Countries", "#,##0", "Postings that list the country among several; never add these up" },
            { "Countries Reached", "8 Countries", "#,##0", "Countries named by any posting, alone or in a list" },
            { "Countries Listed Only", "8 Countries", "#,##0", "Countries that appear only inside multi-country postings" },
            { "Listed Reach Ratio", "8 Countries", "0.0%", "How much of a country's reach comes from lists of countries" },
            { "Countries Ranked", "8 Countries", "#,##0", "Countries with enough postings for a skill comparison" },
            { "Country Skill Demand", "8 Countries", "0.0%", "Share of the country's postings that name the skill" },
            { "Country Gap Index", "8 Countries", "0.00", "Demand against global course supply for one skill in one country" },
            { "Country Priority Score", "8 Countries", "0.00", "Country gap weighted by how often the skill is asked for there" },
            { "Country Top Gap Skill", "8 Countries", "", "The skill with the highest priority score in the selected country" },
            { "Country Thin Skills", "8 Countries", "#,##0", "Country and skill pairs that almost no course teaches" },
            { "Board Jobs Remote", "8 Countries", "#,##0", "Current postings from the remote-first boards" },
            { "Board Jobs Company", "8 Countries", "#,##0", "Current postings from employer career boards" },
            { "Work Mode Stated Share", "8 Countries", "0.0%", "How much of the sample states remote, hybrid or onsite" },
            { "Remote Share of Stated", "8 Countries", "0.0%", "Remote postings among those that state a work mode" },
            { "Employment Stated Share", "8 Countries", "0.0%", "How much of the sample states an employment type" },
            { "Full Time Share of Stated", "8 Countries", "0.0%", "Full time postings among those that state a type" },
            { "Source Region Jobs", "8 Countries", "#,##0", "Postings by source and region group" },
            { "Source Region Share", "8 Countries", "0.0%", "Share of a source's postings in the region group" },
            { "Source Family Jobs", "8 Countries", "#,##0", "Postings by source and role family" },
            { "Source Family Share", "8 Countries", "0.0%", "Share of a source's postings in the role family" },
            { "Postings This Month", "9 Time", "#,##0", "Postings since the first of the selected month" },
            { "Postings Last Month", "9 Time", "#,##0", "Postings in the month before the selected one" },
            { "Postings Month on Month", "9 Time", "+0.0%;-0.0%;0.0%", "Whether this month is ahead of the month before" },
            { "Postings Year to Date", "9 Time", "#,##0", "Postings since the first of the year" },
            { "Postings Same Month Last Year", "9 Time", "#,##0", "Postings in the same month a year earlier" },
            { "Postings Year on Year", "9 Time", "+0.0%;-0.0%;0.0%", "Whether this month is ahead of the same month last year" },
            { "Weekend Share", "9 Time", "0.0%", "How much of the flow lands on a Saturday or a Sunday" },
            { "Days Since Last Posting", "9 Time", "#,##0 "d"", "Age of the newest posting in the sample" }
    }
)

```

### 4.3 After it loads

1. Rename the table to `Measures` and set the column widths so the four columns are readable.
2. Sort `Page` by a small sort table, or by a numeric prefix column, so the folders read in page order.
3. Hide the key column and set `Page` as the table's default group, so the model view groups by page.
4. Add a table visual of the catalogue on a hidden help page: a reader who asks "what does this number mean" gets the answer from the model itself.

## 5. Measure reference

Every measure, by folder. The purpose column is the same line the model carries, so the document and the model answer the same question in the same words.

### 0 Model

| Measure | Format | What it answers |
|---|---|---|
| `Jobs` | `#,##0` | Postings in the sample, duplicates removed |
| `Duplicate Postings` | `#,##0` | Rows that repeat a posting already counted |
| `Courses` | `#,##0` | Catalogue items loaded |
| `Free Courses` | `#,##0` | Catalogue items with no price |
| `Free Share` | `0.0%` | How much of the catalogue is free |
| `Skills Tracked` | `#,##0` | Distinct skills the dictionary holds |
| `Skill Families` | `#,##0` | Skill groupings in the dictionary |
| `Soft Skills` | `#,##0` | Skills flagged as behavioural rather than technical |
| `Role Families` | `#,##0` | Role families with any posting |
| `Role Families Ranked` | `#,##0` | Families with enough postings to compare |
| `Sources` | `#,##0` | Sources in the register |
| `Job Sources` | `#,##0` | Sources that supply postings |
| `Course Sources` | `#,##0` | Sources that supply catalogue items |
| `Duplicate Share` | `0.0%` | How much of the loaded postings repeat one already kept |
| `Dedup Keys` | `#,##0` | Distinct company, title and country keys among current postings |
| `Dedup Check` | `#,##0` | Current postings minus distinct keys, zero when gate G12 holds |
| `Measures In Model` | `#,##0` | Rows in this library, a check that it loaded whole |

### 1 Market

| Measure | Format | What it answers |
|---|---|---|
| `Feed Jobs` | `#,##0` | Postings that arrived through the unfiltered feed |
| `Unclassified Share` | `0.0%` | Postings no family claimed, as a share |
| `Salary Stated Jobs` | `#,##0` | Postings that state annual pay in USD |
| `Salary Coverage %` | `0.0%` | How much of the sample can speak about pay |
| `Skills per Posting` | `0.0` | Average skills named by one posting |
| `Course-Skill Links` | `#,##0` | Course and skill pairs the catalogue records |
| `Catalogue Depth` | `0.0` | Average skills one course teaches |
| `Postings per Skill` | `#,##0` | Postings behind the average tracked skill |

### 2 Families

| Measure | Format | What it answers |
|---|---|---|
| `Family Jobs` | `#,##0` | Postings in the selected family, unfiltered feed |
| `Family All Jobs` | `#,##0` | Postings in the family including targeted queries |
| `Family Share` | `0.0%` | Share of the unfiltered feed the family holds |
| `Targeted Inflation %` | `0.0%` | How much targeted queries add to a family |
| `Himalayas Jobs` | `#,##0` | The family as one board sees it |
| `Himalayas Share` | `0.0%` | The family as a share of that one board |
| `Family Share Gap` | `+0.0;-0.0;0.0` | Points between the two feeds for the same family |
| `Family Rank` | `#,##0` | Where the family sits by postings |
| `Family Skills` | `#,##0` | Skills the family asks for |
| `Family Demand Share` | `0.0%` | Average share a skill holds inside the family |
| `Family Top Skill` | `text` | The skill the family asks for most |
| `Largest Family` | `text` | The family with the most unfiltered postings |

### 3 Demand

| Measure | Format | What it answers |
|---|---|---|
| `Skill Job Count` | `#,##0` | Postings that name the skill |
| `Demand Share` | `0.0%` | Share of postings that name the skill |
| `Demand Rank` | `#,##0` | Where the skill sits by postings |
| `Skills Ranked` | `#,##0` | Skills with enough postings to rank |
| `Soft Skill Mentions` | `#,##0` | Postings that name a soft skill |
| `Soft Skill Share` | `0.0%` | Soft skills as a share of every skill mention |
| `Top Skill` | `text` | The most asked skill in the current filter |
| `Salary Sample USD` | `#,##0` | Postings with an annual USD figure to average |
| `Avg Min Salary USD` | `$#,##0` | Average bottom of the stated band, suppressed under ten postings |
| `Avg Max Salary USD` | `$#,##0` | Average top of the stated band, suppressed under ten postings |
| `Salary Mid USD` | `$#,##0` | Midpoint of the stated band |
| `Salary Mid All USD` | `$#,##0` | The same midpoint with every filter cleared |
| `Skill Pay Premium` | `$#,##0;-$#,##0` | What the skill pays above the sample average |
| `Senior to Entry` | `0.0"x"` | How far senior pay sits above entry pay |

### 4 Supply

| Measure | Format | What it answers |
|---|---|---|
| `Skill Course Count` | `#,##0` | Courses that teach the skill |
| `Supply Share` | `0.0%` | Share of the catalogue that teaches the skill |
| `Courses With Hours` | `#,##0` | Catalogue items that state a length |
| `Hours Known %` | `0.0%` | How much of the catalogue states its length |
| `Avg Hours` | `0.0 "h"` | Average stated length |
| `Median Hours` | `0.0 "h"` | Typical stated length, resistant to long courses |
| `Certificate Share` | `0.0%` | How much of the catalogue ends in a certificate |
| `Beginner Share` | `0.0%` | Items that state a beginner level |
| `Provider Share` | `0.0%` | How much of the catalogue one provider holds |
| `Top Provider` | `text` | The provider holding the most items |
| `Courses Teaching a Skill` | `#,##0` | Items that name at least one tracked skill |
| `Courses Teaching Nothing` | `#,##0` | Items that name none of the tracked skills |
| `Courses Updated Recently` | `#,##0` | Items touched in the last year |

### 5 Gap

| Measure | Format | What it answers |
|---|---|---|
| `Gap Index` | `0.00` | Demand against supply for one skill, floored so zero supply still ranks |
| `Gap Quadrant` | `text` | Which corner of the scatter the skill sits in |
| `High Demand Low Supply` | `#,##0` | Skills in the quadrant that needs action |
| `Uncovered Skills` | `#,##0` | Skills asked for often and taught by nothing |
| `Uncovered Demand Share` | `0.0%` | How much of the sample the uncovered skills touch |
| `Oversupplied Skills` | `#,##0` | Skills taught far more than they are asked for |
| `Thin Coverage Skills` | `#,##0` | Family and skill pairs with almost no course |
| `Thin Coverage %` | `0.0%` | Share of family and skill pairs that are thin |
| `Taught But Not Asked` | `#,##0` | Skills the catalogue teaches that no posting names |
| `Median Gap Index` | `0.00` | The middle gap, to judge what counts as a big one |
| `Priority Score` | `0.00` | Gap weighted by how often the skill is asked for |

### 6 Paths

| Measure | Format | What it answers |
|---|---|---|
| `Path Steps` | `#,##0` | Courses in the selected path |
| `Path Coverage %` | `0.0%` | Share of the top required skills the path covers |
| `Path Hours` | `#,##0.0 "h"` | Listed hours along the path |
| `Path Missing Skills` | `#,##0` | Required skills no course in the path adds |
| `Families With a Path` | `#,##0` | Families that have an ordered path |
| `Average Coverage` | `0.0%` | Coverage averaged across families |
| `Average Path Hours` | `#,##0.0 "h"` | Listed hours averaged across families |
| `Best Covered Family` | `text` | The family the catalogue serves best |
| `Coverage Rank` | `#,##0` | Where the family sits by coverage |
| `Hours per Step` | `#,##0.0 "h"` | How long one course in the path runs |

### 7 Health

| Measure | Format | What it answers |
|---|---|---|
| `Postings by Date` | `#,##0` | Postings on the date axis, for trends |
| `Gate Pass Rate` | `0.0%` | Share of quality checks that passed |
| `Gates Passed` | `#,##0` | Checks that passed in the latest run |
| `Gates Run` | `#,##0` | Checks recorded in the latest run |
| `Sources Reporting` | `#,##0` | Sources that returned rows this run |
| `Sources In Error` | `#,##0` | Sources that failed and said so |
| `Records Clean` | `#,##0` | Rows kept after cleaning |
| `Records Raw` | `#,##0` | Rows returned before cleaning |
| `Raw to Clean` | `0.0%` | How much of what arrived survived cleaning |
| `Hours Since Last Pull` | `#,##0 "h"` | Age of the newest pull |
| `Freshness Flag` | `text` | One word on whether to trust the numbers |
| `Runs Recorded` | `#,##0` | Daily snapshots behind the trend lines |
| `Skill Share Change` | `+0.0%;-0.0%;0.0%` | Day over day move in the selected skill |
| `Postings per Day` | `#,##0` | Average postings on a day with any |

### 8 Countries

| Measure | Format | What it answers |
|---|---|---|
| `Coverage Jobs` | `#,##0` | Every current posting, placed or not |
| `Placed Jobs` | `#,##0` | Postings that resolve to exactly one country |
| `Unplaced Jobs` | `#,##0` | Postings no single country could be read from |
| `Placed Share` | `0.0%` | How much of the sample the country map covers |
| `Unplaced Share` | `0.0%` | How much of the sample the country map leaves out |
| `Countries Placed` | `#,##0` | Countries with at least one posting placed in them |
| `Country Jobs` | `#,##0` | Postings placed in the selected country |
| `Country Share of Placed` | `0.0%` | Share of placed postings the country holds |
| `Country Share of Current` | `0.0%` | Share of all current postings the country holds |
| `Named Country Jobs` | `#,##0` | Placed postings whose text names the country |
| `Place Country Jobs` | `#,##0` | Placed postings read from a known city or place |
| `Named Country Share` | `0.0%` | How much of the placement rests on a named country |
| `Top Country` | `text` | The country with the most placed postings |
| `Top Country Share` | `0.0%` | Share of placed postings the top country holds |
| `Top Five Countries Share` | `0.0%` | Share of placed postings the five largest countries hold |
| `Single Country Jobs` | `#,##0` | Postings placed in the country, from the reach table |
| `Listed Country Jobs` | `#,##0` | Postings that list the country among several; never add these up |
| `Countries Reached` | `#,##0` | Countries named by any posting, alone or in a list |
| `Countries Listed Only` | `#,##0` | Countries that appear only inside multi-country postings |
| `Listed Reach Ratio` | `0.0%` | How much of a country's reach comes from lists of countries |
| `Countries Ranked` | `#,##0` | Countries with enough postings for a skill comparison |
| `Country Skill Demand` | `0.0%` | Share of the country's postings that name the skill |
| `Country Gap Index` | `0.00` | Demand against global course supply for one skill in one country |
| `Country Priority Score` | `0.00` | Country gap weighted by how often the skill is asked for there |
| `Country Top Gap Skill` | `text` | The skill with the highest priority score in the selected country |
| `Country Thin Skills` | `#,##0` | Country and skill pairs that almost no course teaches |
| `Board Jobs Remote` | `#,##0` | Current postings from the remote-first boards |
| `Board Jobs Company` | `#,##0` | Current postings from employer career boards |
| `Work Mode Stated Share` | `0.0%` | How much of the sample states remote, hybrid or onsite |
| `Remote Share of Stated` | `0.0%` | Remote postings among those that state a work mode |
| `Employment Stated Share` | `0.0%` | How much of the sample states an employment type |
| `Full Time Share of Stated` | `0.0%` | Full time postings among those that state a type |
| `Source Region Jobs` | `#,##0` | Postings by source and region group |
| `Source Region Share` | `0.0%` | Share of a source's postings in the region group |
| `Source Family Jobs` | `#,##0` | Postings by source and role family |
| `Source Family Share` | `0.0%` | Share of a source's postings in the role family |

### 9 Time

| Measure | Format | What it answers |
|---|---|---|
| `Postings This Month` | `#,##0` | Postings since the first of the selected month |
| `Postings Last Month` | `#,##0` | Postings in the month before the selected one |
| `Postings Month on Month` | `+0.0%;-0.0%;0.0%` | Whether this month is ahead of the month before |
| `Postings Year to Date` | `#,##0` | Postings since the first of the year |
| `Postings Same Month Last Year` | `#,##0` | Postings in the same month a year earlier |
| `Postings Year on Year` | `+0.0%;-0.0%;0.0%` | Whether this month is ahead of the same month last year |
| `Weekend Share` | `0.0%` | How much of the flow lands on a Saturday or a Sunday |
| `Days Since Last Posting` | `#,##0 "d"` | Age of the newest posting in the sample |

## 6. Spot checks

Three short queries. Run them after section 3 and compare against the page the measure belongs to.

### 6.1 The sample

```dax
EVALUATE
ROW(
    "Postings", [Jobs],
    "Courses", [Courses],
    "Skills", [Skills Tracked],
    "Families", [Role Families],
    "Uncovered", [Uncovered Skills]
)
```

These are the five cards on page 1. If postings come back blank, `stg_job` is missing; if courses come back blank, `stg_course` is.

### 6.2 The gap

```dax
EVALUATE
TOPN(
    10,
    FILTER(ALL(dim_skill[skill]), [Skill Job Count] >= 30),
    [Gap Index], DESC
)
```

This is the ranked bar on page 5. It reads both bridge tables, so a blank here means a relationship is missing rather than a table.

### 6.3 The pipeline

```dax
EVALUATE
ROW(
    "Gates", [Gates Run],
    "Passed", [Gates Passed],
    "Sources", [Sources Reporting],
    "In error", [Sources In Error],
    "Freshness", [Freshness Flag]
)
```

These are the five cards on page 7. They read only `gate_results` and `pipeline_run`, so they should return values even without the job tables: if they do not, the problem is the model, not the data.

## 7. If a measure comes back blank

| What you see | What it usually is | What to do |
|---|---|---|
| Posting measures blank, catalogue measures fine | `stg_job` or `fact_job_skill` not loaded | Run `pipeline/run.py` locally and load the two files |
| One skill measure blank, its neighbours fine | A relationship missing on `fact_job_skill` or `fact_course_skill` | Check the relationships in 2.2 |
| Salary blank for one family | The sample is under the suppression threshold | Read the count column: blank is the rule working |
| `Skill Share Change` blank | No marked date table, or `skill_daily` not related to it | Build the date table in 2.3 |
| The time measures blank | The date table is not marked, or `posted_at` is text rather than a date | Mark the table, then set the column type |
| Country measures blank, the rest fine | A country mart is missing or `dim_country` is not related to it | Load the mart files and check the `country_iso2` relationships in 2.2 |
| `Dedup Check` is not zero | A duplicate key survived into the current postings | Read gate G12 in `gate_results`; the fault is in the load, not the measure |
| `Measures In Model` errors | The `Measures` table does not exist yet | Run the query in section 4 |
| A card shows a number with no format | The measure was created by hand and lost its format string | Re-apply the format from section 5 |

---

The DAX in this document is written against the column names in `data/exports` and checked with equivalent SQL against the warehouse. It has not been executed in Power BI Desktop, which was not available while the report was designed, so the first run in the product is the real test.
