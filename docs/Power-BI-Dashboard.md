# Power BI dashboard

> Eight pages, designed and specified: the question each page answers, the visual with the exact field in each well, the measure behind it, the filters, the layout, and the order to build it in.

<!-- toc -->
**Contents**

- [1. How to read this document](#1-how-to-read-this-document)
- [2. The design system](#2-the-design-system)
- [3. The model](#3-the-model)
- [4. Slicers, filters and interactions](#4-slicers-filters-and-interactions)
- [5. Page 1: Market overview](#5-page-1-market-overview)
- [6. Page 2: Role families](#6-page-2-role-families)
- [7. Page 3: Skill demand and pay](#7-page-3-skill-demand-and-pay)
- [8. Page 4: Course supply](#8-page-4-course-supply)
- [9. Page 5: Gap analysis](#9-page-5-gap-analysis)
- [10. Page 6: Learning paths per family](#10-page-6-learning-paths-per-family)
- [11. Page 7: Trends and pipeline health](#11-page-7-trends-and-pipeline-health)
- [12. Page 8: Countries](#12-page-8-countries)
- [13. Build order](#13-build-order)
- [14. Checklist before you publish](#14-checklist-before-you-publish)

<!-- /toc -->

## 1. How to read this document

The page images are design references, drawn from one run of the pipeline so the shapes, the ranking and the density are real. Every value on them is computed live by the report you build, so read the images for layout, order and intent, and never as fixed numbers. Where a page needs posting-level detail that is not published in the repository, the image borrows the same figures the public site shows for that run.

Each page section has the same parts: the question the page answers, what the page says in words, a table with every visual and the field in each well, the filters and build notes, and a full-page design of the finished page at the end. The measures are named here and defined in [DAX-Measures.md](DAX-Measures.md): one query builds the whole library, and nothing in this document repeats the DAX.

Power BI Desktop was not available while this was written, so none of it has been executed in the product. The DAX is written against the column names in `data/exports` and checked with equivalent SQL against the warehouse. Expect to fix small things on the first pass, mostly field names and sort orders.

## 2. The design system

The report is a working document before it is a pretty one, but it should still look like one product. These are the decisions that make the eight pages feel like eight pages of the same report.

### 2.1 Palette

| Role | Hex | Used for |
|---|---|---|
| Ink | `#14243b` | Body text, axis labels, table cells |
| Navy | `#0b2340` | Header band, insight band, KPI values |
| Accent blue | `#1f6fd1` | Primary series, active tab, card rule |
| Teal | `#12a38f` | Second series, pass states, supply markers |
| Amber | `#c97a10` | Third series, caution, one feed against another |
| Purple | `#7b4fc9` | Fourth series, health and history |
| Red | `#bf3b2f` | Gaps, failures, limits, a skill with no course |
| Line | `#d7e1ee` | Card borders and gridlines |
| Soft | `#f3f7fc` | Table zebra, chart tracks |

One colour means one thing on all eight pages: blue is always the posting side or the primary series, teal always the course side or a pass, amber always the second feed or a caution, red always a gap. A reader who learns the palette on page 1 reads the other seven faster.

### 2.2 Type

| Element | Size | Weight | Colour |
|---|---|---|---|
| Page title | 22 | Bold | White on the header band |
| Page subtitle | 11 | Regular | Light blue on the header band |
| Card title | 11 | Bold, uppercase, letterspaced | Navy |
| Card note | 10.5 | Regular | Muted grey |
| KPI value | 30 | Bold | Navy |
| Chart labels, table cells | 10.5 | Regular | Ink |
| Insight headline | 13.5 | Bold | White on navy |

Use one family throughout, DejaVu Sans or Segoe UI. Never bold a whole table cell to make it important: the first column is bold because it is the key, and nothing else is.

### 2.3 The page anatomy

Every page carries the same five bands, top to bottom:

1. **Header band**, navy, full width: the project name in small caps, the page title, one line saying what the page answers, and the eight page tabs with the current one filled. The tab strip is also the navigation: each tab is a button with a bookmark action.
2. **Slicer strip**, white, under the header: the shared slicers, then a reset-filters button on the right.
3. **The grid**: a row of KPI cards, then the argument visual and its supporting visual, then the detail strip. Never more than three bands of content.
4. **Insight band**, navy, full width: one sentence that says what the page means, written as a claim, not a label. This is the part a reader remembers.
5. **Source footer**: the sources on this page, the caveat that applies everywhere, and the collection date from `pipeline_run`.

### 2.4 Grid and card

The canvas is 16:9. Margins are 28 px, gutters 14 px, and the content sits on a 12-column grid. Cards are white with a 1 px border, an 8 px radius and a 3.5 px accent rule on top; the rule is the card's colour code. A KPI card is four times as wide as it is tall; a chart card is roughly 2:1; the insight band is 58 px high and always the last thing before the footer.

Power BI does not snap to that grid, so build it with rectangles: a background shape per card, the border set in the shape's format pane, and the visual placed on top with its own background and border off. The shapes are what make the report look designed rather than assembled.

### 2.5 Four rules for a card

1. **The title asks the question.** "Postings by source" beats "Bar chart 1". A reader should be able to read the titles alone and follow the argument.
2. **One card, one message.** If a card needs two sentences to explain, it is two cards.
3. **A rate never travels without its count.** Every share on these pages has the count beside it, in the tooltip or in a column.
4. **No colour without meaning.** Colour encodes a category or a threshold that the legend or the note states. Decorative colour is noise.

### 2.6 Reading order inside a page

KPI row first, because it sets the size of the thing. Then the visual that makes the argument, wide and central. Then the support visual that explains it. Then the caveat. A reader who stops after the KPI row should still be right; a reader who stops after the argument visual should understand the page.

## 3. The model

### 3.1 Load the tables

Get Data > Text/CSV, one query per file, then Close & Apply. Name each query after the file without the extension.

| File, and the query name to give it | Grain | Note |
|---|---|---|
| `dim_skill.csv` as `dim_skill` | One row per skill | Family and the soft-skill flag |
| `dim_source.csv` as `dim_source` | One row per source (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) (jobs and courses) | Source name, URL and licence terms |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `stg_course.csv` as `stg_course` | One row per course | Catalogue items; keeps the original `level_raw` next to the normalised `level` |
| `mart_skill_gap.csv` as `mart_skill_gap` | One row per skill | Demand and supply per skill with the gap index |
| `mart_family_summary.csv` as `mart_family_summary` | One row per role family | Postings per family, two feeds |
| `mart_family_skill_gap.csv` as `mart_family_skill_gap` | One row per family and skill pair | The thin-coverage flag |
| `fact_family_path.csv` as `fact_family_path` | One row per path step | Ordered steps per family |
| `fact_course_skill.csv` as `fact_course_skill` | One row per course and skill link | Course to skill bridge |
| `dim_country.csv` as `dim_country` | One row per country | ISO code, continent, UN region and the region group |
| `mart_country_summary.csv` as `mart_country_summary` | One row per country | Postings that resolve to exactly one country, split into named and place |
| `mart_country_skill_gap.csv` as `mart_country_skill_gap` | One row per country and skill | Only countries with 30 or more placed postings |
| `mart_country_coverage.csv` as `mart_country_coverage` | One row per source, method and reason | How every posting's location was handled |
| `mart_country_reach.csv` as `mart_country_reach` | One row per country | Placed postings and postings that list the country among several |
| `mart_job_mix.csv` as `mart_job_mix` | One row per source kind, employment type and work mode | Current postings |
| `mart_source_region.csv` as `mart_source_region` | One row per source and region group | Current postings |
| `mart_source_family.csv` as `mart_source_family` | One row per source and role family | Current postings |
| `gate_results.csv` as `gate_results` | One row per quality gate | Latest run |
| `pipeline_run.csv` as `pipeline_run` | One row per source per run | Stand-alone run log, no relationship |
| `data/history/skill_daily.csv` as `skill_daily` | One row per skill per run date | The history the trend page reads |
| `stg_job.csv` and `fact_job_skill.csv` | Job level, not published | Run `pipeline/run.py` locally to create them |

Table sizes move with every daily refresh, so this guide gives the grain of each table rather than a count that would be wrong by tomorrow. The number of rows each query returns is on the Power BI side, in the query's status bar, after the refresh.

### 3.2 Column types

| Column | Type | Why |
|---|---|---|
| `stg_job[posted_at]`, `stg_course[last_modified]` | Date | Needed on time axes; both arrive as ISO text, so convert in Power Query, not with a DAX column |
| `stg_job[job_key]`, `stg_course[course_key]`, `dim_skill[skill_id]` | Text | Keys join as text, not numbers |
| `stg_job[country_iso2]`, `dim_country[country_iso2]`, and the same column in the three country marts | Text | The join key. Load it as text: the code for Namibia is NA, and a type guess that reads it as missing would silently drop the country |
| `stg_job[dedup_key]` | Text | Company, title and resolved country joined with a bar. Never shown on a page; only `Dedup Keys` and `Dedup Check` read it |
| `stg_job[employment_type_std]`, `stg_job[work_mode]`, `stg_job[source_kind]`, `stg_job[country_method]` | Text | Closed sets: the job mix visuals and the coverage visual read them |
| `mart_country_summary[share_of_placed_jobs]`, `[share_of_all_jobs]`, `mart_country_skill_gap[demand_share]`, `[supply_share]` | Decimal | Shares, shown as percentages by the measures, not by the column format |
| `stg_job[is_duplicate]`, `stg_job[is_active]`, `stg_job[in_unfiltered_feed]`, `dim_skill[is_soft_skill]`, `mart_family_skill_gap[thin_coverage]`, `gate_results[passed]` | Whole number | Used as 0/1 filters |
| `stg_job[salary_min]`, `stg_job[salary_max]` | Decimal | Pay, never converted |
| `dim_source[source_url]`, `stg_job[source_url]`, `stg_course[source_url]`, `fact_family_path[source_url]` | Web URL | Makes the link clickable in a table |

### 3.3 Relationships

The model has 27 tables and 28 relationships. Every one is one to many, single direction, from the dimension to the mart, bridge or table that repeats its key.

| From (one side) | To (many side) | Cardinality | Cross filter | State |
|---|---|---|---|---|
| `dim_skill[skill_id]` | `mart_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single | Active |
| `stg_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_family_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_country_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_skill_gap[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_summary[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_source_family[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `fact_family_path[role_family]` | One to many | Single | Active |
| `stg_course[course_key]` | `fact_family_path[course_key]` | One to many | Single | Active |
| `dim_catalog[source]` | `stg_course[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_family[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_region[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many | Single | Active |
| `dim_source[source]` | `gate_results[source]` | One to many | Single | Active |
| `dim_country_region[region_group]` | `dim_country[region_group]` | One to many | Single | Active |
| `dim_source_region[region_group]` | `mart_source_region[region_group]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_reach[country_iso2]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_country_skill_gap[country_iso2]` | One to many | Single | Active |
| `dim_employment_type[employment_type_std]` | `mart_job_mix[employment_type_std]` | One to many | Single | Active |
| `dim_work_mode[work_mode]` | `mart_job_mix[work_mode]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `skill_daily[skill_id]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_family_skill[source]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_source_family_skill[role_family]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_source_family_skill[skill_id]` | One to many | Single | Active |
| `dim_source[source]` | `mart_source_country[source]` | One to many | Single | Active |
| `dim_country[country_iso2]` | `mart_source_country[country_iso2]` | One to many | Single | Active |

That is 28 relationships over 27 tables, all one to many, single direction, all active. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` (3 values) filters `dim_country` only; `dim_source_region` (5 values, including Worldwide) filters `mart_source_region` only. `dim_catalog` (the 4 course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related on purpose:** `pipeline_run` is a stand-alone run log with its own `source` column. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

**Rules for Power Query:** reference columns by name, never by position (columns are added between runs; `level_raw` was added to `stg_course`). Keep `country_iso2` as Text: the code NA is Namibia. Do not add null-replacement steps to key columns.

Only if you also load the unpublished posting-level tables for the local measures: `dim_skill[skill_id]` to `fact_job_skill[skill_id]`, `stg_job[job_key]` to `fact_job_skill[job_key]`, `dim_source[source]` to `stg_job[source]`, `dim_country[country_iso2]` to `stg_job[country_iso2]`, `Date[Date]` to `stg_job[posted_at]`, all one to many, single direction.

### 3.4 The date table

```dax
Date =
ADDCOLUMNS(
    CALENDAR(MIN(stg_job[posted_at]), MAX(stg_job[posted_at])),
    "Year", YEAR([Date]),
    "Month", FORMAT([Date], "MMM YYYY"),
    "Week", FORMAT([Date], "YYYY-\"W\"WW"),
    "Weekday", FORMAT([Date], "ddd")
)
```

Mark it as the date table, relate `Date[Date]` to `stg_job[posted_at]` and to `skill_daily[run_date]`. Trends read posting dates, never collection dates: a chart on the collection date spikes on every refresh day and shows nothing in between.

### 3.5 What is not published

Two files carry posting text and are excluded from the repository by the job APIs' terms: `stg_job` and `fact_job_skill`. Without a local run, every measure that reads them comes back blank: postings, demand share, gap index, salary, family volume. The mart tables still build, so pages that read a mart keep working.

The page sections say which visuals need the job tables. When you are building without them, keep the visual in place and let it show blank: a blank visual that you know about is easier to fix later than a page you quietly redesigned around missing data.

## 4. Slicers, filters and interactions

### 4.1 The five shared slicers

Put them on a hidden sync page, then use Sync slicers to show them on all eight pages. Each one is a dropdown, not a list, so the strip stays one line high.

| Slicer | Field | Default | Note |
|---|---|---|---|
| Source | `dim_source[source_name]` | All | Job boards and catalogues together, because page 1 compares them |
| Role family | `mart_family_summary[role_family]` | All | Drives the family visuals on pages 2 and 6 |
| Skill family | `dim_skill[family]` | All | The skill's own grouping, not the role family |
| Posting dates | `Date[Date]` | All | A between slicer, not a relative-date one: the feeds only carry recent weeks |
| Soft skills | `dim_skill[is_soft_skill]` | 0 | Kept as a slicer, not a page filter, so the reader can see what soft skills do |

Soft skills default to off on pages 3 and 5, and that default is the honest one to explain: they are the largest block of demand, so leaving them in would flatten every technical skill into noise. Page 3 keeps a KPI on soft skills precisely because the rest of the page hides them.

### 4.2 Filters

Page filters do the work that a slicer would only clutter. The recurring ones:

| Filter | Field | Value | Where |
|---|---|---|---|
| Current postings only | `stg_job[is_active]` | 1 | Pages 1, 2, 3, 7 |
| No duplicates | `stg_job[is_duplicate]` | 0 | Every visual that counts postings |
| Unfiltered feed | `stg_job[in_unfiltered_feed]` | 1 | Family volume on page 2, never on page 3 |
| Rankable skills | `mart_skill_gap[jobs]` | 30 or more | Pages 3 and 5, and the reason the scatter is readable |
| Free items | `stg_course[is_free]` | 1 | Page 4 headline cards only; the paid tail stays visible in the detail |

The unfiltered-feed filter is the one to get right. A family-targeted query returns whatever the query asked for, so hiring volume is read only from postings that arrived without a keyword filter. Page 2 says this in the card note, and page 1 keeps both counts so the difference is visible rather than hidden.

### 4.3 Drill-through

Two drill-through pages, both hidden:

- **Skill detail**, from any skill name: the postings behind it by family, the courses that teach it, its pay band, and its history from `skill_daily`. Target: `dim_skill[skill]`.
- **Family detail**, from any family name: its skills ranked by demand, the courses that cover them, and its path. Target: `mart_family_summary[role_family]`.

Keep them to one screen each. A drill-through that needs scrolling is a page, not a detail.

### 4.4 Tooltips

Build one report-page tooltip, a card-sized canvas with the count behind every rate: for a skill, postings, courses, gap index and the two shares; for a family, the two feeds side by side. Turn it on for the charts on pages 2, 3 and 5. This is where the counts live so the visuals can stay clean.

### 4.5 Bookmarks and navigation

- A **reset filters** button on the slicer strip: bookmark with all slicers cleared, action = bookmark.
- The **eight tabs** in the header: one button each, action = page navigation. Set the selected state by hand with two shapes per tab, because Power BI will not style the active tab for you.
- A **show the data** bookmark on page 4 that swaps the charts for the course table, so the page answers "which course exactly" without a second page.

### 4.6 Conditional formatting

| Where | Rule |
|---|---|
| Gap index bars and matrix cells | Data colour, red above 15, amber above 8, blue below |
| Scatter bubbles | Colour by the gap band, not by family: the page is about the gap |
| Thin coverage table | A light amber row background where `thin_coverage` is 1 |
| Gate results table | Pass in teal, fail in red, text only |
| Salary cells | Blank below the suppression threshold, and the count column explains why |

## 5. Page 1: Market overview

### The question

How big are the two sides of the comparison, and what are the limits of the sample? A reader who looks at one page only should leave with the size of the market, the size of the catalogue, and the honest caveats.

### What the page says

- The posting sample is large and the catalogue is smaller and technical, which is the tension the rest of the report lives in.
- The two sides are not collected the same way: postings come from job boards with their own geographies, courses come from open catalogues with their own subjects.
- The limits are on the page, not in a footnote: a reader who quotes a number can see what it does and does not cover.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Postings in the sample | Card | | `[Jobs]` | Tag: deduplicated. Note: unfiltered feed count |
| 2 | Course catalogue | Card | | `[Courses]` | Tag: free share, from `[Free Share]` |
| 3 | Skills tracked | Card | | `[Skills Tracked]` | Note: `[Skills Ranked]`, the skills worth ranking |
| 4 | Role families | Card | | `[Role Families]` | Tag: `[Role Families Ranked]` |
| 5 | Skills no course teaches | Card | | `[Uncovered Skills]` | Red: this is the report's headline gap |
| 6 | Postings by source | Clustered bar | `dim_source[source_name]` | `[Jobs]` | Data labels on, share in the tooltip, sorted descending |
| 7 | Course catalogue by provider | Clustered bar | `stg_course[provider]` | `[Courses]` | Top 4 by value, the tail folded into the tooltip |
| 8 | Where each source posts | 100% stacked bar | `dim_source[source_name]` | `[Jobs]` | Legend `stg_job[region_group]`; the bar is the board's own geography |
| 9 | Read this page with its limits | Text box | | | Five limits, each one a measured fact from another page |
| 10 | Source credit | Text box or table | `dim_source[source_name]` | `dim_source[source_url]` | Sits in the footer on every page |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Current postings | `stg_job[is_active]` | 1 | Page |
| No duplicates | `stg_job[is_duplicate]` | 0 | Page |
| Free items | `stg_course[is_free]` | 1 | Visuals 2 and 7 only |

### Build notes

KPI row is five cards of equal width across the full canvas; the tag is a small text box or a card with the title hidden, sitting on the card shape. Visuals 6 and 7 share the second band, 6 slightly wider because its labels are longer. Visual 8 and the limits box share the third band. The limits box is a text box, not a card with a title, so it reads as a note rather than a visual.

Without the job tables, visuals 1, 6 and 8 are blank. Keep 1 and 6 and put the catalogue side alone on the page until you run the pipeline locally.

<div class="pg"><img src="assets/powerbi/p1.svg" alt="Page 1 design: five KPI cards, postings by source, catalogue by provider, where each source posts, and the limits of the sample"></div>

## 6. Page 2: Role families

### The question

Which role families hire the most, and how far does one job board's own bias move that ranking? Hiring volume is read only from the unfiltered feed, because a family-targeted query returns whatever the query asked for.

### What the page says

- The ranking is stable at the top and thin at the bottom, and the family that fits nowhere is large enough to name rather than hide.
- The same family can move by several points between two boards, so any single-board claim about a family is a claim about that board.
- Every board leans somewhere, and the mix inside each source is the evidence.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Postings per role family | Clustered bar | `mart_family_summary[role_family]` | `[Family Jobs]` | All fifteen, sorted descending, unclassified shown not hidden |
| 2 | One board, two pictures | Dumbbell | `mart_family_summary[role_family]` | `[Family Share]` and `[Himalayas Share]` | Two points per family on one axis, gap in points at the end |
| 3 | Family mix inside each source | 100% stacked bar | `dim_source[source_name]` | `[Jobs]` | Legend `stg_job[role_family]`, top six families plus the rest |
| 4 | Top skills of the selected family | Table | `mart_family_skill_gap[skill]` | `jobs`, `demand_share` | Filtered by the family slicer, sorted by demand |
| 5 | Family share table | Table | `role_family`, `jobs_unfiltered_feed`, `share_of_unfiltered_feed`, `share_of_himalayas_feed` | | Optional: the numbers behind visual 2, for a reader who wants them |

The dumbbell is not a native Power BI visual. Build it as a line chart with two series and the line turned off, or as a scatter with two points per family and a custom visual from AppSource. If neither fits, a clustered bar with two series does the same job with less elegance.

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Unfiltered feed | `stg_job[in_unfiltered_feed]` | 1 | Visuals 1 and 3 |
| Current postings | `stg_job[is_active]` | 1 | Page |
| No duplicates | `stg_job[is_duplicate]` | 0 | Page |

### Build notes

The family bars take the left two thirds of the second band and the dumbbell the right third. Fifteen rows need a small font and a row height you set by hand: if the labels collide, drop to the top ten families and keep the rest in the tooltip. The mix strip and the top-skills table share the third band.

`Family Feed Jobs` reads `jobs_unfiltered_feed`, not `jobs_all_sources`: the two differ by design, and the KPI on page 1 uses the whole sample. Say so in the card note, because a reader will compare the two pages.

<div class="pg"><img src="assets/powerbi/p2.svg" alt="Page 2 design: postings per role family, the same families on two feeds, family mix inside each source, and the top skills of one family"></div>

## 7. Page 3: Skill demand and pay

### The question

Which skills do postings ask for most, inside which families, and what is paid where pay is stated? Pay is shown only where a posting states it, in USD only, with the count beside it.

### What the page says

- Demand concentrates in a handful of skills that every family asks for, and those are the skills the catalogue covers least well.
- The families differ in what they ask for far more than they differ in how much they ask: the heatmap is the shape of each family's work.
- Pay is stated by a minority of postings and rises with seniority, not with how often a skill is asked for.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Most asked hard skill | Card | | `[Top Skill]` | Soft skills off, so the answer is a technical skill |
| 2 | Soft skills, share of mentions | Card | | `[Soft Skill Share]` | The page hides them; the card says why it matters |
| 3 | Skills worth ranking | Card | | `[Skills Ranked]` | The threshold behind every ranked visual |
| 4 | Postings stating USD pay | Card | | `[Salary Coverage %]` | Note: `[Salary Stated Jobs]` |
| 5 | Senior pay against entry | Card | | `[Senior to Entry]` | One number for the pay ladder |
| 6 | Demand against supply, top hard skills | Bullet | `dim_skill[skill]` | `[Demand Share]`, `[Supply Share]` | Bar is demand, dot is supply, sorted by demand |
| 7 | Where each family asks for what | Matrix | Rows `mart_family_skill_gap[role_family]`, columns `dim_skill[family]` | `[Family Demand Share]` | Conditional formatting, no scale below one percent |
| 8 | Stated pay by role family | Range bar | `mart_family_summary[role_family]` | `[Salary Mid USD]` | Median with the middle fifty percent behind it |
| 9 | Pay by seniority | Column | `stg_job[seniority]` | `[Salary Mid USD]` | Entry to executive, ordered by the pay ladder not the alphabet |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Soft skills | `dim_skill[is_soft_skill]` | 0 | Page; the reader can clear it from the slicer |
| Rankable | `mart_skill_gap[jobs]` | 30 or more | Visuals 6 and 7 |
| USD only | `stg_job[currency]` | USD | Visuals 4, 8 and 9 |
| Suppression | `[Salary Sample USD]` | 10 or more | Visuals 8 and 9; blank below it, never zero |

### Build notes

The bullet chart is a bar chart with a second series set to a marker: in Power BI, add the supply measure to the line series of a line-and-clustered-column chart, or use a custom bullet visual. If you build it as a plain bar chart, the point is lost, so do not skip the marker.

The matrix needs a fixed sort on both axes, or it will reorder itself when a filter changes: sort families by postings and skill families by the dictionary order, both by a sort column you add in Power Query.

`Avg Min Salary USD` returns blank below ten postings, on purpose. The table and the cards carry the count so a blank reads as "too few rows", not as "no pay".

<div class="pg"><img src="assets/powerbi/p3.svg" alt="Page 3 design: demand against supply for the top hard skills, a family by skill family heatmap, stated pay by family, and pay by seniority"></div>

## 8. Page 4: Course supply

### The question

What do the free catalogues actually teach, by provider, by skill family, by level and by length, and what do they miss? Every course row keeps its URL, so a reader can open the course.

### What the page says

- The catalogue is deep in a few technical families and thin everywhere else, and it is built of short modules rather than courses.
- A large part of it names none of the tracked skills: the catalogue is bigger than the part that is comparable to the market.
- The missing families are partly a source problem, not only a market one, and the page says which sources refused access.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Catalogue items | Card | | `[Courses]` | |
| 2 | Free | Card | | `[Free Share]` | Note: paid items kept and flagged, not dropped |
| 3 | Median length | Card | | `[Median Hours]` | Note: `[Hours Known %]`, how much states a length |
| 4 | Teaching a tracked skill | Card | | `[Courses Teaching a Skill]` | The comparable part of the catalogue |
| 5 | With a certificate | Card | | `[Certificate Share]` | Credential versus open material |
| 6 | Course-skill links by skill family | Clustered bar | `dim_skill[family]` | `[Course-Skill Links]` | A course counts once per skill it teaches |
| 7 | Level, as the source states it | Column | `stg_course[level]` | `[Courses]` | Keep the source's own words, including "not stated" |
| 8 | Length, where stated | Column | A length band column on `stg_course` | `[Courses]` | Four bands; blanks excluded, never zero |
| 9 | Skills the catalogue does not teach | Table | `mart_skill_gap[skill]`, `family`, `jobs`, `courses` | | `courses` is zero and `jobs` is at least thirty |
| 10 | What this page cannot see | Text box | | | The blocked sources, by name |
| 11 | Course links | Table | `title`, `provider`, `level`, `duration_hours`, `source_url` | | The drill target behind visual 9 |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Free items | `stg_course[is_free]` | 1 | Visuals 1, 2 and 7 |
| Has a length | `stg_course[duration_hours]` | Not blank | Visual 8 |
| Rankable | `mart_skill_gap[jobs]` | 30 or more | Visual 9 |

### Build notes

The length band is a calculated column, not a measure, because it is a category:

```dax
Length Band =
SWITCH(
    TRUE(),
    ISBLANK(stg_course[duration_hours]), "not stated",
    stg_course[duration_hours] < 2, "under 2 h",
    stg_course[duration_hours] < 10, "2 to 10 h",
    stg_course[duration_hours] < 40, "10 to 40 h",
    "40 h or more"
)
```

Set the sort order on that column with a small sort table, or the bands will sort alphabetically.

<div class="pg"><img src="assets/powerbi/p4.svg" alt="Page 4 design: course-skill links by skill family, level, length, the skills nothing teaches, and what the page cannot see"></div>

## 9. Page 5: Gap analysis

### The question

Which skills are under-served by free courses, and which are oversupplied? A skill needs enough postings before it is ranked, so the scatter is not dominated by skills that appear twice.

### What the page says

- The gap is not where a technical reader expects it: it sits in the commercial and operational skills that every family asks for and the open catalogues barely teach.
- Almost nothing is oversupplied, which says the catalogue is not chasing the market, it simply ignores parts of it.
- The gap repeats inside families, not only across the whole sample, so it is not an artefact of the mix.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Skills with no course | Card | | `[Uncovered Skills]` | Red, the page's reason to exist |
| 2 | High demand, low supply | Card | | `[High Demand Low Supply]` | The quadrant, counted |
| 3 | Thin coverage pairs | Card | | `[Thin Coverage Skills]` | Note: `[Thin Coverage %]` |
| 4 | Over-supplied skills | Card | | `[Oversupplied Skills]` | Teal, because it is good news and rare |
| 5 | Worst gap index | Card | | `MAXX` of `[Gap Index]` | The single worst skill, named in the note |
| 6 | Supply against demand | Scatter | X `[Supply Share]`, Y `[Demand Share]`, details `dim_skill[skill]` | Size `[Skill Job Count]`, colour `[Gap Quadrant]` | Reference lines at one percent of courses and five percent of postings |
| 7 | Ranked gap index | Clustered bar | `dim_skill[skill]` | `[Gap Index]` | Top twelve, sorted descending, data labels on |
| 8 | Nothing in the catalogue teaches these | Table | `skill`, `jobs`, `courses` | | The uncovered skills, by postings |
| 9 | Thin coverage by family | Bar | `mart_family_skill_gap[role_family]` | Count of `thin_coverage` rows | Where the gap repeats inside a family |

The scatter needs a zoom: plot only skills whose supply share is under a few percent, or the one over-supplied skill stretches the axis and the cluster collapses into the corner. Put the excluded skill in the card note.

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Rankable | `mart_skill_gap[jobs]` | 30 or more | Visuals 6, 7 and 8 |
| Soft skills | `dim_skill[is_soft_skill]` | 0 | Page |
| Thin only | `mart_family_skill_gap[thin_coverage]` | 1 | Visual 9 |

### Build notes

`Gap Index` divides by supply share with a floor, so a skill taught by no collected course still ranks instead of dividing by zero. The floor changes the top of the ranking, so it is stated in the card note and in the measure's purpose line: a reader will ask.

Label the scatter with the skill name, not the id, and turn on "show items with no data" off. If the labels collide, use a numbered label and a legend box, as the design does.

<div class="pg"><img src="assets/powerbi/p5.svg" alt="Page 5 design: supply against demand as a labelled scatter, the ranked gap index, the skills nothing teaches, and thin coverage by family"></div>

## 10. Page 6: Learning paths per family

### The question

For one role family, how much of its required skill set can the collected free courses cover, and in what order should a learner take them? A path is built from the family's top required skills, adding the course that covers the most uncovered skills at each step.

### What the page says

- Every family is covered partly, and the best covered families are the technical ones: the catalogue is shaped like the market only where the market is technical.
- A path is short, and its length is set by the catalogue, not by the family's real requirements.
- The skills no course adds are the same skills pages 3 and 5 flag, which is what makes the report one argument rather than seven pages.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Families with a path | Card | | `[Families With a Path]` | |
| 2 | Average coverage | Card | | `[Average Coverage]` | Across families, not across rows |
| 3 | Best covered | Card | | `MAX([Path Coverage %])` | Family named in the note |
| 4 | Worst covered | Card | | `MIN([Path Coverage %])` | Family named in the note |
| 5 | Longest path | Card | | `MAX([Path Hours])` | Hours are listed hours, never estimated |
| 6 | Coverage by family | Bar | `fact_family_path[role_family]` | `[Path Coverage %]` | Sorted by coverage, the count of covered skills in the label |
| 7 | The path, step by step | Table | `step`, `title`, `provider`, `hours`, `new_skills`, `covered_after`, `source_url` | | Sorted by step; the URL column as Web URL |
| 8 | Where the path stops | Table | `role_family`, the required skills with no course | | The missing third, by family |
| 9 | How a path is built | Text box | | | Four lines, so the reader knows the rule |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| One family | `fact_family_path[role_family]` | Single select | Page |
| Hours stated | `fact_family_path[hours]` | Not blank | Visual 5, so unknown hours are not counted as zero |

### Build notes

The family slicer is single-select on this page and nowhere else: a path is one path, and two families on one page would be two tables. Set the slicer to single select in its format pane, and let the other pages keep the multi-select one.

`Path Coverage %` reads the last step through `MAX`: `covered_after` and `required` are cumulative along the path, so the final row carries the total. Do not average the column, or a four-step path will look better than a three-step one for the wrong reason.

<div class="pg"><img src="assets/powerbi/p6.svg" alt="Page 6 design: coverage by family, the step-by-step path for one family, where the path stops, and how a path is built"></div>

## 11. Page 7: Trends and pipeline health

### The question

How does the picture move over time, and can the numbers be trusted? Trends use posting dates, never the date the pipeline ran, and weeks with too few postings are hidden rather than drawn as a drop.

### What the page says

- The history is short: the trend lines show a shape forming, not a trend, and the page says so in the card note.
- The pipeline is healthy in the way that matters: the gates ran, they passed, and the one source that failed said so instead of returning an empty result.
- Freshness is the number to check before quoting anything else on the report.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Quality gates | Card | | `[Gate Pass Rate]` | Note: passed of run |
| 2 | Sources reporting | Card | | `[Sources Reporting]` | |
| 3 | Sources in error | Card | | `[Sources In Error]` | Red even when it is zero: the card is a check, not a score |
| 4 | Raw to clean | Card | | `[Raw to Clean]` | How much of what arrived survived cleaning |
| 5 | Runs recorded | Card | | `[Runs Recorded]` | The depth of the history behind the trends |
| 6 | Share of postings by family, by week | Line | `Date[Week]`, legend `stg_job[role_family]` | `[Demand Share]` | One board only; weeks under thirty postings filtered out |
| 7 | Posting dates per source | Table | `dim_source[source_name]`, `MIN(posted_at)`, `MAX(posted_at)`, `[Jobs]` | | What the dates actually cover |
| 8 | Rows kept per source | Column | `pipeline_run[source]` | `[Records Clean]` | Latest run only |
| 9 | Quality gates, this run | Donut | `gate_results[passed]` | `[Gates Run]` | Two slices, pass and fail, and the count in the middle |
| 10 | Freshness | Card | | `[Freshness Flag]` | The one word to read before quoting anything |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Latest run | `gate_results[run_date]` | Latest | Visuals 1 and 9 |
| Latest run | `pipeline_run[run_date]` | Latest | Visuals 2, 3, 4 and 8 |
| Weekly volume | Count per week | 30 or more | Visual 6, a visual-level filter on the count |

### Build notes

The weekly line reads one board on purpose. Feeds list current openings sorted by recency, so older weeks are thin because postings expired, not because hiring fell; pooling boards with different histories would draw that artefact as a trend.

`Hours Since Last Pull` and `Freshness Flag` are the two measures to put on the hidden tooltip of every page: a reader should be able to ask "how old is this" anywhere.

## 12. Page 8: Countries

### The question

Where are the postings, and does the skills gap look the same in each place? The page answers two things a global average hides: how much of the sample can be placed in a country at all, and which skills the courses leave uncovered in the countries with enough postings to say.

### What the page says

The figures below come from the 4 December run. The page recomputes all of them, so read them as the shape to expect.

- The map is a map of the placed postings only. 18,786 of 21,626 current postings (86.9%) resolve to exactly one country; 2,840 (13.1%) do not, and the page states that share instead of hiding it. The largest reasons are text no country could be read from (888), remote-only locations (592) and a region phrase with no country (447).
- Placement is concentrated. The United States holds 39.8% of the placed postings, Germany 12.7% and the United Kingdom 9.3%; the five largest countries hold 72.0%. A country comparison is a comparison of the top ten, not of 92 equals.
- Most placements rest on the text itself: 63.5% of placed postings name the country, and the rest are read from a known city or place. The split is on the page because the second kind is a lookup, not a statement by the employer.
- Reach is wider than placement. 141 countries appear only inside postings that list several countries, and 12,640 posting-country mentions come from such lists. A listed posting appears once in each country it names, so the listed figure is shown beside the placed figure and never added to it.
- The skill gap is not the same everywhere. Only 30 countries have the 30 placed postings the skill comparison needs, and in each of them the same technical skills sit uncovered against a catalogue that is global. The country view says where the demand is; the catalogue side does not vary by country, and the card note says so.
- The sample also differs by where it was collected: the remote-first boards and the employer boards place postings in different regions, and work mode and employment type are stated for a minority of postings. The page gives the stated share next to every share of a stated value.

### Visuals

| # | Visual | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Placed postings | Card | | `[Placed Jobs]` | Note: `[Placed Share]` of current postings |
| 2 | Not placed | Card | | `[Unplaced Jobs]` | Amber. Note: `[Unplaced Share]`; this is the cost of the map |
| 3 | Countries placed | Card | | `[Countries Placed]` | Note: `[Countries Ranked]` have enough postings to compare |
| 4 | Top country | Card | | `[Top Country]` | Tag: `[Top Country Share]` of placed postings |
| 5 | Top five together | Card | | `[Top Five Countries Share]` | The concentration in one number |
| 6 | Postings by country | Filled map | `mart_country_summary[country]` | `[Country Jobs]` | Colour saturation, the unplaced share stated in the title note |
| 7 | Largest countries | Bar | `mart_country_summary[country]` | `[Country Jobs]` | Top 12, data labels on, share in the tooltip |
| 8 | Named or read from a place | 100% stacked bar | `mart_country_summary[country]` | `[Named Country Jobs]`, `[Place Country Jobs]` | Top 12 by postings; shows where placement rests on a lookup |
| 9 | Why postings were not placed | Bar | `mart_country_coverage[unresolved_reason]` | `[Unplaced Jobs]` | Filter `country_method` = unresolved; sorted descending |
| 10 | Placement by source | 100% stacked bar | `dim_source[source_name]` | `[Coverage Jobs]` | Legend `mart_country_coverage[country_method]`: named, place, unresolved |
| 11 | Placed against listed | Clustered bar | `mart_country_reach[country]` | `[Single Country Jobs]`, `[Listed Country Mentions]` | Top 10 by reach. Note: listed postings repeat across countries |
| 12 | Countries reached only through lists | Card | | `[Countries Listed Only]` | Note: `[Countries Reached]` in all |
| 13 | Skills the courses leave uncovered, by country | Matrix | Rows `mart_country_skill_gap[skill]`, columns `[country]` | `[Country Gap Index]` | Top 12 skills by `[Country Priority Score]`; countries by postings; soft skills off; conditional colour as in 4.6 |
| 14 | Demand for the skill, by country | Clustered bar | `mart_country_skill_gap[country]` | `[Country Skill Demand]` | Follows the skill chosen in the matrix |
| 15 | Top gap skill, per country | Table | `country`, `[Country Top Gap Skill]`, `[Country Skill Demand]`, `[Country Gap Index]`, `[Country Thin Skills]` | | Countries with 30 or more placed postings only |
| 16 | Region of each source | 100% stacked bar | `mart_source_region[source]` | `[Source Region Share]` | Legend `region_group`; the geography each board brings |
| 17 | Role family mix by source | 100% stacked bar | `mart_source_family[source]` | `[Source Family Share]` | Legend `role_family`, top 6 and the rest. Note: some sources are collected by family query, so this is mix, not hiring volume |
| 18 | Work mode, stated only | Donut | `mart_job_mix[work_mode]` | `SUM(mart_job_mix[jobs])` | Filter work_mode not unknown. Note: `[Work Mode Stated Share]` state it |
| 19 | Employment type, stated only | Bar | `mart_job_mix[employment_type_std]` | `SUM(mart_job_mix[jobs])` | Filter not unknown. Note: `[Employment Stated Share]` |
| 20 | Two kinds of board | Clustered column | `mart_job_mix[source_kind]` | `SUM(mart_job_mix[jobs])` | Legend `work_mode`; keeps the remote boards and the employer boards from being read as one sample |
| 21 | Read this page with its limits | Text box | | | Four limits, each one a measured fact from the cards above |

### Filters

| Filter | Field | Value | Scope |
|---|---|---|---|
| Single country only | `mart_country_summary[country_iso2]` | Not blank | Visuals 6, 7, 8 |
| Unresolved only | `mart_country_coverage[country_method]` | unresolved | Visual 9 |
| Enough postings | `mart_country_skill_gap[country_jobs]` | 30 or more | Visuals 13, 14, 15 |
| Soft skills off | `dim_skill[is_soft_skill]` equivalent, `mart_country_skill_gap[is_soft_skill]` | 0 | Visual 13, by default |
| Stated values only | `mart_job_mix[work_mode]`, `[employment_type_std]` | Not unknown | Visuals 18, 19 |

### Build notes

Use a page-level country slicer (a dropdown on `dim_country[country]`) in place of the shared five; it does not sync. A click on a country in the map or the bar then cuts the matrix, the table and the reach bar, because `dim_country` relates to all three country marts.

The listed figure is the trap on this page. `[Listed Country Mentions]` counts a posting once for every country it names, so it never goes in a card, a total or a share of postings. It sits only in visual 11 and visual 12, labelled as mentions. `[Single Country Jobs]` is the one that adds up to `[Placed Jobs]`: check that sum before building anything else on the page.

The gap index here divides country demand by global course supply, because the catalogues are not country-specific. A high index in one country says that demand is concentrated there, not that its courses are worse. Say so in the note of visuals 13 and 14.

Without the job tables, visuals 1 to 15 and 21 still work: they read marts only. `[Dedup Check]` is the one measure on this page's neighbours that needs `stg_job`.

Design: the page 8 render is drawn in the new look once page 1 is approved; the white-card images above belong to the old look and are not used for this page.

## 13. Build order

1. Load the 27 tables, set the types, and add the 28 relationships (plus the Date table and its one relationship). Nothing else until a `COUNTROWS` on each table returns what the file holds.
2. Build the date table and mark it. A wrong date table breaks page 7 quietly.
3. Run the query in [DAX-Measures.md](DAX-Measures.md) once. If `[Jobs]` and `[Courses]` return numbers, the model is sound; if not, fix the model before touching a visual.
4. Build page 1 and stop. Five cards and two bars that agree with the file mean the model is right, and every later page is repetition.
5. Build pages 2 to 8 in order. Each one introduces one new pattern: two feeds, a matrix, a range, a scatter, a path, a health block, a map.
6. Add the interactions last: sync the slicers, wire the tabs, build the tooltip page and the drill-throughs.
7. Publish, then check one number per page against the site, which is built from the same warehouse.

## 14. Checklist before you publish

1. The five KPI cards on page 1 match `[Jobs]`, `[Courses]`, `[Skills Tracked]`, `[Role Families]` and `[Uncovered Skills]` computed by hand in the model.
2. Every page shows the same five slicers, and clearing one on page 3 changes page 5.
3. Soft skills are off by default on pages 3 and 5, and the slicer still lets a reader turn them on.
4. Every rate on every page has its count in the tooltip or in a column beside it.
5. The pay visuals are blank, not zero, where the sample is under the suppression threshold.
6. The scatter excludes the over-supplied skill and says so in the note.
7. The path page is single-select and the path table is sorted by step.
8. The freshness card reads the latest run, and the gate card reads the same run as the gate table.
9. The source footer is on every page and its links open.
10. The eight tabs navigate, the active tab is styled, and reset filters clears every slicer.
11. On page 8, `[Placed Share]` and `[Unplaced Share]` add to 100%, and the map note states the unplaced share in the same words as the card.
12. `[Dedup Check]` is zero, and no page adds `[Listed Country Mentions]` into a total.

<div class="pg"><img src="assets/powerbi/p7.svg" alt="Page 7 design: weekly family share, posting dates per source, rows kept per source, and the quality gates"></div>

