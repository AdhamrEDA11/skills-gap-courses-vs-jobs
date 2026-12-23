# DAX measures

> Every measure in the report as DAX, in one query: run it once in DAX query view, update the model, and the whole library lands on a table named Measures.

<!-- toc -->
**Contents**

- [1. What this file is](#1-what-this-file-is)
- [2. Before you run it](#2-before-you-run-it)
- [3. Rules that keep totals honest](#3-rules-that-keep-totals-honest)
- [4. The query that builds every measure](#4-the-query-that-builds-every-measure)
- [5. The table named Measures](#5-the-table-named-measures)
- [6. Measure reference](#6-measure-reference)
- [7. Spot checks](#7-spot-checks)
- [8. If a measure comes back blank](#8-if-a-measure-comes-back-blank)

<!-- /toc -->

## 1. What this file is

One list of measures, written once and used four times: this document, the paste-ready `dashboard/measures.dax`, the single-query `dashboard/Measures.dax` that defines every measure on the table `Measures` and returns one row per measure with its value, and the query in section 4. The list lives in `pipeline/measures_lib.py` and the document is generated from it, so a measure cannot drift between the file you read and the model you build.

The main query holds the 169 measures that need only the 33 published tables; 22 more read job-level tables that are not in the published set and live in `dashboard/measures-local.dax` and the rows marked (local run) below. Putting them in the main query would make it fail on the missing tables, so they are kept out.

There are 169 measures in the main query, in 10 display folders that follow the eight pages, plus one for the model and one for time. Every one of them is defined on a single home table, `Measures`, and every one carries a format string, so a card never has to guess.

No measure contains a literal figure except `[Gap Floor]`, the one stated parameter. Every other number comes from a column, from a threshold that the page states, or from another measure. That is what keeps the report honest when the pipeline reruns: nothing in the model is a number someone typed once.

## 2. Before you run it

### 2.1 The tables

The library reads these tables. Load them first, with the query name in the middle column.

| Table | What it holds | Published |
|---|---|---|
| `Date` | the calendar, built in DAX below | built in the model (local run only) |
| `dim_catalog` | the course sources only, for stg_course | yes, in `data/published/` |
| `dim_country` | one row per country, with continent and region group | yes, in `data/published/` |
| `dim_country_region` | the region groups of countries | yes, in `data/published/` |
| `dim_employment_type` | employment type list | yes, in `data/published/` |
| `dim_role_family` | the role family list | yes, in `data/published/` |
| `dim_skill` | the skill dictionary | yes, in `data/published/` |
| `dim_source` | the job and course source register | yes, in `data/published/` |
| `dim_source_region` | the region groups of postings | yes, in `data/published/` |
| `dim_work_mode` | work mode list | yes, in `data/published/` |
| `fact_course_skill` | course to skill | built in the model (local run only) |
| `fact_family_path` | coverage paths | built in the model (local run only) |
| `gate_results` | quality gates | built in the model (local run only) |
| `mart_country_coverage` | how each posting's location was handled, per source | built in the model (local run only) |
| `mart_country_reach` | placed and listed postings per country | built in the model (local run only) |
| `mart_country_skill_gap` | demand and supply per country and skill | built in the model (local run only) |
| `mart_country_summary` | postings placed in one country | built in the model (local run only) |
| `mart_family_skill_gap` | family by skill pairs | built in the model (local run only) |
| `mart_family_summary` | postings per family | built in the model (local run only) |
| `mart_job_mix` | source kind by employment type and work mode | built in the model (local run only) |
| `mart_skill_gap` | demand and supply per skill | built in the model (local run only) |
| `mart_source_country` | a table the model loads | built in the model (local run only) |
| `mart_source_family` | postings by source and role family | built in the model (local run only) |
| `mart_source_family_skill` | a table the model loads | built in the model (local run only) |
| `mart_source_region` | postings by source and region group | built in the model (local run only) |
| `pipeline_run` | one row per source per run | built in the model (local run only) |
| `skill_daily` | one row per skill per run | built in the model (local run only) |
| `stg_course` | catalogue items | yes, in `data/published/` |
| `dim_course` | a table the model loads | yes, in `data/published/` |
| `course_day` | the days whose course tables the archive rebuilt | built in the model (local run only) |
| `mart_course_provider` | a table the model loads | yes, in `data/published/` |
| `mart_course_level` | a table the model loads | yes, in `data/published/` |
| `mart_course_hours` | a table the model loads | yes, in `data/published/` |
| `mart_course_provider_skill` | a table the model loads | yes, in `data/published/` |
| `Measures` | a table the model loads | built in the model (local run only) |
| `published_manifest` | a table the model loads | built in the model (local run only) |

### 2.2 Relationships

The model has 34 data tables and 51 relationships, plus the calculated `Date` table and `Measures`, to make 36 tables in all. Every relationship joins a table whose key is unique (the "from" side) to the table that repeats it, so a filter flows one way and nothing is counted twice. The key uniqueness is checked on every run (`pipeline/verify_model.py`, group "Keys").

| From (unique key) | To | Cardinality | Cross filter |
|---|---|---|---|
| `dim_skill[skill_id]` | `mart_skill_gap[skill_id]` | One to many | Single |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single |
| `dim_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single |
| `dim_skill[skill_id]` | `mart_family_skill_gap[skill_id]` | One to many | Single |
| `dim_skill[skill_id]` | `mart_country_skill_gap[skill_id]` | One to many | Single |
| `dim_role_family[role_family]` | `mart_family_skill_gap[role_family]` | One to many | Single |
| `dim_role_family[role_family]` | `mart_family_summary[role_family]` | One to many | Single |
| `dim_role_family[role_family]` | `mart_source_family[role_family]` | One to many | Single |
| `dim_role_family[role_family]` | `fact_family_path[role_family]` | One to many | Single |
| `dim_course[course_key]` | `fact_family_path[course_key]` | One to many | Single |
| `dim_catalog[source]` | `stg_course[source]` | One to many | Single |
| `dim_source[source]` | `mart_source_family[source]` | One to many | Single |
| `dim_source[source]` | `mart_source_region[source]` | One to many | Single |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many | Single |
| `dim_source[source]` | `gate_results[source]` | One to many | Single |
| `dim_country_region[region_group]` | `dim_country[region_group]` | One to many | Single |
| `dim_source_region[region_group]` | `mart_source_region[region_group]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_reach[country_iso2]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_country_skill_gap[country_iso2]` | One to many | Single |
| `dim_employment_type[employment_type_std]` | `mart_job_mix[employment_type_std]` | One to many | Single |
| `dim_work_mode[work_mode]` | `mart_job_mix[work_mode]` | One to many | Single |
| `dim_skill[skill_id]` | `skill_daily[skill_id]` | One to many | Single |
| `dim_source[source]` | `mart_source_family_skill[source]` | One to many | Single |
| `dim_role_family[role_family]` | `mart_source_family_skill[role_family]` | One to many | Single |
| `dim_skill[skill_id]` | `mart_source_family_skill[skill_id]` | One to many | Single |
| `dim_source[source]` | `mart_source_country[source]` | One to many | Single |
| `dim_country[country_iso2]` | `mart_source_country[country_iso2]` | One to many | Single |
| `Date[Date]` | `skill_daily[run_date]` | One to many | Single |
| `Date[Date]` | `pipeline_run[run_date]` | One to many | Single |
| `Date[Date]` | `mart_skill_gap[run_date]` | One to many | Single |
| `Date[Date]` | `mart_family_summary[run_date]` | One to many | Single |
| `Date[Date]` | `mart_family_skill_gap[run_date]` | One to many | Single |
| `Date[Date]` | `mart_country_summary[run_date]` | One to many | Single |
| `Date[Date]` | `mart_country_skill_gap[run_date]` | One to many | Single |
| `Date[Date]` | `mart_country_coverage[run_date]` | One to many | Single |
| `Date[Date]` | `mart_country_reach[run_date]` | One to many | Single |
| `Date[Date]` | `mart_source_family[run_date]` | One to many | Single |
| `Date[Date]` | `mart_source_region[run_date]` | One to many | Single |
| `Date[Date]` | `mart_source_family_skill[run_date]` | One to many | Single |
| `Date[Date]` | `mart_source_country[run_date]` | One to many | Single |
| `Date[Date]` | `mart_job_mix[run_date]` | One to many | Single |
| `Date[Date]` | `fact_family_path[run_date]` | One to many | Single |
| `Date[Date]` | `fact_course_skill[run_date]` | One to many | Single |
| `Date[Date]` | `gate_results[run_date]` | One to many | Single |
| `Date[Date]` | `course_day[run_date]` | One to many | Single |

`gate_results` and `pipeline_run` both relate to `dim_source`, and both carry `run_date`, so both relate to the Date table as well: a selected day shows that day's gates and that day's sources. `published_manifest` is the one table with no relationship: it is the publish record, one row per published file with the run date it declares, and the health cards compare it with the stored days. `mart_job_mix` relates to its two dimensions. `stg_job`, `fact_job_skill` and `job_country` are job level, never published, and not part of this model; the measures that read them are in the folders marked as local-run measures and return blank without them.

### 2.3 The date table

One date table serves the whole report. It is a calculated table, so it is rebuilt with the model and cannot drift from the facts, and it holds only days that every history table has a row for: the first day is the newest of the tables' first days, the last is the newest stored run, one row each. A day stored only by the tables that existed at the time is not offered in the slicer, because it answers blank on every page that reads a table added later; the pages and the exports still hold those days. In a local run that loads `stg_job`, take the minimum and maximum over `stg_job[posted_at]` as well. One row per date, no gaps and no blank dates are the conditions Power BI checks before it will treat a table as a date table. The list of tables is generated from the history set, so a table added later moves the start forward by itself and the next run adds its own day: no reader can pick a date that returns an empty page.

```dax
Date =
VAR FirstDate =
    MAXX (
        {
            MIN ( course_day[run_date] ),
            MIN ( fact_course_skill[run_date] ),
            MIN ( fact_family_path[run_date] ),
            MIN ( gate_results[run_date] ),
            MIN ( mart_country_coverage[run_date] ),
            MIN ( mart_country_reach[run_date] ),
            MIN ( mart_country_skill_gap[run_date] ),
            MIN ( mart_country_summary[run_date] ),
            MIN ( mart_family_skill_gap[run_date] ),
            MIN ( mart_family_summary[run_date] ),
            MIN ( mart_job_mix[run_date] ),
            MIN ( mart_skill_gap[run_date] ),
            MIN ( mart_source_country[run_date] ),
            MIN ( mart_source_family[run_date] ),
            MIN ( mart_source_family_skill[run_date] ),
            MIN ( mart_source_region[run_date] ),
            MIN ( skill_daily[run_date] )
        },
        [Value]
    )
VAR LastDate = MAX ( skill_daily[run_date] )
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
    "Week", WEEKNUM ( [Date], 21 ),
    "Week Start", [Date] - WEEKDAY ( [Date], 2 ) + 1,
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

**Relate it.** `Date[Date]` one-to-many to `skill_daily[run_date]`, single direction (and, in a local run that loads `stg_job`, to `stg_job[posted_at]` as well). The column must be typed Date: a text date cannot be the many side of a date relationship. The sheet tab holds real dates, so no conversion is needed.

**Sort the names.** Two settings, both in Column tools, Sort by column: `Month Name` sorts by `Month`, and `Day Name` sorts by `Day of Week`. Without them a chart puts April first and Friday first. `Month Year` needs no setting: it is a date, so it sorts itself.

### 2.4 What is not published

`stg_job` and `fact_job_skill` carry posting text and are excluded from the repository by the job APIs' terms. Without a local run of `pipeline/run.py`, every measure that reads them returns blank. That is a missing table, not a broken measure: the checks in section 7 tell the two apart.

## 3. Rules that keep totals honest

### 3.1 One day at a time

The model keeps every stored day, not one snapshot: 16 tables are read from `data/history`, one block of rows per run date with `run_date` as the first column, and each is related to `Date[Date]`. A date filter therefore reaches the rows of that day. With no date selected the tables would hold every stored day at once, so every measure that reads one of them is pinned to the day in context: 74 of the 169 measures in this query are written to `dashboard/measures.dax` as `VAR _asof = [Run Date] RETURN CALCULATE(<the expression below>, 'Date'[Date] = _asof)`. `[Run Date]` is the selected date, or the newest stored run when nothing is selected, so a page with no date filter shows the latest day and never the sum of every day. Three measures keep their plain form because they mean to span days: `[Runs Recorded]`, `[Runs Not Comparable]` and `[Skill Share Change]`. The text below is the authored expression, without the wrapper.

### 3.2 One total

`[Total Jobs]` is the authoritative count of current postings: `SUM(mart_family_summary[jobs_all_sources])`, **23,288** on the 23 Dec 2026 run. Every other total either is this measure or is checked against it: `[Market Jobs]` is the same measure with the role family filter removed and is the denominator of every market-wide share; `[Coverage Jobs]` (country coverage table) and `[Job Rows]` (row count of `stg_job`, local runs only) must equal it, and `pipeline/verify_model.py` fails the run when they do not. A card that shows a posting total must use `[Total Jobs]`; no visual sums a column of a skill table to get one.

### 3.2 Columns that must never be summed

A posting names several skills, so it sits in several skill rows. The skill tables count each skill separately, which makes the column right on a row and wrong as a total. The measures that read these columns (`[Skill Job Count]`, `[Family Skill Jobs]`, `[Country Skill Jobs]`) return blank unless exactly one skill is in context, so a total row shows nothing instead of a wrong number. `[Skill Mentions]` is the one place a sum is allowed, and it is named as mentions (skill and posting pairs), never as postings.

| Column | Sum of its rows | The true total | Why it is wrong to add |
|---|---|---|---|
| `mart_skill_gap[jobs]` | 221,422 | 23,288 postings | one posting counts once for every skill it names (9.5 on average) |
| `mart_family_skill_gap[jobs]` | 221,422 | 23,288 postings | same reason, inside each role family |
| `mart_country_skill_gap[jobs]` | 192,932 | 20,734 placed postings | same reason, inside each country |
| `mart_skill_gap[courses]`, `mart_family_skill_gap[courses]`, `mart_country_skill_gap[courses]` | 7,539 (market table) | 8,053 courses | one course teaches several skills; the table counts it once per skill (7,539 course and skill pairs) |
| `mart_skill_gap[denominator_jobs]`, `[denominator_courses]` | 4,215,128 | 23,288 | a constant repeated on every row (181 rows) |
| `family_jobs`, `country_jobs` | repeated per skill | the family or country total | a constant repeated on every skill row of that family or country |
| `mart_country_reach[listed_country_mentions]` | 14,270 | n/a | a posting that lists several countries is counted in each |
| every `*_share`, `demand_share`, `supply_share`, `gap_index` | n/a | n/a | rates: neither the sum nor the average of rows is a rate of the whole |

The courses total has one more trap: count `course_key` in `stg_course` (one row per course, 8,053). `fact_course_skill` has 7,539 rows because it repeats a course once per skill it teaches; its distinct `course_key` count is 4,586, the courses that teach at least one tracked skill (`[Published Courses Teaching a Skill]`).

### 3.3 Denominators are in the names

| Column or measure | Denominator | Value |
|---|---|---|
| `mart_skill_gap[demand_share]`, `[Demand Share]` | all current postings | 23,288 |
| `mart_country_summary[share_of_all_jobs]`, `[Country Share of All Jobs]` | all current postings | 23,288 |
| `mart_country_summary[share_of_placed_jobs]`, `[Country Share of Placed Jobs]` | postings placed in one country | 20,734 |
| `mart_family_summary[share_of_unfiltered_feed]`, `[Family Share of Feed]` | postings from unfiltered feeds | 18,738 |
| `mart_family_summary[share_of_himalayas_feed]`, `[Family Share of Himalayas Feed]` | the Himalayas unfiltered feed | 1,347 |
| `mart_family_skill_gap[demand_share]`, `[Family Demand Share]` | the family's postings | `[Total Jobs]` in that family |
| `mart_skill_gap[supply_share]`, `[Supply Share]` | all courses | 8,053 |

`jobs_all_sources` is the only family column that sums to the total (23,288). `jobs_unfiltered_feed` (18,738) is a subset, kept apart because the keyword sources would otherwise decide which family looks biggest. `[Total Jobs]` is the one canonical total; the other denominators are named and never mixed in one visual.

### 3.4 The gap index and its 0.005 floor

`gap_index = demand_share / max(supply_share, 0.005)`. The floor, `[Gap Floor]`, is 0.5% of the catalogue (40 courses). It does two things: a skill with no course would divide by zero, and a skill with one or two courses would otherwise score an enormous index from a tiny supply. Below the floor, every skill is treated as if 40 courses taught it. On this run 143 of 181 skills sit under the floor (38 have no course at all), so their index is demand share times 200 and the ranking among them follows demand alone. The index is a ratio of shares, not a count of anything: it has no unit and cannot be added.

Where the index is shown:

| Page | Column | Measure |
|---|---|---|
| Market, gap analysis | `mart_skill_gap[gap_index]` | `[Gap Index]` |
| Role family pages | `mart_family_skill_gap[gap_index]` (the family's own demand share) | `[Family Gap Index]` |
| Country pages | `mart_country_skill_gap[gap_index]` (the country's own demand share) | `[Country Gap Index]` |

A family or country page never averages the skill-level index. The three tables use different demand shares, so an average would mix denominators; each measure reads one mart row and returns blank when more than one skill or group is in context.

**The three indexes are not comparable with each other.** The market index divides market demand by market supply. A family or country index divides that family's or country's OWN demand share by the SAME market-wide supply share (courses are not family or country specific). So a family index of 3.0 and a market index of 3.0 do not mean the same thing; compare skills inside one view, never across views. The floor (0.5% of courses) applies in all three. `[Gap Index Basis]` returns a text that says which one is in context.

**Country coverage.** `mart_country_skill_gap` holds only the 33 countries with 30 or more placed postings. Other countries (Egypt has 0) have no skill rows, so skill measures are blank for them. `[Country Skill Threshold]` holds the 30 and `[Country Skill Coverage]` says whether the selected country is inside it.

**Course supply and filters.** Supply counts free and paid entries. For historical comparisons use [Supply Share] with the date and skill dimensions. For a provider comparison on the published date, select one skill and use mart_course_provider[provider] or dim_catalog[source]. Historical provider splits and filtered multi-skill totals return blank because no dated provider breakdown is published. The skill mart columns always describe all catalogs.

**Which course figures are market-wide and which are per-course.** `stg_course` carries the providers on the publish switch only, so a figure counted from its rows is a published-row figure, not a market total: `[Published Courses Teaching a Skill]` (scoped by `dim_course[metadata_published] = 1`), `[Published Courses Teaching Nothing]`, and any visual that lists course titles from it. `dim_course` carries a row for every course key so the two facts resolve, with the attributes blanked and `metadata_published` = 0 where a provider may not publish them: filter that column before showing a title, or the list shows blank ones. The skill bridge spans all sources. Without provider filters, `[Course-Skill Links]`, `[Skill Course Count]`, `[Course Skill Matches]`, `[Supply Share]` and `[Catalogue Depth]` are market-wide. Path measures cover only publishable MIT listings. The market figures from the four provider aggregates (`mart_course_provider`, `mart_course_level`, `mart_course_hours`, `mart_course_provider_skill`), which carry every source at provider and skill level only: `[Courses]`, `[Free Courses]`, `[Avg Hours]`, `[Median Hours Band]`, `[Certificate Share]`, `[Beginner Share]`, `[Courses In Skill Scope]`, `[Provider Share]`, `[Top Provider]`, `[Catalog Share]`, `[Top Catalog Share]`, `[Courses Updated Recently]`.

**Posting-country mentions.** `mart_country_reach[listed_country_mentions]` counts a posting once for every country it lists. Only `single_jobs` adds up to a posting count (20,734 of 23,288). `single_jobs + listed_country_mentions` (35,004) is not a posting count and no total may add them.

### 3.5 Column types in the exports

Typed once at export (`pipeline/export_types.py`) and checked on the files: `skill_id` is a whole number everywhere; `run_date`, `collected_at` and `last_modified` are dates (`YYYY-MM-DD`; `last_modified` is the UTC calendar day); `duration_hours`, `rating`, `price_usd` and `popularity` are plain decimals with an empty cell for unknown; `language` is the two-letter code (`en-us` and `en` are both `en`). `stg_course[level]` is one scale and `level_raw` keeps the source label:

| `level` | Source labels |
|---|---|
| Beginner | beginner, High School |
| Intermediate | intermediate, Undergraduate |
| Advanced | advanced, Graduate |
| Not stated | blank, Non-Credit |

A label that lists several rungs ("beginner, intermediate") takes the lowest, where the course starts.

## 4. The query that builds every measure

### 4.1 Run it once

1. Open the report in Power BI Desktop and switch to **DAX query view** (View ribbon, or the DAX query view button next to the model view).
2. Paste the query from 3.2 into a new query and press **Run**. It returns one row: every measure, every value, in the current filter context.
3. Press **Update model**. Power BI writes every `DEFINE MEASURE` into the model, all of them on the `Measures` table, in one step.
4. Close the query without saving changes to the query text, and check the model view: the measures are there, grouped by folder.

`DEFINE MEASURE` is what makes this a build step rather than a copy and paste: the query is both the definition and the evaluation, so what you see on screen is exactly what the model receives.

### 4.2 The query

```dax
DEFINE
    // 0 Model · Current postings, duplicates removed: the one authoritative total. Follows the role family and job source slicers (mart_source_family). With a country selected it is that country's placed postings, and blank if a family or source is also selected, because no table holds those combinations. Equals mart_family_summary[jobs_all_sources] in every family (checked)
    MEASURE 'Measures'[Total Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(ISCROSSFILTERED(dim_country), IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_source), BLANK(), SUM(mart_country_summary[jobs])), SUM(mart_source_family[jobs])), 'Date'[Date] = _asof)
    // 0 Model · Total Jobs with every slicer removed (family, source, country, region): the denominator of every market-wide share
    MEASURE 'Measures'[Market Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_source_family[jobs]), REMOVEFILTERS(mart_source_family), REMOVEFILTERS(mart_family_summary), REMOVEFILTERS(dim_role_family), REMOVEFILTERS(dim_source), REMOVEFILTERS(dim_country), REMOVEFILTERS(dim_country_region), REMOVEFILTERS(dim_source_region), REMOVEFILTERS(mart_country_summary), 'Date'[Date] = _asof)
    // 0 Model · Says why a skill or total measure is blank: the slicer combination has no table behind it
    MEASURE 'Measures'[Scope Note] =
        SWITCH(TRUE(), ISCROSSFILTERED(dim_source) && ISCROSSFILTERED(dim_country), "No source by country table is published", ISCROSSFILTERED(dim_source), "Skill counts do not follow the job source slicer: no source by skill table is published", ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "No role family by country table is published", ISCROSSFILTERED(dim_country), "Country skill counts cover only the countries with 30 or more placed postings", BLANK())
    // 0 Model · Says which gap index is in context. The market index divides market demand by market supply. A family or country index divides LOCAL demand (that family or country) by the SAME market-wide supply, so a family or country index is not comparable with the market one. Supply is floored at Gap Floor (0.5% of courses) in all of them
    MEASURE 'Measures'[Gap Index Basis] =
        SWITCH(TRUE(), ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "Not available: no family by country table", ISCROSSFILTERED(dim_country), "Country demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), ISCROSSFILTERED(dim_role_family), "Family demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), "Market demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"))
    // 8 Countries · Label for job mix visuals: mart_job_mix holds source kind, employment type and work mode only, so family, country, region and single-source slicers do not change it. Shows a warning when one is applied
    MEASURE 'Measures'[Job Mix Scope] =
        IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_country) || ISCROSSFILTERED(dim_source), "Job mix is market-wide: it has no source, country or family column, so those slicers do not apply", BLANK())
    // 0 Model · Lowest supply share the gap index divides by, so a skill with no course still gets a finite index
    MEASURE 'Measures'[Gap Floor] =
        0.005
    // 0 Model · The run date manifest.json declares: the day Power BI is actually reading, which is not always the day the warehouse holds
    MEASURE 'Measures'[Published Run Date] =
        MAX(published_manifest[run_date])
    // 0 Model · Tables the manifest lists, one row per published file: fewer than the model expects means a file never arrived
    MEASURE 'Measures'[Published Tables] =
        COUNTROWS(published_manifest)
    // 0 Model · Rows the manifest declares across every published table
    MEASURE 'Measures'[Published Rows] =
        SUM(published_manifest[rows])
    // 0 Model · Published tables the manifest declares with no rows: a half-written day, which would otherwise load as a smaller report instead of an error
    MEASURE 'Measures'[Empty Published Tables] =
        COUNTROWS(FILTER(published_manifest, published_manifest[rows] = 0))
    // 0 Model · Days between the run date the published files declare and the newest run the model holds: above zero means Power BI is reading an older day than the warehouse
    MEASURE 'Measures'[Stale Days] =
        DATEDIFF([Published Run Date], [Run Date], DAY)
    // 0 Model · Every course in the market: the provider summary's course counts added up, every source included. Not stg_course, which holds the MIT rows only, so a market total read from it would silently be an MIT total
    MEASURE 'Measures'[Courses] =
        SUM(mart_course_provider[courses])
    // 0 Model · Courses with no price: each provider's free share applied to its own course count and then added up, because the summary carries a share rather than a count
    MEASURE 'Measures'[Free Courses] =
        ROUND(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[free_share]), 0)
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
    // 0 Model · Named role families with any posting; the unclassified bucket is counted by [Unassigned Share]
    MEASURE 'Measures'[Role Families] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(mart_family_summary, mart_family_summary[jobs_all_sources] > 0 && mart_family_summary[role_family] <> "Other / unclassified")), 'Date'[Date] = _asof)
    // 0 Model · Families with enough postings to compare
    MEASURE 'Measures'[Role Families Ranked] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(mart_family_summary, mart_family_summary[jobs_unfiltered_feed] >= 30)), 'Date'[Date] = _asof)
    // 0 Model · Sources in the register
    MEASURE 'Measures'[Sources] =
        DISTINCTCOUNT(dim_source[source])
    // 0 Model · Sources that supply postings
    MEASURE 'Measures'[Job Sources] =
        CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "job")
    // 0 Model · Sources that supply catalogue items
    MEASURE 'Measures'[Course Sources] =
        CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "course")
    // 0 Model · Rows in this library, a check that it loaded whole
    MEASURE 'Measures'[Measures In Model] =
        COUNTROWS(Measures)
    // 1 Market · Postings that arrived through the unfiltered feed
    MEASURE 'Measures'[Feed Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_family_summary[jobs_unfiltered_feed]), 'Date'[Date] = _asof)
    // 1 Market · Unclassified postings as a share of the unfiltered feed only (denominator: Feed Jobs)
    MEASURE 'Measures'[Unclassified Share of Feed] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(mart_family_summary[jobs_unfiltered_feed]), mart_family_summary[role_family] = "Other / unclassified"), [Feed Jobs]), 'Date'[Date] = _asof)
    // 1 Market · Postings no role family claimed, as a share of all current postings (denominator: Market Jobs)
    MEASURE 'Measures'[Unassigned Share] =
        DIVIDE(CALCULATE([Total Jobs], dim_role_family[is_unclassified] = 1), [Market Jobs])
    // 1 Market · Postings that state annual pay in USD
    MEASURE 'Measures'[Salary Stated Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_family_summary[usd_salary_jobs]), 'Date'[Date] = _asof)
    // 1 Market · How much of the sample can speak about pay
    MEASURE 'Measures'[Salary Coverage %] =
        DIVIDE([Salary Stated Jobs], [Total Jobs])
    // 1 Market · Skill mentions per posting (a mention is one skill named by one posting)
    MEASURE 'Measures'[Skills per Posting] =
        DIVIDE([Skill Mentions], [Total Jobs])
    // 1 Market · Course and skill pairs the catalogue records
    MEASURE 'Measures'[Course-Skill Links] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_course_skill), 'Date'[Date] = _asof)
    // 1 Market · Average skills one course teaches
    MEASURE 'Measures'[Catalogue Depth] =
        DIVIDE([Course-Skill Links], [Courses])
    // 1 Market · Skill mentions behind the average tracked skill
    MEASURE 'Measures'[Postings per Skill] =
        DIVIDE([Skill Mentions], [Skills Tracked])
    // 0 Model · The day the report is answering for: the date selected on the Date table, or the newest stored run when no date is selected. The Date table holds only stored run dates, so every day a reader can pick has data and a day with no data cannot be picked; the selection is never swapped for another day's numbers. Every measure that reads a history table is pinned to it, so a date filter returns that day and a page with no date shows the latest day, never the sum of every stored day
    MEASURE 'Measures'[Run Date] =
        VAR Selected = MAX('Date'[Date]) RETURN Selected
    // 1 Market · Demand share of one skill on the day in context, read from the stored daily series (skill_daily) rather than from the mart snapshot. The one measure to use when the Date table is set to an earlier day or a range
    MEASURE 'Measures'[Stored Day Demand Share] =
        AVERAGE(skill_daily[demand_share])
    // 1 Market · The run date the report is answering for: the selected date, or the newest stored run (same as Run Date). Named for the header chip
    MEASURE 'Measures'[Last Run Date] =
        [Run Date]
    // 7 Health · Header chip text for the quality gates
    MEASURE 'Measures'[Gates Passed Text] =
        "Quality gates passed (" & [Gates Passed] & "/" & [Gates Run] & ")"
    // 7 Health · Header chip text for the run date
    MEASURE 'Measures'[Run Label] =
        "RUN · " & UPPER(FORMAT([Last Run Date], "DD MMM YYYY"))
    // 1 Market · Course catalogs that supplied items: the distinct sources in the provider summary
    MEASURE 'Measures'[Catalogs Collected] =
        DISTINCTCOUNT(mart_course_provider[source])
    // 1 Market · Share of all courses one catalog holds (denominator: Courses)
    MEASURE 'Measures'[Catalog Share] =
        DIVIDE([Courses], CALCULATE([Courses], REMOVEFILTERS(mart_course_provider[source]), REMOVEFILTERS(dim_source)))
    // 1 Market · Share of all current postings one source supplies (denominator: Market Jobs)
    MEASURE 'Measures'[Source Share of Jobs] =
        DIVIDE([Source Region Jobs], [Market Jobs])
    // 1 Market · Share of all current postings the two largest sources supply together
    MEASURE 'Measures'[Top Two Sources Share] =
        SUMX(TOPN(2, VALUES(dim_source[source]), [Source Region Jobs], DESC), [Source Share of Jobs])
    // 1 Market · Share of all current postings the largest source supplies (denominator: Market Jobs)
    MEASURE 'Measures'[Top Source Share] =
        DIVIDE(MAXX(VALUES(dim_source[source]), [Source Region Jobs]), [Market Jobs])
    // 1 Market · Share of all courses the largest catalog holds (denominator: Courses)
    MEASURE 'Measures'[Top Catalog Share] =
        DIVIDE(MAXX(VALUES(mart_course_provider[source]), [Courses]), CALCULATE([Courses], REMOVEFILTERS(mart_course_provider[source]), REMOVEFILTERS(dim_source)))
    // 1 Market · Postings with no annual USD pay stated
    MEASURE 'Measures'[Salary Not Stated Jobs] =
        [Total Jobs] - [Salary Stated Jobs]
    // 1 Market · Postings with no annual USD pay stated, as a share of all current postings
    MEASURE 'Measures'[Salary Not Stated Share] =
        1 - [Salary Coverage %]
    // 2 Families · Postings in the selected family, unfiltered feed
    MEASURE 'Measures'[Family Feed Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_family_summary[jobs_unfiltered_feed]), 'Date'[Date] = _asof)
    // 2 Families · Postings in the family including targeted queries
    MEASURE 'Measures'[Family Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_family_summary[jobs_all_sources]), 'Date'[Date] = _asof)
    // 2 Families · Share of the unfiltered feed the family holds
    MEASURE 'Measures'[Family Share of Feed] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Family Feed Jobs], CALCULATE([Family Feed Jobs], ALL(mart_family_summary[role_family]))), 'Date'[Date] = _asof)
    // 2 Families · How much targeted queries add to a family
    MEASURE 'Measures'[Targeted Inflation %] =
        DIVIDE([Family Jobs] - [Family Feed Jobs], [Family Jobs])
    // 2 Families · The family as one board sees it
    MEASURE 'Measures'[Family Himalayas Feed Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_family_summary[jobs_himalayas_feed]), 'Date'[Date] = _asof)
    // 2 Families · The family as a share of that one board
    MEASURE 'Measures'[Family Share of Himalayas Feed] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Family Himalayas Feed Jobs], CALCULATE([Family Himalayas Feed Jobs], ALL(mart_family_summary[role_family]))), 'Date'[Date] = _asof)
    // 2 Families · Points between the two feeds for the same family
    MEASURE 'Measures'[Family Share Gap] =
        ([Family Share of Feed] - [Family Share of Himalayas Feed]) * 100
    // 2 Families · Where the family sits by postings
    MEASURE 'Measures'[Family Rank] =
        VAR _asof = [Run Date] RETURN CALCULATE(RANKX(ALL(mart_family_summary[role_family]), [Family Feed Jobs], , DESC, DENSE), 'Date'[Date] = _asof)
    // 2 Families · Skills the family asks for
    MEASURE 'Measures'[Family Skills] =
        VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(mart_family_skill_gap[skill]), 'Date'[Date] = _asof)
    // 2 Families · Family postings that name the skill. Blank unless one skill is in context (counts across skills cannot be added)
    MEASURE 'Measures'[Family Skill Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(mart_family_skill_gap[skill_id]), SUM(mart_family_skill_gap[jobs])), 'Date'[Date] = _asof)
    // 2 Families · Share of the family's postings that name the skill (denominator is the family's Total Jobs)
    MEASURE 'Measures'[Family Demand Share] =
        DIVIDE([Family Skill Jobs], [Total Jobs])
    // 2 Families · Gap index of one skill inside one family, read from mart_family_skill_gap. Never an average of the skill-level index
    MEASURE 'Measures'[Family Gap Index] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(mart_family_skill_gap[skill_id]) && HASONEVALUE(mart_family_skill_gap[role_family]), MAX(mart_family_skill_gap[gap_index])), 'Date'[Date] = _asof)
    // 2 Families · How much more the family asks for this skill than every other family does: the skill share inside the family over the same skill's share of every other family, with this family taken out of the denominator. Above 1 means the family over-weights it, below 1 that the rest of the market asks for it more. Blank unless one family and one skill are in context
    MEASURE 'Measures'[Family Skill Lift] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(dim_role_family[role_family]) && HASONEVALUE(dim_skill[skill_id]), DIVIDE(DIVIDE(SUM(mart_family_skill_gap[jobs]), MAX(mart_family_skill_gap[family_jobs])), DIVIDE(CALCULATE(SUM(mart_family_skill_gap[jobs]), REMOVEFILTERS(dim_role_family)) - SUM(mart_family_skill_gap[jobs]), [Market Jobs] - MAX(mart_family_skill_gap[family_jobs])))), 'Date'[Date] = _asof)
    // 2 Families · Postings in one source that name one skill, which is how a source signature reads: pick a source, then read its skills. One block of rows per run date, so a date filter returns that day and a page with no date returns the newest stored day
    MEASURE 'Measures'[Source Skill Signature Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(mart_source_family_skill[skill_id]), SUM(mart_source_family_skill[jobs])), 'Date'[Date] = _asof)
    // 2 Families · The skill the family asks for most
    MEASURE 'Measures'[Family Top Skill] =
        VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(mart_family_skill_gap[skill]), [Family Demand Share], DESC), mart_family_skill_gap[skill], ", "), 'Date'[Date] = _asof)
    // 2 Families · The family with the most unfiltered postings
    MEASURE 'Measures'[Largest Family] =
        VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(mart_family_summary[role_family]), [Family Feed Jobs], DESC), mart_family_summary[role_family], ", "), 'Date'[Date] = _asof)
    // 3 Demand · Postings that name the skill, inside the slicers. Reads mart_family_skill_gap (follows the role family slicer; summed over all families it equals mart_skill_gap[jobs] for 181 of 181 skills) or mart_country_skill_gap when a country is selected. Blank unless exactly one skill is in context, because a posting names many skills and the counts cannot be added. Blank by design when a job source is selected, or a family and a country together: no table holds those combinations (see Scope Note)
    MEASURE 'Measures'[Skill Job Count] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(dim_skill[skill_id]) && NOT ISCROSSFILTERED(dim_source) && NOT (ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family)), IF(ISCROSSFILTERED(dim_country), SUM(mart_country_skill_gap[jobs]), SUM(mart_family_skill_gap[jobs]))), 'Date'[Date] = _asof)
    // 3 Demand · Skill and posting pairs. This is a count of mentions, never of postings
    MEASURE 'Measures'[Skill Mentions] =
        SUMX(VALUES(dim_skill[skill_id]), [Skill Job Count])
    // 3 Demand · Share of the postings in scope that name the skill (denominator is Total Jobs, so it is the family or country demand share when one is selected, and the market share when none is)
    MEASURE 'Measures'[Demand Share] =
        DIVIDE([Skill Job Count], [Total Jobs])
    // 3 Demand · Where the skill sits by postings
    MEASURE 'Measures'[Demand Rank] =
        RANKX(ALL(dim_skill[skill]), [Skill Job Count], , DESC, DENSE)
    // 3 Demand · Skills with enough postings to rank
    MEASURE 'Measures'[Skills Ranked] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30))
    // 3 Demand · Mentions of soft skills (pairs, not postings)
    MEASURE 'Measures'[Soft Skill Mentions] =
        SUMX(VALUES(dim_skill[skill_id]), CALCULATE([Skill Job Count], dim_skill[is_soft_skill] = 1))
    // 3 Demand · Soft skills as a share of every skill mention
    MEASURE 'Measures'[Soft Skill Share] =
        DIVIDE([Soft Skill Mentions], CALCULATE([Skill Mentions], ALL(dim_skill)))
    // 3 Demand · The most asked skill in the current filter
    MEASURE 'Measures'[Top Skill] =
        CONCATENATEX(TOPN(1, VALUES(dim_skill[skill]), [Skill Job Count], DESC), dim_skill[skill], ", ")
    // 4 Supply · Distinct catalog items with a skill mention. Provider and catalog filters require one skill on the published date
    MEASURE 'Measures'[Skill Course Count] =
        VAR _asof = [Run Date] RETURN CALCULATE(VAR _scoped = ISCROSSFILTERED(mart_course_provider) || ISFILTERED(dim_catalog) VAR _pairs = CALCULATETABLE(SUMMARIZE(mart_course_provider, mart_course_provider[source], mart_course_provider[provider]), KEEPFILTERS(TREATAS(VALUES(dim_catalog[source]), mart_course_provider[source]))) RETURN IF(_scoped, IF([Run Date] = [Published Run Date] && HASONEVALUE(dim_skill[skill_id]) && NOT ISEMPTY(_pairs), COALESCE(CALCULATE(SUM(mart_course_provider_skill[courses]), TREATAS(_pairs, mart_course_provider_skill[source], mart_course_provider_skill[provider])), 0)), IF(MAX(course_day[courses]) > 0, COALESCE(DISTINCTCOUNT(fact_course_skill[course_key]), 0))), 'Date'[Date] = _asof)
    // 4 Supply · Skill and course pairs in the current selection. Put it in a course list as a visual filter (is not blank) so that a skill slicer narrows the list: the skill filters fact_course_skill, the course row filters it too, and only courses that teach the skill keep a pair. Uses the normal one-to-many direction, no reverse filtering
    MEASURE 'Measures'[Course Skill Matches] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_course_skill), 'Date'[Date] = _asof)
    // 4 Supply · Courses that teach the selected skills, from the provider-by-skill summary: a skill filter reaches it through dim_skill. With no skill selected it falls back to Courses, because adding every skill's count would count one course once per skill
    MEASURE 'Measures'[Courses In Skill Scope] =
        IF(ISFILTERED(dim_skill) || ISCROSSFILTERED(dim_skill), SUM(mart_course_provider_skill[courses]), [Courses])
    // 4 Supply · Share of free and paid items with a skill mention, using the same run and provider selection
    MEASURE 'Measures'[Supply Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(VAR _scoped = ISCROSSFILTERED(mart_course_provider) || ISFILTERED(dim_catalog) VAR _base = IF(_scoped, CALCULATE([Courses], KEEPFILTERS(TREATAS(VALUES(dim_catalog[source]), mart_course_provider[source]))), MAX(course_day[courses])) RETURN DIVIDE([Skill Course Count], _base), 'Date'[Date] = _asof)
    // 4 Supply · Courses that state a length: the summary counts them per provider
    MEASURE 'Measures'[Courses With Hours] =
        SUM(mart_course_provider[hours_stated])
    // 4 Supply · How much of the catalogue states its length
    MEASURE 'Measures'[Hours Known %] =
        DIVIDE([Courses With Hours], [Courses])
    // 4 Supply · Average stated length, weighted by each provider's count of courses that state one, so a catalogue that publishes no duration cannot drag the average down. A blank provider average stays blank, never zero
    MEASURE 'Measures'[Avg Hours] =
        DIVIDE(SUMX(mart_course_provider, mart_course_provider[hours_stated] * mart_course_provider[hours_avg]), SUM(mart_course_provider[hours_stated]))
    // 4 Supply · The length band that holds the middle course: the histogram is walked from the shortest band until half of the courses with a stated length are counted, and that band's label is returned. A point median needs the per-course rows, which are MIT only, so the band is the honest market answer
    MEASURE 'Measures'[Median Hours Band] =
        VAR T = FILTER(VALUES(mart_course_hours[hours_bucket]), mart_course_hours[hours_bucket] <> "not stated") VAR Tab = ADDCOLUMNS(T, "@b", mart_course_hours[hours_bucket], "@o", CALCULATE(MIN(mart_course_hours[hours_order])), "@c", CALCULATE(SUM(mart_course_hours[courses]))) VAR Run = ADDCOLUMNS(Tab, "@run", SUMX(FILTER(Tab, [@o] <= EARLIER([@o])), [@c])) VAR Total = SUMX(Tab, [@c]) VAR Band = MINX(FILTER(Run, [@run] >= Total / 2), [@o]) RETURN MAXX(FILTER(Run, [@o] = Band), [@b])
    // 4 Supply · How much of the catalogue ends in a certificate: each provider's certificate share applied to its own course count, then divided by every course
    MEASURE 'Measures'[Certificate Share] =
        DIVIDE(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[certificate_share]), [Courses])
    // 4 Supply · Courses on the Beginner rung of the level scale, from the level mix, over every course at the same providers
    MEASURE 'Measures'[Beginner Share] =
        DIVIDE(CALCULATE(SUM(mart_course_level[courses]), mart_course_level[level] = "Beginner"), [Courses])
    // 4 Supply · How much of the catalogue one provider holds
    MEASURE 'Measures'[Provider Share] =
        DIVIDE([Courses], CALCULATE([Courses], ALL(mart_course_provider[provider])))
    // 4 Supply · The provider holding the most items
    MEASURE 'Measures'[Top Provider] =
        CONCATENATEX(TOPN(1, VALUES(mart_course_provider[provider]), [Courses], DESC), mart_course_provider[provider], ", ")
    // 4 Supply · Courses in the published per-course rows that name at least one tracked skill. The published rows are the providers on the publish switch, so this is not a market count: use Courses In Skill Scope for that
    MEASURE 'Measures'[Published Courses Teaching a Skill] =
        VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(fact_course_skill[course_key]), 'Date'[Date] = _asof, dim_course[metadata_published] = 1)
    // 4 Supply · Published per-course rows that name none of the tracked skills: the published row count minus the ones the skill bridge holds, both sides scoped to the rows whose attributes are published. It cannot go negative: on 2026-12-08 it did, because the two sides counted different universes
    MEASURE 'Measures'[Published Courses Teaching Nothing] =
        COUNTROWS(stg_course) - [Published Courses Teaching a Skill]
    // 4 Supply · Items touched in the last year: each provider's recent share applied to its own course count, then added up
    MEASURE 'Measures'[Courses Updated Recently] =
        ROUND(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[updated_recent_share]), 0)
    // 5 Gap · Demand share divided by supply share with a floor. Unavailable supply returns blank
    MEASURE 'Measures'[Gap Index] =
        VAR _share = [Supply Share] RETURN IF(NOT ISBLANK(_share), DIVIDE([Demand Share], MAX(_share, [Gap Floor])))
    // 5 Gap · Which corner of the scatter the skill sits in
    MEASURE 'Measures'[Gap Quadrant] =
        SWITCH(TRUE(), [Demand Share] >= 0.05 && [Supply Share] < 0.01, "High demand, low supply", [Demand Share] >= 0.05, "High demand, well supplied", [Supply Share] >= 0.05, "Low demand, oversupplied", "Low demand, low supply")
    // 5 Gap · Skills in the quadrant that needs action
    MEASURE 'Measures'[High Demand Low Supply] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Demand Share] >= 0.05 && [Supply Share] < 0.01))
    // 5 Gap · Skills asked for often and taught by nothing
    MEASURE 'Measures'[Uncovered Skills] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0))
    // 5 Gap · The ranked skill with the most postings and no course
    MEASURE 'Measures'[Top Uncovered Skill] =
        CONCATENATEX(TOPN(1, FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Skill Job Count], DESC), dim_skill[skill], ", ")
    // 5 Gap · Ranked skills whose share of courses is bigger than their share of postings
    MEASURE 'Measures'[Over-Represented Skills] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Supply Share] > [Demand Share]))
    // 5 Gap · Plain word for the gap index: No mentions, High above 15, Medium above 8, else Low
    MEASURE 'Measures'[Gap Signal] =
        SWITCH(TRUE(), [Skill Course Count] = 0, "No mentions", [Gap Index] > 15, "High", [Gap Index] > 8, "Medium", "Low")
    // 5 Gap · Fill colour for the gap signal cell
    MEASURE 'Measures'[Gap Signal Colour] =
        SWITCH([Gap Signal], "High", "#E6EFFD", "Medium", "#FFF4DC", "Low", "#EDF2FA", "#FFFFFF")
    // 5 Gap · 1 when the skill has a bigger share of courses than of postings
    MEASURE 'Measures'[Over-Represented Flag] =
        IF([Supply Share] > [Demand Share], 1, 0)
    // 5 Gap · How much of the sample the uncovered skills touch
    MEASURE 'Measures'[Uncovered Demand Share] =
        SUMX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Demand Share])
    // 5 Gap · Skills taught far more than they are asked for
    MEASURE 'Measures'[Oversupplied Skills] =
        COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Supply Share] >= 0.05 && [Demand Share] < 0.05))
    // 5 Gap · Family and skill pairs with almost no course
    MEASURE 'Measures'[Thin Coverage Skills] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(COUNTROWS(mart_family_skill_gap), mart_family_skill_gap[thin_coverage] = 1), 'Date'[Date] = _asof)
    // 5 Gap · Share of family and skill pairs that are thin
    MEASURE 'Measures'[Thin Coverage %] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Thin Coverage Skills], COUNTROWS(mart_family_skill_gap)), 'Date'[Date] = _asof)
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
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_family_path), 'Date'[Date] = _asof)
    // 6 Paths · Share of the top required skills the path covers, for ONE family. The path is one row per step, so the family's figure is the last step's running total; across several families this would read one family's value as if it were the whole, so use Average Coverage for that
    MEASURE 'Measures'[Path Coverage %] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_family_path[role_family]), DIVIDE(MAX(fact_family_path[covered_after]), MAX(fact_family_path[required]))), 'Date'[Date] = _asof)
    // 6 Paths · Listed hours along the path
    MEASURE 'Measures'[Path Hours] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_family_path[hours]), 'Date'[Date] = _asof)
    // 6 Paths · Required skills no course in the path adds, for ONE family (blank across several families, where it would report the best-covered family as if it were all of them)
    MEASURE 'Measures'[Path Missing Skills] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_family_path[role_family]), MAX(fact_family_path[required]) - MAX(fact_family_path[covered_after])), 'Date'[Date] = _asof)
    // 6 Paths · Families that have an ordered path
    MEASURE 'Measures'[Families With a Path] =
        VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(fact_family_path[role_family]), 'Date'[Date] = _asof)
    // 6 Paths · Coverage averaged across families
    MEASURE 'Measures'[Average Coverage] =
        VAR _asof = [Run Date] RETURN CALCULATE(AVERAGEX(VALUES(fact_family_path[role_family]), [Path Coverage %]), 'Date'[Date] = _asof)
    // 6 Paths · Listed hours averaged across families
    MEASURE 'Measures'[Average Path Hours] =
        VAR _asof = [Run Date] RETURN CALCULATE(AVERAGEX(VALUES(fact_family_path[role_family]), [Path Hours]), 'Date'[Date] = _asof)
    // 6 Paths · The family the catalogue serves best
    MEASURE 'Measures'[Best Covered Family] =
        VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(fact_family_path[role_family]), [Path Coverage %], DESC), fact_family_path[role_family], ", "), 'Date'[Date] = _asof)
    // 6 Paths · Where the family sits by coverage
    MEASURE 'Measures'[Coverage Rank] =
        VAR _asof = [Run Date] RETURN CALCULATE(RANKX(ALL(fact_family_path[role_family]), [Path Coverage %], , DESC, DENSE), 'Date'[Date] = _asof)
    // 6 Paths · How long one course in the path runs
    MEASURE 'Measures'[Hours per Step] =
        DIVIDE([Path Hours], [Path Steps])
    // 7 Health · Share of quality checks that passed
    MEASURE 'Measures'[Gate Pass Rate] =
        DIVIDE([Gates Passed], [Gates Run])
    // 7 Health · Checks that ran and passed in the latest run; a gate recorded as not checked or exempt is not a pass
    MEASURE 'Measures'[Gates Passed] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(gate_results, gate_results[passed] = 1 && NOT CONTAINSSTRING(gate_results[detail], "NOT CHECKED") && NOT CONTAINSSTRING(gate_results[detail], "EXEMPT"))), 'Date'[Date] = _asof)
    // 7 Health · Gates the run recorded as not checked or exempt: they cover nothing in that run
    MEASURE 'Measures'[Gates Not Checked] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(gate_results, CONTAINSSTRING(gate_results[detail], "NOT CHECKED") || CONTAINSSTRING(gate_results[detail], "EXEMPT"))), 'Date'[Date] = _asof)
    // 7 Health · Checks recorded in the latest run
    MEASURE 'Measures'[Gates Run] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(gate_results), 'Date'[Date] = _asof)
    // 7 Health · Sources that returned rows on the day in context
    MEASURE 'Measures'[Sources Reporting] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(pipeline_run), 'Date'[Date] = _asof)
    // 7 Health · Sources whose pull status is error on the day in context
    MEASURE 'Measures'[Sources In Error] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(pipeline_run, CONTAINSSTRING(pipeline_run[status], "error"))), 'Date'[Date] = _asof)
    // 7 Health · Sources cut off part way on the day in context (status partial:NNN); their rows are real but fewer
    MEASURE 'Measures'[Sources Partial] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(pipeline_run, CONTAINSSTRING(pipeline_run[status], "partial"))), 'Date'[Date] = _asof)
    // 7 Health · Rows kept after cleaning, on the day in context
    MEASURE 'Measures'[Records Clean] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(pipeline_run[records_clean]), 'Date'[Date] = _asof)
    // 7 Health · Rows returned before cleaning, on the day in context
    MEASURE 'Measures'[Records Raw] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(pipeline_run[records_raw]), 'Date'[Date] = _asof)
    // 7 Health · How much of what arrived survived cleaning
    MEASURE 'Measures'[Raw to Clean] =
        DIVIDE([Records Clean], [Records Raw])
    // 7 Health · Age of the pull for the day in context, in whole days, measured to today. pipeline_run records a run date, not a timestamp, so this is day-resolution by construction: an hours figure would overstate the age by up to a day
    MEASURE 'Measures'[Days Since Last Pull] =
        DATEDIFF(MAX(pipeline_run[run_date]), TODAY(), DAY)
    // 7 Health · One word on whether to trust the numbers
    MEASURE 'Measures'[Freshness Flag] =
        SWITCH(TRUE(), [Days Since Last Pull] > 3, "Stale", [Days Since Last Pull] > 1, "Check", "Fresh")
    // 7 Health · Run dates that are comparable: every job source pulled ok (run_quality = "full")
    MEASURE 'Measures'[Runs Recorded] =
        CALCULATE(DISTINCTCOUNT(skill_daily[run_date]), skill_daily[run_quality] = "full")
    // 7 Health · Run dates left out of the trend: a job source failed (degraded) or the day predates the quality flag (unknown)
    MEASURE 'Measures'[Runs Not Comparable] =
        CALCULATE(DISTINCTCOUNT(skill_daily[run_date]), skill_daily[run_quality] <> "full")
    // 7 Health · Day over day move in the selected skill, between two full days only; blank otherwise
    MEASURE 'Measures'[Skill Share Change] =
        VAR Today = CALCULATE(AVERAGE(skill_daily[demand_share]), skill_daily[run_quality] = "full") VAR Before = CALCULATE(AVERAGE(skill_daily[demand_share]), DATEADD('Date'[Date], -1, DAY), skill_daily[run_quality] = "full") RETURN IF(NOT ISBLANK(Today) && NOT ISBLANK(Before), Today - Before)
    // 8 Countries · Every current posting, placed or not, from the coverage table. Equals Market Jobs (gate and model check)
    MEASURE 'Measures'[Coverage Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_coverage[jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Postings that resolve to exactly one country
    MEASURE 'Measures'[Placed Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] <> "unresolved"), 'Date'[Date] = _asof)
    // 8 Countries · Postings no single country could be read from
    MEASURE 'Measures'[Unplaced Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] = "unresolved"), 'Date'[Date] = _asof)
    // 8 Countries · Postings that list several countries (cannot be placed in one)
    MEASURE 'Measures'[Several Countries Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[unresolved_reason] = "multiple_countries"), 'Date'[Date] = _asof)
    // 8 Countries · Unplaced postings that do not list several countries: a city, a region or no text
    MEASURE 'Measures'[Not Placeable Jobs] =
        [Unplaced Jobs] - [Several Countries Jobs]
    // 8 Countries · Postings that list several countries, as a share of all current postings (denominator: Market Jobs)
    MEASURE 'Measures'[Several Countries Share] =
        DIVIDE([Several Countries Jobs], [Market Jobs])
    // 8 Countries · Postings that cannot be placed and do not list several countries, as a share of all current postings
    MEASURE 'Measures'[Not Placeable Share] =
        DIVIDE([Not Placeable Jobs], [Market Jobs])
    // 8 Countries · Postings whose location text the lookup does not recognise
    MEASURE 'Measures'[Unrecognised Location Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[unresolved_reason] = "unrecognised"), 'Date'[Date] = _asof)
    // 8 Countries · How much of the sample the country map covers
    MEASURE 'Measures'[Placed Share] =
        DIVIDE([Placed Jobs], [Market Jobs])
    // 8 Countries · How much of the sample the country map leaves out
    MEASURE 'Measures'[Unplaced Share] =
        DIVIDE([Unplaced Jobs], [Market Jobs])
    // 8 Countries · Countries with at least one posting placed in them
    MEASURE 'Measures'[Countries Placed] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(mart_country_summary), 'Date'[Date] = _asof)
    // 8 Countries · Postings placed in the selected country
    MEASURE 'Measures'[Country Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_summary[jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Share of placed postings the country holds
    MEASURE 'Measures'[Country Share of Placed Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Country Jobs], CALCULATE([Country Jobs], ALL(mart_country_summary))), 'Date'[Date] = _asof)
    // 8 Countries · Share of all current postings the country holds
    MEASURE 'Measures'[Country Share of All Jobs] =
        DIVIDE([Country Jobs], [Market Jobs])
    // 8 Countries · Placed postings whose text names the country
    MEASURE 'Measures'[Named Country Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_summary[named_jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Placed postings read from a known city or place
    MEASURE 'Measures'[Place Country Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_summary[place_jobs]), 'Date'[Date] = _asof)
    // 8 Countries · How much of the placement rests on a named country
    MEASURE 'Measures'[Named Country Share] =
        DIVIDE([Named Country Jobs], [Country Jobs])
    // 8 Countries · The country with the most placed postings
    MEASURE 'Measures'[Top Country] =
        VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(mart_country_summary[country]), [Country Jobs], DESC), mart_country_summary[country], ", "), 'Date'[Date] = _asof)
    // 8 Countries · Share of placed postings the top country holds
    MEASURE 'Measures'[Top Country Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(MAXX(VALUES(mart_country_summary[country]), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary))), 'Date'[Date] = _asof)
    // 8 Countries · Share of placed postings the five largest countries hold
    MEASURE 'Measures'[Top Five Countries Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(SUMX(TOPN(5, VALUES(mart_country_summary[country]), [Country Jobs], DESC), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary))), 'Date'[Date] = _asof)
    // 8 Countries · Postings placed in the country, from the reach table
    MEASURE 'Measures'[Single Country Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_reach[single_jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Posting and country mentions: a posting that lists n countries is counted n times. Only Single Country Jobs adds up to a real posting count (20,734 of 23,288). Single plus listed (35,004) is NOT a posting count and no total may add them
    MEASURE 'Measures'[Listed Country Mentions] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_country_reach[listed_country_mentions]), 'Date'[Date] = _asof)
    // 8 Countries · Countries named by any posting, alone or in a list
    MEASURE 'Measures'[Countries Reached] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] + mart_country_reach[listed_country_mentions] > 0)), 'Date'[Date] = _asof)
    // 8 Countries · Countries that appear only inside multi-country postings
    MEASURE 'Measures'[Countries Listed Only] =
        VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] = 0 && mart_country_reach[listed_country_mentions] > 0)), 'Date'[Date] = _asof)
    // 8 Countries · Listed mentions per posting placed in the country (a ratio of mentions to postings, not a share of postings, and not a share of anything that adds the two)
    MEASURE 'Measures'[Listed to Single Ratio] =
        DIVIDE([Listed Country Mentions], [Single Country Jobs])
    // 8 Countries · Placed postings a country needs before it gets a skill comparison (mart_country_skill_gap covers only countries at or above it)
    MEASURE 'Measures'[Country Skill Threshold] =
        30
    // 8 Countries · Says whether the selected country is inside the skill-comparison threshold, and reads below it when the country has too few placed postings to compare
    MEASURE 'Measures'[Country Skill Coverage] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(ISCROSSFILTERED(dim_country), IF(COUNTROWS(mart_country_skill_gap) > 0, "Inside: " & [Country Skill Threshold] & " or more placed postings, skill comparison available", "Below the " & [Country Skill Threshold] & " posting threshold: no skill comparison for this selection")), 'Date'[Date] = _asof)
    // 8 Countries · Countries with enough postings for a skill comparison
    MEASURE 'Measures'[Countries Ranked] =
        VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(mart_country_skill_gap[country]), 'Date'[Date] = _asof)
    // 8 Countries · Postings in the country that name the skill. Blank unless one skill is in context
    MEASURE 'Measures'[Country Skill Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(mart_country_skill_gap[skill_id]), SUM(mart_country_skill_gap[jobs])), 'Date'[Date] = _asof)
    // 8 Countries · Share of the country's placed postings that name the skill
    MEASURE 'Measures'[Country Skill Demand] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Country Skill Jobs], MAX(mart_country_skill_gap[country_jobs])), 'Date'[Date] = _asof)
    // 8 Countries · Gap index of one skill in one country, read from mart_country_skill_gap. Never an average of the skill-level index
    MEASURE 'Measures'[Country Gap Index] =
        VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(mart_country_skill_gap[skill_id]) && HASONEVALUE(mart_country_skill_gap[country_iso2]), MAX(mart_country_skill_gap[gap_index])), 'Date'[Date] = _asof)
    // 8 Countries · Country gap weighted by how often the skill is asked for there
    MEASURE 'Measures'[Country Priority Score] =
        [Country Skill Demand] * [Country Gap Index]
    // 8 Countries · The skill with the highest priority score in the selected country
    MEASURE 'Measures'[Country Top Gap Skill] =
        VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(mart_country_skill_gap[skill]), [Country Priority Score], DESC), mart_country_skill_gap[skill], ", "), 'Date'[Date] = _asof)
    // 8 Countries · Country and skill pairs that almost no course teaches
    MEASURE 'Measures'[Country Thin Skills] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(COUNTROWS(mart_country_skill_gap), mart_country_skill_gap[thin_coverage] = 1), 'Date'[Date] = _asof)
    // 8 Countries · Current postings from the remote-first boards
    MEASURE 'Measures'[Board Jobs Remote] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "remote_board"), 'Date'[Date] = _asof)
    // 8 Countries · Current postings from employer career boards
    MEASURE 'Measures'[Board Jobs Company] =
        VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "company_board"), 'Date'[Date] = _asof)
    // 8 Countries · How much of the sample states remote, hybrid or onsite
    MEASURE 'Measures'[Work Mode Stated Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown"), SUM(mart_job_mix[jobs])), 'Date'[Date] = _asof)
    // 8 Countries · Remote postings among those that state a work mode
    MEASURE 'Measures'[Remote Share of Stated] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] = "remote"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown")), 'Date'[Date] = _asof)
    // 8 Countries · How much of the sample states an employment type
    MEASURE 'Measures'[Employment Stated Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown"), SUM(mart_job_mix[jobs])), 'Date'[Date] = _asof)
    // 8 Countries · Full time postings among those that state a type
    MEASURE 'Measures'[Full Time Share of Stated] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] = "full_time"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown")), 'Date'[Date] = _asof)
    // 8 Countries · Postings by source and region group
    MEASURE 'Measures'[Source Region Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_source_region[jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Share of a source's postings in the region group
    MEASURE 'Measures'[Source Region Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Source Region Jobs], CALCULATE([Source Region Jobs], ALL(mart_source_region[region_group]))), 'Date'[Date] = _asof)
    // 8 Countries · Postings by source and role family
    MEASURE 'Measures'[Source Family Jobs] =
        VAR _asof = [Run Date] RETURN CALCULATE(SUM(mart_source_family[jobs]), 'Date'[Date] = _asof)
    // 8 Countries · Share of a source's postings in the role family
    MEASURE 'Measures'[Source Family Share] =
        VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Source Family Jobs], CALCULATE([Source Family Jobs], ALL(mart_source_family[role_family]))), 'Date'[Date] = _asof)
EVALUATE
ROW(
    "Total Jobs", [Total Jobs], "Market Jobs", [Market Jobs], "Scope Note", [Scope Note],
    "Gap Index Basis", [Gap Index Basis], "Job Mix Scope", [Job Mix Scope], "Gap Floor",
    [Gap Floor], "Published Run Date", [Published Run Date], "Published Tables",
    [Published Tables], "Published Rows", [Published Rows], "Empty Published Tables",
    [Empty Published Tables], "Stale Days", [Stale Days], "Courses", [Courses], "Free Courses",
    [Free Courses], "Free Share", [Free Share], "Skills Tracked", [Skills Tracked],
    "Skill Families", [Skill Families], "Soft Skills", [Soft Skills], "Role Families",
    [Role Families], "Role Families Ranked", [Role Families Ranked], "Sources", [Sources],
    "Job Sources", [Job Sources], "Course Sources", [Course Sources], "Measures In Model",
    [Measures In Model], "Feed Jobs", [Feed Jobs], "Unclassified Share of Feed",
    [Unclassified Share of Feed], "Unassigned Share", [Unassigned Share], "Salary Stated Jobs",
    [Salary Stated Jobs], "Salary Coverage %", [Salary Coverage %], "Skills per Posting",
    [Skills per Posting], "Course-Skill Links", [Course-Skill Links], "Catalogue Depth",
    [Catalogue Depth], "Postings per Skill", [Postings per Skill], "Run Date", [Run Date],
    "Stored Day Demand Share", [Stored Day Demand Share], "Last Run Date", [Last Run Date],
    "Gates Passed Text", [Gates Passed Text], "Run Label", [Run Label], "Catalogs Collected",
    [Catalogs Collected], "Catalog Share", [Catalog Share], "Source Share of Jobs",
    [Source Share of Jobs], "Top Two Sources Share", [Top Two Sources Share],
    "Top Source Share", [Top Source Share], "Top Catalog Share", [Top Catalog Share],
    "Salary Not Stated Jobs", [Salary Not Stated Jobs], "Salary Not Stated Share",
    [Salary Not Stated Share], "Family Feed Jobs", [Family Feed Jobs], "Family Jobs",
    [Family Jobs], "Family Share of Feed", [Family Share of Feed], "Targeted Inflation %",
    [Targeted Inflation %], "Family Himalayas Feed Jobs", [Family Himalayas Feed Jobs],
    "Family Share of Himalayas Feed", [Family Share of Himalayas Feed], "Family Share Gap",
    [Family Share Gap], "Family Rank", [Family Rank], "Family Skills", [Family Skills],
    "Family Skill Jobs", [Family Skill Jobs], "Family Demand Share", [Family Demand Share],
    "Family Gap Index", [Family Gap Index], "Family Skill Lift", [Family Skill Lift],
    "Source Skill Signature Jobs", [Source Skill Signature Jobs], "Family Top Skill",
    [Family Top Skill], "Largest Family", [Largest Family], "Skill Job Count",
    [Skill Job Count], "Skill Mentions", [Skill Mentions], "Demand Share", [Demand Share],
    "Demand Rank", [Demand Rank], "Skills Ranked", [Skills Ranked], "Soft Skill Mentions",
    [Soft Skill Mentions], "Soft Skill Share", [Soft Skill Share], "Top Skill", [Top Skill],
    "Skill Course Count", [Skill Course Count], "Course Skill Matches", [Course Skill Matches],
    "Courses In Skill Scope", [Courses In Skill Scope], "Supply Share", [Supply Share],
    "Courses With Hours", [Courses With Hours], "Hours Known %", [Hours Known %], "Avg Hours",
    [Avg Hours], "Median Hours Band", [Median Hours Band], "Certificate Share",
    [Certificate Share], "Beginner Share", [Beginner Share], "Provider Share",
    [Provider Share], "Top Provider", [Top Provider], "Published Courses Teaching a Skill",
    [Published Courses Teaching a Skill], "Published Courses Teaching Nothing",
    [Published Courses Teaching Nothing], "Courses Updated Recently",
    [Courses Updated Recently], "Gap Index", [Gap Index], "Gap Quadrant", [Gap Quadrant],
    "High Demand Low Supply", [High Demand Low Supply], "Uncovered Skills", [Uncovered Skills],
    "Top Uncovered Skill", [Top Uncovered Skill], "Over-Represented Skills",
    [Over-Represented Skills], "Gap Signal", [Gap Signal], "Gap Signal Colour",
    [Gap Signal Colour], "Over-Represented Flag", [Over-Represented Flag],
    "Uncovered Demand Share", [Uncovered Demand Share], "Oversupplied Skills",
    [Oversupplied Skills], "Thin Coverage Skills", [Thin Coverage Skills], "Thin Coverage %",
    [Thin Coverage %], "Taught But Not Asked", [Taught But Not Asked], "Median Gap Index",
    [Median Gap Index], "Priority Score", [Priority Score], "Path Steps", [Path Steps],
    "Path Coverage %", [Path Coverage %], "Path Hours", [Path Hours], "Path Missing Skills",
    [Path Missing Skills], "Families With a Path", [Families With a Path], "Average Coverage",
    [Average Coverage], "Average Path Hours", [Average Path Hours], "Best Covered Family",
    [Best Covered Family], "Coverage Rank", [Coverage Rank], "Hours per Step",
    [Hours per Step], "Gate Pass Rate", [Gate Pass Rate], "Gates Passed", [Gates Passed],
    "Gates Not Checked", [Gates Not Checked], "Gates Run", [Gates Run], "Sources Reporting",
    [Sources Reporting], "Sources In Error", [Sources In Error], "Sources Partial",
    [Sources Partial], "Records Clean", [Records Clean], "Records Raw", [Records Raw],
    "Raw to Clean", [Raw to Clean], "Days Since Last Pull", [Days Since Last Pull],
    "Freshness Flag", [Freshness Flag], "Runs Recorded", [Runs Recorded],
    "Runs Not Comparable", [Runs Not Comparable], "Skill Share Change", [Skill Share Change],
    "Coverage Jobs", [Coverage Jobs], "Placed Jobs", [Placed Jobs], "Unplaced Jobs",
    [Unplaced Jobs], "Several Countries Jobs", [Several Countries Jobs], "Not Placeable Jobs",
    [Not Placeable Jobs], "Several Countries Share", [Several Countries Share],
    "Not Placeable Share", [Not Placeable Share], "Unrecognised Location Jobs",
    [Unrecognised Location Jobs], "Placed Share", [Placed Share], "Unplaced Share",
    [Unplaced Share], "Countries Placed", [Countries Placed], "Country Jobs", [Country Jobs],
    "Country Share of Placed Jobs", [Country Share of Placed Jobs],
    "Country Share of All Jobs", [Country Share of All Jobs], "Named Country Jobs",
    [Named Country Jobs], "Place Country Jobs", [Place Country Jobs], "Named Country Share",
    [Named Country Share], "Top Country", [Top Country], "Top Country Share",
    [Top Country Share], "Top Five Countries Share", [Top Five Countries Share],
    "Single Country Jobs", [Single Country Jobs], "Listed Country Mentions",
    [Listed Country Mentions], "Countries Reached", [Countries Reached],
    "Countries Listed Only", [Countries Listed Only], "Listed to Single Ratio",
    [Listed to Single Ratio], "Country Skill Threshold", [Country Skill Threshold],
    "Country Skill Coverage", [Country Skill Coverage], "Countries Ranked", [Countries Ranked],
    "Country Skill Jobs", [Country Skill Jobs], "Country Skill Demand", [Country Skill Demand],
    "Country Gap Index", [Country Gap Index], "Country Priority Score",
    [Country Priority Score], "Country Top Gap Skill", [Country Top Gap Skill],
    "Country Thin Skills", [Country Thin Skills], "Board Jobs Remote", [Board Jobs Remote],
    "Board Jobs Company", [Board Jobs Company], "Work Mode Stated Share",
    [Work Mode Stated Share], "Remote Share of Stated", [Remote Share of Stated],
    "Employment Stated Share", [Employment Stated Share], "Full Time Share of Stated",
    [Full Time Share of Stated], "Source Region Jobs", [Source Region Jobs],
    "Source Region Share", [Source Region Share], "Source Family Jobs", [Source Family Jobs],
    "Source Family Share", [Source Family Share]
)
```

### 4.3 What you should see

One row, one column per measure, in the order of section 6. A value or a blank in every cell. A blank means the current filter context has no rows for that measure, not that the measure is wrong: check it against the table it reads before you change anything.

### 4.4 Without DAX query view

If your build of Power BI Desktop has no DAX query view, you have two other routes to the same model:

- **DAX Studio**: connect to the file, open *Advanced > Define Measures*, paste the `DEFINE MEASURE` lines without the `EVALUATE` block, and execute. DAX Studio writes them to the model.
- **By hand**: every line of `dashboard/measures.dax` is one complete measure, `Name = expression`. Paste one into the formula bar with the `Measures` table selected, press Enter, and repeat. Slower, and the only route that works in every version.

## 5. The table named Measures

### 5.1 Why a table, not just measures

Measures have to live on a table, and putting all of them on one named table buys three things: one place to look in the model, a table a reader can filter and search by what a measure answers, and a stable home that survives a refresh and a rename.

The catalogue below is that table. It holds the name, the page it belongs to, its format and the question it answers. The expression itself lives in the model, where Power BI keeps it.

### 5.2 The query

Run it in DAX query view, then **Update model**. Rename the resulting table `Measures` if Power BI names it `Table`; the measures from section 4 attach to it either way.

```dax
EVALUATE
DATATABLE(
    "Measure", STRING,
    "Page", STRING,
    "Format", STRING,
    "What it answers", STRING,
    {
            { "Total Jobs", "0 Model", "#,##0", "Current postings, duplicates removed: the one authoritative total. Follows the role family and job source slicers (mart_source_family). With a country selected it is that country's placed postings, and blank if a family or source is also selected, because no table holds those combinations. Equals mart_family_summary[jobs_all_sources] in every family (checked)" },
            { "Market Jobs", "0 Model", "#,##0", "Total Jobs with every slicer removed (family, source, country, region): the denominator of every market-wide share" },
            { "Scope Note", "0 Model", "", "Says why a skill or total measure is blank: the slicer combination has no table behind it" },
            { "Gap Index Basis", "0 Model", "", "Says which gap index is in context. The market index divides market demand by market supply. A family or country index divides LOCAL demand (that family or country) by the SAME market-wide supply, so a family or country index is not comparable with the market one. Supply is floored at Gap Floor (0.5% of courses) in all of them" },
            { "Job Mix Scope", "8 Countries", "", "Label for job mix visuals: mart_job_mix holds source kind, employment type and work mode only, so family, country, region and single-source slicers do not change it. Shows a warning when one is applied" },
            { "Gap Floor", "0 Model", "0.0%", "Lowest supply share the gap index divides by, so a skill with no course still gets a finite index" },
            { "Published Run Date", "0 Model", "dd mmm yyyy", "The run date manifest.json declares: the day Power BI is actually reading, which is not always the day the warehouse holds" },
            { "Published Tables", "0 Model", "#,##0", "Tables the manifest lists, one row per published file: fewer than the model expects means a file never arrived" },
            { "Published Rows", "0 Model", "#,##0", "Rows the manifest declares across every published table" },
            { "Empty Published Tables", "0 Model", "#,##0", "Published tables the manifest declares with no rows: a half-written day, which would otherwise load as a smaller report instead of an error" },
            { "Stale Days", "0 Model", "#,##0", "Days between the run date the published files declare and the newest run the model holds: above zero means Power BI is reading an older day than the warehouse" },
            { "Courses", "0 Model", "#,##0", "Every course in the market: the provider summary's course counts added up, every source included. Not stg_course, which holds the MIT rows only, so a market total read from it would silently be an MIT total" },
            { "Free Courses", "0 Model", "#,##0", "Courses with no price: each provider's free share applied to its own course count and then added up, because the summary carries a share rather than a count" },
            { "Free Share", "0 Model", "0.0%", "How much of the catalogue is free" },
            { "Skills Tracked", "0 Model", "#,##0", "Distinct skills the dictionary holds" },
            { "Skill Families", "0 Model", "#,##0", "Skill groupings in the dictionary" },
            { "Soft Skills", "0 Model", "#,##0", "Skills flagged as behavioural rather than technical" },
            { "Role Families", "0 Model", "#,##0", "Named role families with any posting; the unclassified bucket is counted by [Unassigned Share]" },
            { "Role Families Ranked", "0 Model", "#,##0", "Families with enough postings to compare" },
            { "Sources", "0 Model", "#,##0", "Sources in the register" },
            { "Job Sources", "0 Model", "#,##0", "Sources that supply postings" },
            { "Course Sources", "0 Model", "#,##0", "Sources that supply catalogue items" },
            { "Measures In Model", "0 Model", "#,##0", "Rows in this library, a check that it loaded whole" },
            { "Feed Jobs", "1 Market", "#,##0", "Postings that arrived through the unfiltered feed" },
            { "Unclassified Share of Feed", "1 Market", "0.0%", "Unclassified postings as a share of the unfiltered feed only (denominator: Feed Jobs)" },
            { "Unassigned Share", "1 Market", "0.0%", "Postings no role family claimed, as a share of all current postings (denominator: Market Jobs)" },
            { "Salary Stated Jobs", "1 Market", "#,##0", "Postings that state annual pay in USD" },
            { "Salary Coverage %", "1 Market", "0.0%", "How much of the sample can speak about pay" },
            { "Skills per Posting", "1 Market", "0.0", "Skill mentions per posting (a mention is one skill named by one posting)" },
            { "Course-Skill Links", "1 Market", "#,##0", "Course and skill pairs the catalogue records" },
            { "Catalogue Depth", "1 Market", "0.0", "Average skills one course teaches" },
            { "Postings per Skill", "1 Market", "#,##0", "Skill mentions behind the average tracked skill" },
            { "Run Date", "0 Model", "dd mmm yyyy", "The day the report is answering for: the date selected on the Date table, or the newest stored run when no date is selected. The Date table holds only stored run dates, so every day a reader can pick has data and a day with no data cannot be picked; the selection is never swapped for another day's numbers. Every measure that reads a history table is pinned to it, so a date filter returns that day and a page with no date shows the latest day, never the sum of every stored day" },
            { "Stored Day Demand Share", "1 Market", "0.00%", "Demand share of one skill on the day in context, read from the stored daily series (skill_daily) rather than from the mart snapshot. The one measure to use when the Date table is set to an earlier day or a range" },
            { "Last Run Date", "1 Market", "dd mmm yyyy", "The run date the report is answering for: the selected date, or the newest stored run (same as Run Date). Named for the header chip" },
            { "Gates Passed Text", "7 Health", "", "Header chip text for the quality gates" },
            { "Run Label", "7 Health", "", "Header chip text for the run date" },
            { "Catalogs Collected", "1 Market", "#,##0", "Course catalogs that supplied items: the distinct sources in the provider summary" },
            { "Catalog Share", "1 Market", "0.0%", "Share of all courses one catalog holds (denominator: Courses)" },
            { "Source Share of Jobs", "1 Market", "0.0%", "Share of all current postings one source supplies (denominator: Market Jobs)" },
            { "Top Two Sources Share", "1 Market", "0.0%", "Share of all current postings the two largest sources supply together" },
            { "Top Source Share", "1 Market", "0.0%", "Share of all current postings the largest source supplies (denominator: Market Jobs)" },
            { "Top Catalog Share", "1 Market", "0.0%", "Share of all courses the largest catalog holds (denominator: Courses)" },
            { "Salary Not Stated Jobs", "1 Market", "#,##0", "Postings with no annual USD pay stated" },
            { "Salary Not Stated Share", "1 Market", "0.0%", "Postings with no annual USD pay stated, as a share of all current postings" },
            { "Family Feed Jobs", "2 Families", "#,##0", "Postings in the selected family, unfiltered feed" },
            { "Family Jobs", "2 Families", "#,##0", "Postings in the family including targeted queries" },
            { "Family Share of Feed", "2 Families", "0.0%", "Share of the unfiltered feed the family holds" },
            { "Targeted Inflation %", "2 Families", "0.0%", "How much targeted queries add to a family" },
            { "Family Himalayas Feed Jobs", "2 Families", "#,##0", "The family as one board sees it" },
            { "Family Share of Himalayas Feed", "2 Families", "0.0%", "The family as a share of that one board" },
            { "Family Share Gap", "2 Families", "+0.0;-0.0;0.0", "Points between the two feeds for the same family" },
            { "Family Rank", "2 Families", "#,##0", "Where the family sits by postings" },
            { "Family Skills", "2 Families", "#,##0", "Skills the family asks for" },
            { "Family Skill Jobs", "2 Families", "#,##0", "Family postings that name the skill. Blank unless one skill is in context (counts across skills cannot be added)" },
            { "Family Demand Share", "2 Families", "0.0%", "Share of the family's postings that name the skill (denominator is the family's Total Jobs)" },
            { "Family Gap Index", "2 Families", "0.00", "Gap index of one skill inside one family, read from mart_family_skill_gap. Never an average of the skill-level index" },
            { "Family Skill Lift", "2 Families", "0.00", "How much more the family asks for this skill than every other family does: the skill share inside the family over the same skill's share of every other family, with this family taken out of the denominator. Above 1 means the family over-weights it, below 1 that the rest of the market asks for it more. Blank unless one family and one skill are in context" },
            { "Source Skill Signature Jobs", "2 Families", "#,##0", "Postings in one source that name one skill, which is how a source signature reads: pick a source, then read its skills. One block of rows per run date, so a date filter returns that day and a page with no date returns the newest stored day" },
            { "Family Top Skill", "2 Families", "", "The skill the family asks for most" },
            { "Largest Family", "2 Families", "", "The family with the most unfiltered postings" },
            { "Skill Job Count", "3 Demand", "#,##0", "Postings that name the skill, inside the slicers. Reads mart_family_skill_gap (follows the role family slicer; summed over all families it equals mart_skill_gap[jobs] for 181 of 181 skills) or mart_country_skill_gap when a country is selected. Blank unless exactly one skill is in context, because a posting names many skills and the counts cannot be added. Blank by design when a job source is selected, or a family and a country together: no table holds those combinations (see Scope Note)" },
            { "Skill Mentions", "3 Demand", "#,##0", "Skill and posting pairs. This is a count of mentions, never of postings" },
            { "Demand Share", "3 Demand", "0.0%", "Share of the postings in scope that name the skill (denominator is Total Jobs, so it is the family or country demand share when one is selected, and the market share when none is)" },
            { "Demand Rank", "3 Demand", "#,##0", "Where the skill sits by postings" },
            { "Skills Ranked", "3 Demand", "#,##0", "Skills with enough postings to rank" },
            { "Soft Skill Mentions", "3 Demand", "#,##0", "Mentions of soft skills (pairs, not postings)" },
            { "Soft Skill Share", "3 Demand", "0.0%", "Soft skills as a share of every skill mention" },
            { "Top Skill", "3 Demand", "", "The most asked skill in the current filter" },
            { "Skill Course Count", "4 Supply", "#,##0", "Distinct catalog items with a skill mention. Provider and catalog filters require one skill on the published date" },
            { "Course Skill Matches", "4 Supply", "#,##0", "Skill and course pairs in the current selection. Put it in a course list as a visual filter (is not blank) so that a skill slicer narrows the list: the skill filters fact_course_skill, the course row filters it too, and only courses that teach the skill keep a pair. Uses the normal one-to-many direction, no reverse filtering" },
            { "Courses In Skill Scope", "4 Supply", "#,##0", "Courses that teach the selected skills, from the provider-by-skill summary: a skill filter reaches it through dim_skill. With no skill selected it falls back to Courses, because adding every skill's count would count one course once per skill" },
            { "Supply Share", "4 Supply", "0.0%", "Share of free and paid items with a skill mention, using the same run and provider selection" },
            { "Courses With Hours", "4 Supply", "#,##0", "Courses that state a length: the summary counts them per provider" },
            { "Hours Known %", "4 Supply", "0.0%", "How much of the catalogue states its length" },
            { "Avg Hours", "4 Supply", "0.0 "h"", "Average stated length, weighted by each provider's count of courses that state one, so a catalogue that publishes no duration cannot drag the average down. A blank provider average stays blank, never zero" },
            { "Median Hours Band", "4 Supply", "", "The length band that holds the middle course: the histogram is walked from the shortest band until half of the courses with a stated length are counted, and that band's label is returned. A point median needs the per-course rows, which are MIT only, so the band is the honest market answer" },
            { "Certificate Share", "4 Supply", "0.0%", "How much of the catalogue ends in a certificate: each provider's certificate share applied to its own course count, then divided by every course" },
            { "Beginner Share", "4 Supply", "0.0%", "Courses on the Beginner rung of the level scale, from the level mix, over every course at the same providers" },
            { "Provider Share", "4 Supply", "0.0%", "How much of the catalogue one provider holds" },
            { "Top Provider", "4 Supply", "", "The provider holding the most items" },
            { "Published Courses Teaching a Skill", "4 Supply", "#,##0", "Courses in the published per-course rows that name at least one tracked skill. The published rows are the providers on the publish switch, so this is not a market count: use Courses In Skill Scope for that" },
            { "Published Courses Teaching Nothing", "4 Supply", "#,##0", "Published per-course rows that name none of the tracked skills: the published row count minus the ones the skill bridge holds, both sides scoped to the rows whose attributes are published. It cannot go negative: on 2026-12-08 it did, because the two sides counted different universes" },
            { "Courses Updated Recently", "4 Supply", "#,##0", "Items touched in the last year: each provider's recent share applied to its own course count, then added up" },
            { "Gap Index", "5 Gap", "0.00", "Demand share divided by supply share with a floor. Unavailable supply returns blank" },
            { "Gap Quadrant", "5 Gap", "", "Which corner of the scatter the skill sits in" },
            { "High Demand Low Supply", "5 Gap", "#,##0", "Skills in the quadrant that needs action" },
            { "Uncovered Skills", "5 Gap", "#,##0", "Skills asked for often and taught by nothing" },
            { "Top Uncovered Skill", "5 Gap", "", "The ranked skill with the most postings and no course" },
            { "Over-Represented Skills", "5 Gap", "#,##0", "Ranked skills whose share of courses is bigger than their share of postings" },
            { "Gap Signal", "5 Gap", "", "Plain word for the gap index: No mentions, High above 15, Medium above 8, else Low" },
            { "Gap Signal Colour", "5 Gap", "", "Fill colour for the gap signal cell" },
            { "Over-Represented Flag", "5 Gap", "0", "1 when the skill has a bigger share of courses than of postings" },
            { "Uncovered Demand Share", "5 Gap", "0.0%", "How much of the sample the uncovered skills touch" },
            { "Oversupplied Skills", "5 Gap", "#,##0", "Skills taught far more than they are asked for" },
            { "Thin Coverage Skills", "5 Gap", "#,##0", "Family and skill pairs with almost no course" },
            { "Thin Coverage %", "5 Gap", "0.0%", "Share of family and skill pairs that are thin" },
            { "Taught But Not Asked", "5 Gap", "#,##0", "Skills the catalogue teaches that no posting names" },
            { "Median Gap Index", "5 Gap", "0.00", "The middle gap, to judge what counts as a big one" },
            { "Priority Score", "5 Gap", "0.00", "Gap weighted by how often the skill is asked for" },
            { "Path Steps", "6 Paths", "#,##0", "Courses in the selected path" },
            { "Path Coverage %", "6 Paths", "0.0%", "Share of the top required skills the path covers, for ONE family. The path is one row per step, so the family's figure is the last step's running total; across several families this would read one family's value as if it were the whole, so use Average Coverage for that" },
            { "Path Hours", "6 Paths", "#,##0.0 "h"", "Listed hours along the path" },
            { "Path Missing Skills", "6 Paths", "#,##0", "Required skills no course in the path adds, for ONE family (blank across several families, where it would report the best-covered family as if it were all of them)" },
            { "Families With a Path", "6 Paths", "#,##0", "Families that have an ordered path" },
            { "Average Coverage", "6 Paths", "0.0%", "Coverage averaged across families" },
            { "Average Path Hours", "6 Paths", "#,##0.0 "h"", "Listed hours averaged across families" },
            { "Best Covered Family", "6 Paths", "", "The family the catalogue serves best" },
            { "Coverage Rank", "6 Paths", "#,##0", "Where the family sits by coverage" },
            { "Hours per Step", "6 Paths", "#,##0.0 "h"", "How long one course in the path runs" },
            { "Gate Pass Rate", "7 Health", "0.0%", "Share of quality checks that passed" },
            { "Gates Passed", "7 Health", "#,##0", "Checks that ran and passed in the latest run; a gate recorded as not checked or exempt is not a pass" },
            { "Gates Not Checked", "7 Health", "#,##0", "Gates the run recorded as not checked or exempt: they cover nothing in that run" },
            { "Gates Run", "7 Health", "#,##0", "Checks recorded in the latest run" },
            { "Sources Reporting", "7 Health", "#,##0", "Sources that returned rows on the day in context" },
            { "Sources In Error", "7 Health", "#,##0", "Sources whose pull status is error on the day in context" },
            { "Sources Partial", "7 Health", "#,##0", "Sources cut off part way on the day in context (status partial:NNN); their rows are real but fewer" },
            { "Records Clean", "7 Health", "#,##0", "Rows kept after cleaning, on the day in context" },
            { "Records Raw", "7 Health", "#,##0", "Rows returned before cleaning, on the day in context" },
            { "Raw to Clean", "7 Health", "0.0%", "How much of what arrived survived cleaning" },
            { "Days Since Last Pull", "7 Health", "#,##0 "d"", "Age of the pull for the day in context, in whole days, measured to today. pipeline_run records a run date, not a timestamp, so this is day-resolution by construction: an hours figure would overstate the age by up to a day" },
            { "Freshness Flag", "7 Health", "", "One word on whether to trust the numbers" },
            { "Runs Recorded", "7 Health", "#,##0", "Run dates that are comparable: every job source pulled ok (run_quality = "full")" },
            { "Runs Not Comparable", "7 Health", "#,##0", "Run dates left out of the trend: a job source failed (degraded) or the day predates the quality flag (unknown)" },
            { "Skill Share Change", "7 Health", "+0.0%;-0.0%;0.0%", "Day over day move in the selected skill, between two full days only; blank otherwise" },
            { "Coverage Jobs", "8 Countries", "#,##0", "Every current posting, placed or not, from the coverage table. Equals Market Jobs (gate and model check)" },
            { "Placed Jobs", "8 Countries", "#,##0", "Postings that resolve to exactly one country" },
            { "Unplaced Jobs", "8 Countries", "#,##0", "Postings no single country could be read from" },
            { "Several Countries Jobs", "8 Countries", "#,##0", "Postings that list several countries (cannot be placed in one)" },
            { "Not Placeable Jobs", "8 Countries", "#,##0", "Unplaced postings that do not list several countries: a city, a region or no text" },
            { "Several Countries Share", "8 Countries", "0.0%", "Postings that list several countries, as a share of all current postings (denominator: Market Jobs)" },
            { "Not Placeable Share", "8 Countries", "0.0%", "Postings that cannot be placed and do not list several countries, as a share of all current postings" },
            { "Unrecognised Location Jobs", "8 Countries", "#,##0", "Postings whose location text the lookup does not recognise" },
            { "Placed Share", "8 Countries", "0.0%", "How much of the sample the country map covers" },
            { "Unplaced Share", "8 Countries", "0.0%", "How much of the sample the country map leaves out" },
            { "Countries Placed", "8 Countries", "#,##0", "Countries with at least one posting placed in them" },
            { "Country Jobs", "8 Countries", "#,##0", "Postings placed in the selected country" },
            { "Country Share of Placed Jobs", "8 Countries", "0.0%", "Share of placed postings the country holds" },
            { "Country Share of All Jobs", "8 Countries", "0.0%", "Share of all current postings the country holds" },
            { "Named Country Jobs", "8 Countries", "#,##0", "Placed postings whose text names the country" },
            { "Place Country Jobs", "8 Countries", "#,##0", "Placed postings read from a known city or place" },
            { "Named Country Share", "8 Countries", "0.0%", "How much of the placement rests on a named country" },
            { "Top Country", "8 Countries", "", "The country with the most placed postings" },
            { "Top Country Share", "8 Countries", "0.0%", "Share of placed postings the top country holds" },
            { "Top Five Countries Share", "8 Countries", "0.0%", "Share of placed postings the five largest countries hold" },
            { "Single Country Jobs", "8 Countries", "#,##0", "Postings placed in the country, from the reach table" },
            { "Listed Country Mentions", "8 Countries", "#,##0", "Posting and country mentions: a posting that lists n countries is counted n times. Only Single Country Jobs adds up to a real posting count (20,734 of 23,288). Single plus listed (35,004) is NOT a posting count and no total may add them" },
            { "Countries Reached", "8 Countries", "#,##0", "Countries named by any posting, alone or in a list" },
            { "Countries Listed Only", "8 Countries", "#,##0", "Countries that appear only inside multi-country postings" },
            { "Listed to Single Ratio", "8 Countries", "0.00", "Listed mentions per posting placed in the country (a ratio of mentions to postings, not a share of postings, and not a share of anything that adds the two)" },
            { "Country Skill Threshold", "8 Countries", "#,##0", "Placed postings a country needs before it gets a skill comparison (mart_country_skill_gap covers only countries at or above it)" },
            { "Country Skill Coverage", "8 Countries", "", "Says whether the selected country is inside the skill-comparison threshold, and reads below it when the country has too few placed postings to compare" },
            { "Countries Ranked", "8 Countries", "#,##0", "Countries with enough postings for a skill comparison" },
            { "Country Skill Jobs", "8 Countries", "#,##0", "Postings in the country that name the skill. Blank unless one skill is in context" },
            { "Country Skill Demand", "8 Countries", "0.0%", "Share of the country's placed postings that name the skill" },
            { "Country Gap Index", "8 Countries", "0.00", "Gap index of one skill in one country, read from mart_country_skill_gap. Never an average of the skill-level index" },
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
            { "Source Family Share", "8 Countries", "0.0%", "Share of a source's postings in the role family" }
    }
)

```

### 5.3 After it loads

1. Rename the table to `Measures` and set the column widths so the four columns are readable.
2. Sort `Page` by a small sort table, or by a numeric prefix column, so the folders read in page order.
3. Hide the key column and set `Page` as the table's default group, so the model view groups by page.
4. Add a table visual of the catalogue on a hidden help page: a reader who asks "what does this number mean" gets the answer from the model itself.

## 6. Measure reference

Every measure, by folder. The purpose column is the same line the model carries, so the document and the model answer the same question in the same words.

### 0 Model

| Measure | Format | What it answers |
|---|---|---|
| `Total Jobs` | `#,##0` | Current postings, duplicates removed: the one authoritative total. Follows the role family and job source slicers (mart_source_family). With a country selected it is that country's placed postings, and blank if a family or source is also selected, because no table holds those combinations. Equals mart_family_summary[jobs_all_sources] in every family (checked) |
| `Market Jobs` | `#,##0` | Total Jobs with every slicer removed (family, source, country, region): the denominator of every market-wide share |
| `Scope Note` | `text` | Says why a skill or total measure is blank: the slicer combination has no table behind it |
| `Gap Index Basis` | `text` | Says which gap index is in context. The market index divides market demand by market supply. A family or country index divides LOCAL demand (that family or country) by the SAME market-wide supply, so a family or country index is not comparable with the market one. Supply is floored at Gap Floor (0.5% of courses) in all of them |
| `Gap Floor` | `0.0%` | Lowest supply share the gap index divides by, so a skill with no course still gets a finite index |
| `Published Run Date` | `dd mmm yyyy` | The run date manifest.json declares: the day Power BI is actually reading, which is not always the day the warehouse holds |
| `Published Tables` | `#,##0` | Tables the manifest lists, one row per published file: fewer than the model expects means a file never arrived |
| `Published Rows` | `#,##0` | Rows the manifest declares across every published table |
| `Empty Published Tables` | `#,##0` | Published tables the manifest declares with no rows: a half-written day, which would otherwise load as a smaller report instead of an error |
| `Stale Days` | `#,##0` | Days between the run date the published files declare and the newest run the model holds: above zero means Power BI is reading an older day than the warehouse |
| `Job Rows` (local run) | `#,##0` | Rows of stg_job that are current. Needs stg_job, which is never published; it must equal Total Jobs |
| `Duplicate Postings` (local run) | `#,##0` | Rows that repeat a posting already counted |
| `Courses` | `#,##0` | Every course in the market: the provider summary's course counts added up, every source included. Not stg_course, which holds the MIT rows only, so a market total read from it would silently be an MIT total |
| `Free Courses` | `#,##0` | Courses with no price: each provider's free share applied to its own course count and then added up, because the summary carries a share rather than a count |
| `Free Share` | `0.0%` | How much of the catalogue is free |
| `Skills Tracked` | `#,##0` | Distinct skills the dictionary holds |
| `Skill Families` | `#,##0` | Skill groupings in the dictionary |
| `Soft Skills` | `#,##0` | Skills flagged as behavioural rather than technical |
| `Role Families` | `#,##0` | Named role families with any posting; the unclassified bucket is counted by [Unassigned Share] |
| `Role Families Ranked` | `#,##0` | Families with enough postings to compare |
| `Sources` | `#,##0` | Sources in the register |
| `Job Sources` | `#,##0` | Sources that supply postings |
| `Course Sources` | `#,##0` | Sources that supply catalogue items |
| `Duplicate Share` (local run) | `0.0%` | How much of the loaded postings repeat one already kept |
| `Dedup Keys` (local run) | `#,##0` | Distinct company, title and country keys among current postings |
| `Dedup Check` (local run) | `#,##0` | Current postings minus distinct keys, zero when gate G12 holds |
| `Measures In Model` | `#,##0` | Rows in this library, a check that it loaded whole |
| `Run Date` | `dd mmm yyyy` | The day the report is answering for: the date selected on the Date table, or the newest stored run when no date is selected. The Date table holds only stored run dates, so every day a reader can pick has data and a day with no data cannot be picked; the selection is never swapped for another day's numbers. Every measure that reads a history table is pinned to it, so a date filter returns that day and a page with no date shows the latest day, never the sum of every stored day |

### 1 Market

| Measure | Format | What it answers |
|---|---|---|
| `Feed Jobs` | `#,##0` | Postings that arrived through the unfiltered feed |
| `Unclassified Share of Feed` | `0.0%` | Unclassified postings as a share of the unfiltered feed only (denominator: Feed Jobs) |
| `Unassigned Share` | `0.0%` | Postings no role family claimed, as a share of all current postings (denominator: Market Jobs) |
| `Salary Stated Jobs` | `#,##0` | Postings that state annual pay in USD |
| `Salary Coverage %` | `0.0%` | How much of the sample can speak about pay |
| `Skills per Posting` | `0.0` | Skill mentions per posting (a mention is one skill named by one posting) |
| `Course-Skill Links` | `#,##0` | Course and skill pairs the catalogue records |
| `Catalogue Depth` | `0.0` | Average skills one course teaches |
| `Postings per Skill` | `#,##0` | Skill mentions behind the average tracked skill |
| `Stored Day Demand Share` | `0.00%` | Demand share of one skill on the day in context, read from the stored daily series (skill_daily) rather than from the mart snapshot. The one measure to use when the Date table is set to an earlier day or a range |
| `Last Run Date` | `dd mmm yyyy` | The run date the report is answering for: the selected date, or the newest stored run (same as Run Date). Named for the header chip |
| `Catalogs Collected` | `#,##0` | Course catalogs that supplied items: the distinct sources in the provider summary |
| `Catalog Share` | `0.0%` | Share of all courses one catalog holds (denominator: Courses) |
| `Source Share of Jobs` | `0.0%` | Share of all current postings one source supplies (denominator: Market Jobs) |
| `Top Two Sources Share` | `0.0%` | Share of all current postings the two largest sources supply together |
| `Top Source Share` | `0.0%` | Share of all current postings the largest source supplies (denominator: Market Jobs) |
| `Top Catalog Share` | `0.0%` | Share of all courses the largest catalog holds (denominator: Courses) |
| `Salary Not Stated Jobs` | `#,##0` | Postings with no annual USD pay stated |
| `Salary Not Stated Share` | `0.0%` | Postings with no annual USD pay stated, as a share of all current postings |

### 2 Families

| Measure | Format | What it answers |
|---|---|---|
| `Family Feed Jobs` | `#,##0` | Postings in the selected family, unfiltered feed |
| `Family Jobs` | `#,##0` | Postings in the family including targeted queries |
| `Family Share of Feed` | `0.0%` | Share of the unfiltered feed the family holds |
| `Targeted Inflation %` | `0.0%` | How much targeted queries add to a family |
| `Family Himalayas Feed Jobs` | `#,##0` | The family as one board sees it |
| `Family Share of Himalayas Feed` | `0.0%` | The family as a share of that one board |
| `Family Share Gap` | `+0.0;-0.0;0.0` | Points between the two feeds for the same family |
| `Family Rank` | `#,##0` | Where the family sits by postings |
| `Family Skills` | `#,##0` | Skills the family asks for |
| `Family Skill Jobs` | `#,##0` | Family postings that name the skill. Blank unless one skill is in context (counts across skills cannot be added) |
| `Family Demand Share` | `0.0%` | Share of the family's postings that name the skill (denominator is the family's Total Jobs) |
| `Family Gap Index` | `0.00` | Gap index of one skill inside one family, read from mart_family_skill_gap. Never an average of the skill-level index |
| `Family Skill Lift` | `0.00` | How much more the family asks for this skill than every other family does: the skill share inside the family over the same skill's share of every other family, with this family taken out of the denominator. Above 1 means the family over-weights it, below 1 that the rest of the market asks for it more. Blank unless one family and one skill are in context |
| `Source Skill Signature Jobs` | `#,##0` | Postings in one source that name one skill, which is how a source signature reads: pick a source, then read its skills. One block of rows per run date, so a date filter returns that day and a page with no date returns the newest stored day |
| `Family Top Skill` | `text` | The skill the family asks for most |
| `Largest Family` | `text` | The family with the most unfiltered postings |

### 3 Demand

| Measure | Format | What it answers |
|---|---|---|
| `Skill Job Count` | `#,##0` | Postings that name the skill, inside the slicers. Reads mart_family_skill_gap (follows the role family slicer; summed over all families it equals mart_skill_gap[jobs] for 181 of 181 skills) or mart_country_skill_gap when a country is selected. Blank unless exactly one skill is in context, because a posting names many skills and the counts cannot be added. Blank by design when a job source is selected, or a family and a country together: no table holds those combinations (see Scope Note) |
| `Skill Mentions` | `#,##0` | Skill and posting pairs. This is a count of mentions, never of postings |
| `Demand Share` | `0.0%` | Share of the postings in scope that name the skill (denominator is Total Jobs, so it is the family or country demand share when one is selected, and the market share when none is) |
| `Demand Rank` | `#,##0` | Where the skill sits by postings |
| `Skills Ranked` | `#,##0` | Skills with enough postings to rank |
| `Soft Skill Mentions` | `#,##0` | Mentions of soft skills (pairs, not postings) |
| `Soft Skill Share` | `0.0%` | Soft skills as a share of every skill mention |
| `Top Skill` | `text` | The most asked skill in the current filter |
| `Salary Sample USD` (local run) | `#,##0` | Postings with an annual USD figure to average |
| `Avg Min Salary USD` (local run) | `$#,##0` | Average bottom of the stated band, suppressed under ten postings |
| `Avg Max Salary USD` (local run) | `$#,##0` | Average top of the stated band, suppressed under ten postings |
| `Salary Mid USD` (local run) | `$#,##0` | Midpoint of the stated band |
| `Salary Mid All USD` (local run) | `$#,##0` | The same midpoint with every filter cleared: the sample average a skill premium is measured against |
| `Skill Pay Premium` (local run) | `$#,##0;-$#,##0` | What postings that name this skill pay above the sample average. Needs the local model: it reads fact_job_skill, which is posting-level and not published, and carries the skill filter to stg_job with TREATAS because dim_skill filters fact_job_skill and not the postings. Blank, never zero, when either side has no sample |
| `Senior to Entry` (local run) | `0.0"x"` | How far senior pay sits above entry pay |

### 4 Supply

| Measure | Format | What it answers |
|---|---|---|
| `Skill Course Count` | `#,##0` | Distinct catalog items with a skill mention. Provider and catalog filters require one skill on the published date |
| `Course Skill Matches` | `#,##0` | Skill and course pairs in the current selection. Put it in a course list as a visual filter (is not blank) so that a skill slicer narrows the list: the skill filters fact_course_skill, the course row filters it too, and only courses that teach the skill keep a pair. Uses the normal one-to-many direction, no reverse filtering |
| `Courses In Skill Scope` | `#,##0` | Courses that teach the selected skills, from the provider-by-skill summary: a skill filter reaches it through dim_skill. With no skill selected it falls back to Courses, because adding every skill's count would count one course once per skill |
| `Supply Share` | `0.0%` | Share of free and paid items with a skill mention, using the same run and provider selection |
| `Courses With Hours` | `#,##0` | Courses that state a length: the summary counts them per provider |
| `Hours Known %` | `0.0%` | How much of the catalogue states its length |
| `Avg Hours` | `0.0 "h"` | Average stated length, weighted by each provider's count of courses that state one, so a catalogue that publishes no duration cannot drag the average down. A blank provider average stays blank, never zero |
| `Median Hours Band` | `text` | The length band that holds the middle course: the histogram is walked from the shortest band until half of the courses with a stated length are counted, and that band's label is returned. A point median needs the per-course rows, which are MIT only, so the band is the honest market answer |
| `Certificate Share` | `0.0%` | How much of the catalogue ends in a certificate: each provider's certificate share applied to its own course count, then divided by every course |
| `Beginner Share` | `0.0%` | Courses on the Beginner rung of the level scale, from the level mix, over every course at the same providers |
| `Provider Share` | `0.0%` | How much of the catalogue one provider holds |
| `Top Provider` | `text` | The provider holding the most items |
| `Published Courses Teaching a Skill` | `#,##0` | Courses in the published per-course rows that name at least one tracked skill. The published rows are the providers on the publish switch, so this is not a market count: use Courses In Skill Scope for that |
| `Published Courses Teaching Nothing` | `#,##0` | Published per-course rows that name none of the tracked skills: the published row count minus the ones the skill bridge holds, both sides scoped to the rows whose attributes are published. It cannot go negative: on 2026-12-08 it did, because the two sides counted different universes |
| `Courses Updated Recently` | `#,##0` | Items touched in the last year: each provider's recent share applied to its own course count, then added up |

### 5 Gap

| Measure | Format | What it answers |
|---|---|---|
| `Gap Index` | `0.00` | Demand share divided by supply share with a floor. Unavailable supply returns blank |
| `Gap Quadrant` | `text` | Which corner of the scatter the skill sits in |
| `High Demand Low Supply` | `#,##0` | Skills in the quadrant that needs action |
| `Uncovered Skills` | `#,##0` | Skills asked for often and taught by nothing |
| `Top Uncovered Skill` | `text` | The ranked skill with the most postings and no course |
| `Over-Represented Skills` | `#,##0` | Ranked skills whose share of courses is bigger than their share of postings |
| `Gap Signal` | `text` | Plain word for the gap index: No mentions, High above 15, Medium above 8, else Low |
| `Gap Signal Colour` | `text` | Fill colour for the gap signal cell |
| `Over-Represented Flag` | `0` | 1 when the skill has a bigger share of courses than of postings |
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
| `Path Coverage %` | `0.0%` | Share of the top required skills the path covers, for ONE family. The path is one row per step, so the family's figure is the last step's running total; across several families this would read one family's value as if it were the whole, so use Average Coverage for that |
| `Path Hours` | `#,##0.0 "h"` | Listed hours along the path |
| `Path Missing Skills` | `#,##0` | Required skills no course in the path adds, for ONE family (blank across several families, where it would report the best-covered family as if it were all of them) |
| `Families With a Path` | `#,##0` | Families that have an ordered path |
| `Average Coverage` | `0.0%` | Coverage averaged across families |
| `Average Path Hours` | `#,##0.0 "h"` | Listed hours averaged across families |
| `Best Covered Family` | `text` | The family the catalogue serves best |
| `Coverage Rank` | `#,##0` | Where the family sits by coverage |
| `Hours per Step` | `#,##0.0 "h"` | How long one course in the path runs |

### 7 Health

| Measure | Format | What it answers |
|---|---|---|
| `Gates Passed Text` | `text` | Header chip text for the quality gates |
| `Run Label` | `text` | Header chip text for the run date |
| `Postings by Date` (local run) | `#,##0` | Postings on the date axis, for trends |
| `Gate Pass Rate` | `0.0%` | Share of quality checks that passed |
| `Gates Passed` | `#,##0` | Checks that ran and passed in the latest run; a gate recorded as not checked or exempt is not a pass |
| `Gates Not Checked` | `#,##0` | Gates the run recorded as not checked or exempt: they cover nothing in that run |
| `Gates Run` | `#,##0` | Checks recorded in the latest run |
| `Sources Reporting` | `#,##0` | Sources that returned rows on the day in context |
| `Sources In Error` | `#,##0` | Sources whose pull status is error on the day in context |
| `Sources Partial` | `#,##0` | Sources cut off part way on the day in context (status partial:NNN); their rows are real but fewer |
| `Records Clean` | `#,##0` | Rows kept after cleaning, on the day in context |
| `Records Raw` | `#,##0` | Rows returned before cleaning, on the day in context |
| `Raw to Clean` | `0.0%` | How much of what arrived survived cleaning |
| `Days Since Last Pull` | `#,##0 "d"` | Age of the pull for the day in context, in whole days, measured to today. pipeline_run records a run date, not a timestamp, so this is day-resolution by construction: an hours figure would overstate the age by up to a day |
| `Freshness Flag` | `text` | One word on whether to trust the numbers |
| `Runs Recorded` | `#,##0` | Run dates that are comparable: every job source pulled ok (run_quality = "full") |
| `Runs Not Comparable` | `#,##0` | Run dates left out of the trend: a job source failed (degraded) or the day predates the quality flag (unknown) |
| `Skill Share Change` | `+0.0%;-0.0%;0.0%` | Day over day move in the selected skill, between two full days only; blank otherwise |
| `Postings per Day` (local run) | `#,##0` | Average postings on a day with any |

### 8 Countries

| Measure | Format | What it answers |
|---|---|---|
| `Job Mix Scope` | `text` | Label for job mix visuals: mart_job_mix holds source kind, employment type and work mode only, so family, country, region and single-source slicers do not change it. Shows a warning when one is applied |
| `Coverage Jobs` | `#,##0` | Every current posting, placed or not, from the coverage table. Equals Market Jobs (gate and model check) |
| `Placed Jobs` | `#,##0` | Postings that resolve to exactly one country |
| `Unplaced Jobs` | `#,##0` | Postings no single country could be read from |
| `Several Countries Jobs` | `#,##0` | Postings that list several countries (cannot be placed in one) |
| `Not Placeable Jobs` | `#,##0` | Unplaced postings that do not list several countries: a city, a region or no text |
| `Several Countries Share` | `0.0%` | Postings that list several countries, as a share of all current postings (denominator: Market Jobs) |
| `Not Placeable Share` | `0.0%` | Postings that cannot be placed and do not list several countries, as a share of all current postings |
| `Unrecognised Location Jobs` | `#,##0` | Postings whose location text the lookup does not recognise |
| `Placed Share` | `0.0%` | How much of the sample the country map covers |
| `Unplaced Share` | `0.0%` | How much of the sample the country map leaves out |
| `Countries Placed` | `#,##0` | Countries with at least one posting placed in them |
| `Country Jobs` | `#,##0` | Postings placed in the selected country |
| `Country Share of Placed Jobs` | `0.0%` | Share of placed postings the country holds |
| `Country Share of All Jobs` | `0.0%` | Share of all current postings the country holds |
| `Named Country Jobs` | `#,##0` | Placed postings whose text names the country |
| `Place Country Jobs` | `#,##0` | Placed postings read from a known city or place |
| `Named Country Share` | `0.0%` | How much of the placement rests on a named country |
| `Top Country` | `text` | The country with the most placed postings |
| `Top Country Share` | `0.0%` | Share of placed postings the top country holds |
| `Top Five Countries Share` | `0.0%` | Share of placed postings the five largest countries hold |
| `Single Country Jobs` | `#,##0` | Postings placed in the country, from the reach table |
| `Listed Country Mentions` | `#,##0` | Posting and country mentions: a posting that lists n countries is counted n times. Only Single Country Jobs adds up to a real posting count (20,734 of 23,288). Single plus listed (35,004) is NOT a posting count and no total may add them |
| `Countries Reached` | `#,##0` | Countries named by any posting, alone or in a list |
| `Countries Listed Only` | `#,##0` | Countries that appear only inside multi-country postings |
| `Listed to Single Ratio` | `0.00` | Listed mentions per posting placed in the country (a ratio of mentions to postings, not a share of postings, and not a share of anything that adds the two) |
| `Country Skill Threshold` | `#,##0` | Placed postings a country needs before it gets a skill comparison (mart_country_skill_gap covers only countries at or above it) |
| `Country Skill Coverage` | `text` | Says whether the selected country is inside the skill-comparison threshold, and reads below it when the country has too few placed postings to compare |
| `Countries Ranked` | `#,##0` | Countries with enough postings for a skill comparison |
| `Country Skill Jobs` | `#,##0` | Postings in the country that name the skill. Blank unless one skill is in context |
| `Country Skill Demand` | `0.0%` | Share of the country's placed postings that name the skill |
| `Country Gap Index` | `0.00` | Gap index of one skill in one country, read from mart_country_skill_gap. Never an average of the skill-level index |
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
| `Postings This Month` (local run) | `#,##0` | Postings since the first of the selected month |
| `Postings Last Month` (local run) | `#,##0` | Postings in the month before the selected one |
| `Postings Month on Month` (local run) | `+0.0%;-0.0%;0.0%` | Whether this month is ahead of the month before |
| `Postings Year to Date` (local run) | `#,##0` | Postings since the first of the year |
| `Postings Same Month Last Year` (local run) | `#,##0` | Postings in the same month a year earlier |
| `Postings Year on Year` (local run) | `+0.0%;-0.0%;0.0%` | Whether this month is ahead of the same month last year |
| `Weekend Share` (local run) | `0.0%` | How much of the flow lands on a Saturday or a Sunday |
| `Days Since Last Posting` (local run) | `#,##0 "d"` | Age of the newest posting in the sample |

## 7. Spot checks

Three short queries. Run them after section 4 and compare against the page the measure belongs to.

### 7.1 The sample

```dax
EVALUATE
ROW(
    "Postings", [Total Jobs],
    "Courses", [Courses],
    "Skills", [Skills Tracked],
    "Families", [Role Families],
    "Uncovered", [Uncovered Skills]
)
```

These are the five cards on page 1. If postings come back blank, `stg_job` is missing; if courses come back blank, `stg_course` is.

### 7.2 The gap

```dax
EVALUATE
TOPN(
    10,
    FILTER(ALL(dim_skill[skill]), [Skill Job Count] >= 30),
    [Gap Index], DESC
)
```

This is the ranked bar on page 5. It reads both bridge tables, so a blank here means a relationship is missing rather than a table.

### 7.3 The pipeline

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

## 8. If a measure comes back blank

| What you see | What it usually is | What to do |
|---|---|---|
| Posting measures blank, catalogue measures fine | `stg_job` or `fact_job_skill` not loaded | Run `pipeline/run.py` locally and load the two files |
| One skill measure blank, its neighbours fine | A relationship missing on `fact_job_skill` or `fact_course_skill` | Check the relationships in 2.2 |
| Salary blank for one family | The sample is under the suppression threshold | Read the count column: blank is the rule working |
| `Skill Share Change` blank | No marked date table, or `skill_daily` not related to it | Build the date table in 2.3 |
| The time measures blank | The date table is not marked, or `posted_at` is text rather than a date | Mark the table, then set the column type |
| Country measures blank, the rest fine | A country mart is missing or `dim_country` is not related to it | Load the mart files and check the `country_iso2` relationships in 2.2 |
| `Dedup Check` is not zero | A duplicate key survived into the current postings | Read gate G12 in `gate_results`; the fault is in the load, not the measure |
| `Measures In Model` errors | The `Measures` table does not exist yet | Run the query in section 5 |
| A card shows a number with no format | The measure was created by hand and lost its format string | Re-apply the format from section 6 |

---

The DAX in this document is written against the column names the exports carry and checked with equivalent SQL against the warehouse. It has not been executed in Power BI Desktop, which was not available while the report was designed, so the first run in the product is the real test.
