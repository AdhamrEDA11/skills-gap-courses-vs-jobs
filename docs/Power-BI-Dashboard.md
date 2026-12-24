# Power BI dashboard

> Eight analysis pages, designed and specified: the question each page answers, the visual with the exact field in each well, the measure behind it, the filters, the layout, and the order to build it in.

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
- [10. Page 6: Coverage paths per role family](#10-page-6-coverage-paths-per-role-family)
- [11. Page 7: Trust and trends](#11-page-7-trust-and-trends)
- [12. Page 8: Geography](#12-page-8-geography)
- [13. Build order](#13-build-order)
- [14. Checklist before you publish](#14-checklist-before-you-publish)

<!-- /toc -->

## 1. How to read this document

The page images are design references, drawn from one run of the pipeline so the shapes, the ranking and the density are real. Every value on them is computed live by the report you build, so read the images for layout, order and intent, and never as fixed numbers. Each image names the published day it was drawn from in its own footer, and the figures on it are that day's: the images are computed from the published set the model reads, which is written after the prose around them, so the footer is how a reader tells which day a shape belongs to. Where a page needs posting-level detail that is not published in the repository, the image borrows the same figures the public site shows for that run.

Each page section has the same parts: the question the page answers, what the page says in words, the six cards of the KPI row with the measure behind each, a table with all six panels and the field in each well, the three cells of the insight strip, the filters and build notes, and a full-page design of the finished page at the end. The measures are named here and defined in [DAX-Measures.md](DAX-Measures.md): `dashboard/Measures-query.dax` defines every one of them once, on the table `Measures`, and returns one row per measure with its value, so nothing in this document repeats the DAX.

Power BI Desktop was not available while this was written, so none of it has been executed in the product. The DAX is written against the column names the exports carry and checked with equivalent SQL against the warehouse. Expect to fix small things on the first pass, mostly field names and sort orders.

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

One colour means one thing on all eight pages: blue is always the posting side or the primary series, teal always the course side or a pass, amber always the second feed or a caution, red always a gap. A reader who learns the palette on page 1 reads the other six faster.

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
| `dim_source.csv` as `dim_source` | One row per source (jobs and courses) | Source name, URL and licence terms |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The course catalogs; filters `stg_course` only |
| `dim_role_family.csv` as `dim_role_family` | One row per role family | Includes the unassigned bucket, flagged `is_unclassified` |
| `dim_country_region.csv` as `dim_country_region` | One row per region group of countries (3) | Filters `dim_country` only |
| `dim_source_region.csv` as `dim_source_region` | One row per region group of postings (5, incl. Worldwide) | Filters `mart_source_region` only |
| `dim_employment_type.csv`, `dim_work_mode.csv` | One row per value | Filter `mart_job_mix` |
| `dim_catalog.csv` as `dim_catalog` | One row per course source | The 4 catalogs; filters `stg_course` only |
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
| `stg_job.csv` and `fact_job_skill.csv` | Job level, not published | Run `pipeline/ops/run.py` locally to create them |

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

The model has 34 data tables and 33 relationships, plus the calculated `Date` table and its 18: 36 tables and 51 relationships in all. Every one is one to many, single direction, from the dimension to the mart, bridge or table that repeats its key.

| From (one side) | To (many side) | Cardinality | Cross filter | State |
|---|---|---|---|---|
| `dim_skill[skill_id]` | `mart_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `fact_course_skill[skill_id]` | One to many | Single | Active |
| `dim_course[course_key]` | `fact_course_skill[course_key]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_family_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_country_skill_gap[skill_id]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_skill_gap[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_family_summary[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `mart_source_family[role_family]` | One to many | Single | Active |
| `dim_role_family[role_family]` | `fact_family_path[role_family]` | One to many | Single | Active |
| `dim_course[course_key]` | `fact_family_path[course_key]` | One to many | Single | Active |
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
| `dim_source[source]` | `mart_course_provider[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_level[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_hours[source]` | One to many | Single | Active |
| `dim_source[source]` | `mart_course_provider_skill[source]` | One to many | Single | Active |
| `dim_skill[skill_id]` | `mart_course_provider_skill[skill_id]` | One to many | Single | Active |

That is 33 relationships between the 34 data tables, plus the 18 the Date table adds, 51 in all, each one to many, single direction, all active. The four course aggregates take no Date relationship: they are rebuilt every run and carry no `run_date`. Four marts hold one row per key (`mart_skill_gap`, `mart_family_summary`, `mart_country_summary`, `mart_country_reach`). Still set them to One to many: Power BI forces a one-to-one relationship to filter both ways, and a filter on a mart must never climb into its dimension. (Not run in Power BI here: if Desktop will not accept One to many on a unique column, drop those four relationships and filter the marts by their own key column.)

**Related on purpose:** region is two dimensions. `dim_country_region` filters `dim_country` only; `dim_source_region` (including Worldwide) filters `mart_source_region` only. `dim_catalog` (the course sources) filters `stg_course`; `dim_source` (job and course sources) filters the job marts and `gate_results`.

**Not related to a dimension:** `pipeline_run` is a run log with its own `source` column, and its only relationship is the Date table's, so a selected day shows that day's sources. A slicer on it cannot filter `dim_source` or anything else. Delete any relationship Power BI created that is not in the table above (it auto-detects by column name, and `source`, `region_group` and `role_family` appear in many tables).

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

- The posting sample is large and the catalogue is smaller and technical, which is the tension the rest of the report lives in: 23,345 postings against 8,053 courses.
- The posting sample is not a census: himalayas is read at a fixed depth, the most recent 7,800 of the 123,478 records the board reports (6.3%), so its rows are a recency window on that board rather than its total.
- A posting is counted once: separate listings for the same company and title count separately when they resolve to different countries, and a single listing that names several countries still counts once. That is the definition behind every duplicate figure on this page.
- The two sides are not collected the same way: postings come from eight boards with their own geographies, courses come from eight catalogues with their own subjects.
- The limits are on the page, not in a footnote: a reader who quotes a number can see what it does and does not cover.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Postings | `[Total Jobs]` | `current` | after dedup; feed `[Feed Jobs]` |
| 2 | Course catalogue | `[Courses]` | `[Free Share]` | 8 providers, four open catalogues |
| 3 | Skills tracked | `[Skills Tracked]` | `[Soft Skills]` soft | `[Skills Ranked]` asked for 30+ times |
| 4 | Role families | `[Role Families]` | `ranked` | `[Role Families Ranked]` hold 30+ postings |
| 5 | Countries placed | `[Countries Placed]` | `[Placed Jobs]` | `[Placed Share]` of postings placed |
| 6 | Skills no course teaches | `[Uncovered Skills]` | `gap`, red | asked for 30+ times |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Postings by source | Bar | `dim_source[source_name]` | `[Total Jobs]` | share of the total on the right; the tail is folded |
| 2 | Course catalogue by provider | Bar | `stg_course[provider]` | `[Courses]` | the eight catalogues, none folded |
| 3 | Where each source posts | 100% stacked bar | `dim_source[source_name]` | `[Total Jobs]` | legend `dim_source_region[region_group]`; job boards only |
| 4 | Postings by country | Bar | `dim_country[country]` | `[Placed Jobs]` | share of the placed total, not of the sample |
| 5 | Level, as each source states it | Column | `mart_course_level[level]` | `[Courses]` | the source's own word; 783 state none |
| 6 | Read this page with its limits | Text | | | five limits, each a measured fact from another page |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | 23,345 postings meet 8,053 courses | two samples of different worlds, and the catalogue is the smaller one |
| What you do with it | Read every later page as a ratio, not a count | a share of 23,345 is a different claim from a share of 8,053 |
| What it is worth | 570 items (7.1%) carry a certificate | so a recommendation from this report costs a learner time, not money |

### Filters

The five shared slicers sit on the strip above the cards and are synced to all eight pages: `dim_source[source_name]`, `dim_role_family[role_family]`, `dim_skill[family]`, `Date[Date]`, and the soft-skill switch on `dim_skill[is_soft_skill]`. Page-level: none. The source footer repeats the eight source names and their links.

### Build notes

Six cards of equal width across the canvas, then a 3 x 2 grid of panels, then the three-cell strip, then the footer. Every card carries a title, one line of note, and its visual; the note is where the definition lives, so no card needs a legend. Panels 1, 2 and 4 are sorted descending and their bars start at zero. Without the job tables, panels 1, 3, 4 and 5 fall back to the catalogue side only, which is why the page keeps the catalogue panels first.

<div class="pg"><img src="assets/powerbi/p1.svg" alt="Page 1 design: six cards, postings by source, the catalogue by provider, where each source posts, postings by country, level as stated, and the limits of the sample"></div>

## 6. Page 2: Role families

### The question

Who hires most, and how far does one job board move the ranking? The page exists to stop a reader quoting a family share as if every board agreed with it.

### What the page says

- Two families hold 37.2% of the unfiltered feed: sales and business development 20.2% and software development 17.0%.
- The ranking is partly a board effect: hardware and research is 10.3% of the sample and 3.9% of one board, a six point swing.
- 9.4% of postings fit no family, and the page shows them rather than hiding them, because a hidden bucket inflates every other share.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Largest family | `[Family Share of Feed]` | `[Largest Family]` | the family with the most postings |
| 2 | Second family | `[Family Share of Feed]` for the runner-up | the family name | |
| 3 | Hardware & research | `[Family Share of Feed]` | `pts` | against its share of one board |
| 4 | Unclassified | `[Unassigned Share]` | `shown, never hidden` | |
| 5 | Families with 30+ | `[Role Families Ranked]` | `ranked` | of `[Role Families]` in the sample |
| 6 | USD pay stated | `[Salary Coverage %]` | `[Salary Stated Jobs]` | postings that can speak about pay |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Postings per family | Bar | `mart_family_summary[role_family]` | `[Family Feed Jobs]` | every posting, one family each; the tail is folded |
| 2 | One board against the whole sample | Dumbbell | `dim_role_family[role_family]` | `[Family Share of Feed]` vs `[Family Share of Himalayas Feed]` | delta in points at the right; both series in the legend |
| 3 | Family share inside each board | Heatmap | five largest families by `dim_source[source_name]` | `[Source Family Share]` | each cell is a share of that board, so rows add to 100 |
| 4 | What the largest family asks for | Table | `dim_skill[skill]` | `[Family Skill Jobs]`, `[Family Demand Share]`, `[Skill Course Count]` | the skills it names most often |
| 5 | Families that state pay | Bar | `mart_family_summary[role_family]` | `[Salary Coverage %]` | share of the family's postings with a USD figure |
| 6 | Where the unclassified postings come from | Bar | `dim_source[source_name]` | `[Family Feed Jobs]` for `Other / unclassified` | by board, so the bucket is attributable |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | Two families hold 37.2% of the unfiltered feed | sales and software lead, and one board reorders the rest |
| What you do with it | Never quote a family share without its board | hardware is 10.3% of the sample and 3.9% of one board |
| What it is worth | 9.4% fits no family | a classifier that hid them would overstate every other family |

### Filters

Same five shared slicers. `dim_role_family[role_family]` is the one a reader touches here: selecting a family turns panels 1, 2 and 5 into that family's row and leaves the heatmap as the comparison.

### Build notes

Panel 2 is the page's argument, so it gets the widest card and a legend rather than a note-only key. The heatmap's denominator is each board, not the sample, and the note says so; a reader who reads a column instead of a row gets a different question, which is why the column headers are rotated and the row labels are full board names. Panel 6 exists to make the unclassified bucket traceable: without it the 9.4% card is a number a reader has to trust.

<div class="pg"><img src="assets/powerbi/p2.svg" alt="Page 2 design: six cards, postings per family, one board against the sample, family share inside each board, the largest family's skills, families that state pay, and where the unclassified postings come from"></div>

## 7. Page 3: Skill demand and pay

### The question

What do postings actually ask for, how much of it is taught, and where can pay be seen at all? This is the page a reader uses to pick a skill, so every share on it carries its count.

### What the page says

- Collaboration is named by 64.9% of postings, and the five most asked skills are all soft: 23.3% of every skill mention is a soft skill.
- The catalogue is built for the technical half: Recruiting is the most asked hard skill at 19.5% and is taught by 0 of the catalogue's courses.
- Pay is visible in a usable annual USD figure for 9.3% of postings, and the panels show each posting's own currency, so they describe a sample of a sample and say so.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Top skill named | `[Demand Share]` for `[Top Skill]` | the skill name | |
| 2 | Soft skills | `[Soft Skill Share]` | `[Soft Skill Mentions]` | of every skill mention |
| 3 | Skills ranked | `[Skills Ranked]` | `ranked` | of `[Skills Tracked]`, 30+ postings |
| 4 | Hard skill leader | `[Demand Share]` of the top hard skill | the skill name | |
| 5 | USD pay stated | `[Salary Coverage %]` | `[Salary Stated Jobs]` | of postings, in their own currency |
| 6 | Taught by nothing | `[Uncovered Skills]` | `gap` | skills with 30+ postings |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Demand against supply, top hard skills | Bullet | `dim_skill[skill]` | `[Demand Share]` vs `[Supply Share]` | the bar is share of postings, the ring is share of course links; both in the legend |
| 2 | Family by skill family | Heatmap | `dim_role_family[role_family]` x `dim_skill[family]` | `[Family Skill Lift]` | each cell is a per cent of that family's own mentions |
| 3 | The twelve most asked skills | Table | `dim_skill[skill]` | `[Skill Job Count]`, `[Demand Share]`, `[Skill Course Count]` | the skill, its family, its postings and its courses |
| 4 | Soft skills, and what teaches them | Bar | `dim_skill[skill]` where soft | `[Skill Job Count]` | course links in the right column, so the gap is visible |
| 5 | Where pay is stated at all | Bar | `mart_family_summary[role_family]` | `[Salary Coverage %]` | share of the family's postings with a USD figure |
| 6 | What the pay numbers cannot say | Text | | | four limits: bands, currencies, no averaging across families, seniority is the board's word |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | Collaboration is named by 64.9% of postings | and the five biggest skills are all soft, which the catalogue barely teaches |
| What you do with it | Teach the soft skills as a module, not a course | no free catalogue here sells communication, so a path has to build it |
| What it is worth | 23.3% of all demand | a learner who ignores soft skills ignores a fifth of what is asked |

### Filters

Same five shared slicers. Soft skills are on by default on this page and the switch turns them off; `dim_skill[family]` narrows panels 1, 3 and 4 together, which is the intended reading order.

### Build notes

Panel 1 is a bullet, not a scatter: the reader's question is per skill, so the skills are the rows and the two shares are read across one line. Panel 2 uses the family's own mentions as the denominator, so the rows are not comparable to the market share cards and the note says so. Panels 5 and 6 always travel together: a pay share without its limits is the easiest number on the page to misquote.

<div class="pg"><img src="assets/powerbi/p3.svg" alt="Page 3 design: six cards, demand against supply for hard skills, family by skill family, the twelve most asked skills, soft skills and their courses, where pay is stated, and what the pay numbers cannot say"></div>

## 8. Page 4: Course supply

### The question

What do the free catalogues actually teach, how long is it, and what do they leave out? This page is the supply side on its own terms, before any comparison.

### What the page says

- The catalogue is 8,053 items, 570 of them (7.1%) with a certificate, and it states a length only where the source does.
- The length panel counts the items that state a length apart from those that state none, so no reader adds a share to a total it does not belong to.
- The catalogue is deep in cloud, analysis and support, and absent where sales and HR demand sits: Recruiting is asked for in 4,546 postings and has no course.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Catalogue items | `[Courses]` | `total` | 8 providers, four open catalogues |
| 2 | Free | `[Free Share]` | `free` | `[Courses]` minus `[Free Courses]` are paid and kept |
| 3 | Length stated | `[Hours Known %]` | `[Courses With Hours]` | items state one |
| 4 | With a certificate | `[Certificate Share]` | `MIT only` | `563` certificates of completion |
| 5 | Course-skill links | `[Course-Skill Links]` | `links` | one row per course and skill |
| 6 | Skill families | `[Skill Families]` | `ranked` | the dictionary's groupings |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Course-skill links by skill family | Bar | `dim_skill[family]` | `[Course Skill Matches]` | a course counts once for each skill it teaches; the tail is folded |
| 2 | Level, as each source states it | Column | `mart_course_level[level]` | `[Courses]` | the source's own word; 783 state none |
| 3 | Length, as each item states it | Column | `mart_course_hours[hours_bucket]` | `[Courses]` | items that state no length are counted apart; the bars count every item once |
| 4 | The eight catalogues | Table | `stg_course[provider]` | items, free, median length, updated in the last year | median is blank where the catalogue states no length |
| 5 | Skills the catalogue does not teach | Table | `dim_skill[skill]` | `[Skill Job Count]` | asked for 30+ times, taught by nothing collected |
| 6 | What this page cannot see | Text | | | five limits: MIT-only metadata, no course bodies, no per-course rows for Microsoft, blank length, a link is a word match |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | 8,053 items, 570 with a certificate | mostly short, and a length only where the source states one |
| What you do with it | Build a path from modules, not from courses | the free catalogue is a library of parts, not of programmes |
| What it is worth | a length only where the source states one | any "hours to learn" figure would be invented for the rest |

### Filters

Same five shared slicers; `dim_source[source_name]` is the useful one here, because the eight catalogues behave differently and panel 4 shows which. The catalogue side ignores the role family and country slicers, and the model returns blank rather than a wrong number when they are set.

### Build notes

Panel 3 is deliberately a full distribution: the buckets and the not-stated bar share one axis, so a reader can see that the stated-length sample is a bit over half. Panel 4's median column is blank, never zero, wherever the catalogue states no length; a zero would read as an instant course. Panel 5 is the page's link to page 5: the same table is the uncovered list there, sorted by postings.

<div class="pg"><img src="assets/powerbi/p4.svg" alt="Page 4 design: six cards, course-skill links by family, level as stated, length as stated, the eight catalogues, the skills with no course, and what the page cannot see"></div>

## 9. Page 5: Gap analysis

### The question

Where does demand outrun supply, and how big is the gap when it is measured rather than described? The page is the report's decision surface, so every index on it is a ratio with its two shares shown.

### What the page says

- 34 skills are asked for 30+ times and taught by nothing collected; the largest is Recruiting at 4,546 postings.
- The sharpest measured gap is a soft skill: Communication sits at 60.0, because it is named in 31.3% of postings and has 42 courses.
- 805 of the 2,343 family-skill pairs are thin, so the catalogue is broad and shallow exactly where the demand is deep.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Skills no course teaches | `[Uncovered Skills]` | `gap` | with 30+ postings |
| 2 | Worst gap | `[Gap Index]` of the top skill | the skill name | |
| 3 | Thin pairs | `[Thin Coverage %]` | `[Thin Coverage Skills]` | of `2,343` family-skill pairs |
| 4 | Skills ranked | `[Skills Ranked]` | `ranked` | the population a gap is read on |
| 5 | Countries with a gap | `[Countries Ranked]` | `[Placed Jobs]` | with 30+ placed postings |
| 6 | Course links | `[Course-Skill Links]` | `links` | the supply side of every index |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Supply against demand | Scatter | `[Demand Share]` x `[Supply Share]` | 40 most asked hard skills | red is index 40+, amber 20 to 40, size is postings |
| 2 | Ranked gap index | Bar | `dim_skill[skill]` | `[Gap Index]` | demand share divided by supply share, floored at 0.5% |
| 3 | Thin coverage by family | Bar | `mart_family_skill_gap[role_family]` | `[Thin Coverage %]` | pairs with demand and fewer than three courses |
| 4 | Skills with no course at all | Table | `dim_skill[skill]` | `[Skill Job Count]` | 30+ postings, zero course links |
| 5 | Where the gap is sharpest | Table | `mart_country_skill_gap[country]` | worst gap, `[Country Skill Demand]`, `[Country Gap Index]` | the country's largest gap index |
| 6 | How to read a gap index | Text | | | five lines: what the two shares are, why a family index is not comparable, why supply is floored, what a high index does and does not mean |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | 34 skills are asked for and taught by nothing | and the sharpest gap is a soft skill, not a technical one |
| What you do with it | Start with the uncovered list, not with the ranking | a zero-course skill cannot be fixed by a better path |
| What it is worth | 805 of the 2,343 family-skill pairs are thin | the catalogue is broad and shallow exactly where the demand is deep |

### Filters

Same five shared slicers. `dim_country[country]` changes what the index means: inside a country the demand share is the country's, and the note in panel 6 says so, because a country index and a market index are not comparable.

### Build notes

Panel 1 carries no labels on the points, so the axes are the message and panel 2 does the naming. The floor is a model measure (`[Gap Floor]`, 0.005), not a page setting: every index on every page divides by the same floor, which is what makes two indices comparable at all. Panel 5 only covers countries with 30+ placed postings, and the card above it says how many there are, so a reader can see the population before reading a rank.

<div class="pg"><img src="assets/powerbi/p5.svg" alt="Page 5 design: six cards, supply against demand, the ranked gap index, thin coverage by family, skills with no course, where the gap is sharpest, and how to read a gap index"></div>

## 10. Page 6: Coverage paths per role family

### The question

Which publishable courses cover the most of the skills a role family asks for most, and where does the catalogue run out? This is a coverage path under a restricted publishable-course pool. It is not a recommended curriculum and the page never says it is.

### What the page says

- Framing, stated on the page and here: the order is greedy marginal gain (each step is the course that adds the most required skills not yet covered), not a prerequisite order. No step depends on the one before it.
- The pool is restricted by licence: a course appears only when its provider's terms allow its per-course rows to be published, which today is MIT OpenCourseWare and MITx Online.
- Effort is not totalled: duration is available for none of the courses in the path, so a reliable total cannot be calculated. Step count is not a proxy for effort. Nothing is estimated.
- A one-skill step is a core requirement, not a long-tail one: every required skill is in its family's top 12 by demand share, at 8% or more of the family's postings and in at least five postings.
- Most families have a path that covers part of what they ask for, and the rest has no course in the publishable pool. The covered and uncovered totals are in the run manifest, not in this text.
- Every path stops on a skill the catalogue does not teach: Recruiting blocks ten of the fourteen families, Figma blocks design, Growth Marketing blocks marketing, B2B/SaaS Sales blocks sales.
- No step states a length, because every step is an MIT course and MIT publishes no length for these items.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Families with a path | `[Families With a Path]` | `built` | of `[Role Families]` in the sample |
| 2 | Best covered | `[Path Coverage %]` at its maximum | `[Best Covered Family]` | of the twelve most asked skills |
| 3 | Worst covered | `[Path Coverage %]` at its minimum | the family name | |
| 4 | Steps built | `[Path Steps]` | `steps` | one row per step, in the order greedy marginal gain gives |
| 5 | Hours stated | steps whose course states a length | `blank` | none do, so no total is shown |
| 6 | No path | families without a path | `missing` | families with no ordered set of courses |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Skills covered, of the twelve most asked | Bar | `fact_family_path[role_family]` | `[Path Coverage %]` | the greedy path adds the course that covers most of what is missing |
| 2 | The path for Healthcare | Table | `fact_family_path[role_family]` | step, course, hours, adds, `[Path Coverage %]` | one step per row, in order, from step 1 |
| 3 | Where every path stops | Table | `fact_family_path[role_family]` | `[Path Coverage %]`, the largest skill with no course | the skill the catalogue cannot supply |
| 4 | Where the paths are thinnest | List | `dim_role_family[role_family]` | | the families with the lowest coverage; `Other / unclassified` has no path at all |
| 5 | The skills the steps add | List | `fact_family_path[new_skills]` | | the skills the steps add, one list per family |
| 6 | Why the hours column is blank | Text | | | five lines: MIT states no length, every step is MIT, blank is not zero, a path is ordered by coverage not time, step count is not a proxy for effort |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | Families have a coverage path under the publishable pool | the figures are in the run manifest |
| What you do with it | Show the missing list with the path | a path that hides its gaps teaches a learner to trust it |
| What it is worth | Coverage, not a curriculum | the honest promise is a map of what the pool covers, not a qualification |

### Filters

Same five shared slicers. The page reads one family at a time in the panels that name a family, and panel 2 follows whichever family is selected in the KPI card above it.

### Build notes

Panel 2 draws the full sequence for the family with the most steps, so the order is visible rather than described. Panel 3 is the honest close of the story and the reason the page is worth building: every path ends at a named skill the catalogue does not teach. `fact_family_path` holds 54 rows across 14 families on the 2026-12-24 run, one row per step, and it is built only from courses whose provider may be republished, so a path never recommends a course the repo cannot show. Hours stay blank rather than zero throughout, including in `[Path Hours]`, so no reader reads a missing length as an instant course.

<div class="pg"><img src="assets/powerbi/p6.svg" alt="Page 6 design: six cards, skills covered per family, the path for the largest family, where every path stops, where the paths are thinnest, the skills the steps add, and why the hours column is blank"></div>

## 11. Page 7: Trust and trends

### The question

Can the numbers be believed, and how do they move? A reader who quotes any figure on pages 1 to 6 should be able to see the gate result, the run date and the row survival behind it.

### What the page says

- 282 of 335 quality gates pass and no blocking gate fails; the 51 advisory failures are named (G16 on Jobicy, G17 on Ashby, Greenhouse and Lever).
- Each source's survival rate through cleaning is on the page, so a source that returns fewer rows is named rather than smoothed away.
- The history holds 8 stored days, 4 of them full quality; the demand trend is drawn from the full runs only, because a run with fewer sources moves every share.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Gates passed | `[Gate Pass Rate]` with `[Gates Passed]` / `[Gates Run]` | `[Gates Run]` | no blocking gate failed |
| 2 | Sources reporting | `[Sources Reporting]` | `ok` | of `12`, all returned rows |
| 3 | Raw to clean | `[Raw to Clean]` | `kept` | `[Records Clean]` of `[Records Raw]` rows |
| 4 | Runs recorded | `[Runs Recorded]` | `full` | full-quality days in the history |
| 5 | Published run date | `[Published Run Date]` | `manifest` | the day the model reads |
| 6 | Advisory failures | `[Gates Run]` minus `[Gates Passed]` | `review` | named below, none blocking |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Quality gates this run | Donut | `gate_results[passed]` | `[Gates Passed]`, failed | the pass rate in the middle, both counts in the legend |
| 2 | What each source returned | Table | `pipeline_run[source]` | calls, raw, clean, kept | one row per source, sorted by raw |
| 3 | Demand share by day | Line | `Date[Date]` | `[Stored Day Demand Share]` for four skills | share of that day's postings, full runs only |
| 4 | Postings per day | Column | `Date[Date]` | `[Total Jobs]` | current postings after dedup; 12-02 is a smaller source set |
| 5 | The gates that did not pass | Table | `gate_results[gate_name]` | scope, severity | advisory only; no blocking gate failed |
| 6 | How to read the history | Text | | | five lines: what a full run is, why a share moves with the source mix, one day per date filter, a source returning fewer rows is named, the day is the run date |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | 282 of 335 gates pass and no blocking gate failed | the 51 that fail are advisory and named, not hidden |

The 148 is the count this run recorded. A gate the run did not check is counted as not applied, never as a pass, and no seat outside the run has audited the list yet.

| What you do with it | Quote the gate result with the day | a page without a date is a claim, not a measurement |
| What it is worth | the rows that survive cleaning are counted per source | the rest are duplicates, empty rows and expired postings |

### Filters

Same five shared slicers; `Date[Date]` is the one that matters, because every measure on pages 1 to 6 is pinned to `[Run Date]` and this page is where a reader can see what the selected day contains.

### Build notes

The donut's two counts are in the legend rather than on the ring, so the card above and the panel cannot disagree. Panel 4 starts at 12-02 with a smaller source set and says so; the trend line uses full runs only, which is why the two panels do not share a filter. The source footer is the last line of the page, as on every page: eight names, their links, and the note that mentions are not depth.

<div class="pg"><img src="assets/powerbi/p7.svg" alt="Page 7 design: six cards, the gate donut, what each source returned, demand share by day, postings per day, the gates that did not pass, and how to read the history"></div>

## 12. Page 8: Geography

### The question

Where are the postings, and does the gap look the same in each country? A reader who has seen the market total on page 1 and a family on page 2 needs the same view cut by country, with the sample's limits beside it.

### What the page says

- Most postings name one country. The rest name several, a region, or nothing, and the page names which and how many instead of dropping them.
- The postings are concentrated: a handful of countries hold most of what is placed, and the continent bar shows a North American and European sample rather than a world market.
- A country carries a skill gap only once it has enough placed postings to rank one. Every other country is named on the page and never drawn as a zero.
- The country index divides that country's own demand by market-wide supply, so it is not comparable with the market index on page 5.

### KPI row, six cards

| # | Card | Measure | Tag | Note under the value |
|---|---|---|---|---|
| 1 | Placed in one country | `[Placed Jobs]` | `placed` | `[Placed Share]` of all postings |
| 2 | No single country | `[Unplaced Jobs]` | `unplaced` | `[Unplaced Share]`, named by reason below |
| 3 | Countries | `[Countries Placed]` | `named` | of the countries named anywhere in the feed |
| 4 | Top country | `[Top Country]` | `top` | `[Top Country Share]` of placed postings |
| 5 | Countries with a gap | `[Countries Ranked]` | `ranked` | at or above `[Country Skill Threshold]` placed postings |
| 6 | Widest gap | `[Country Top Gap Skill]` | `gap` | the country with the highest `[Country Gap Index]` among the top ten |

### Visuals, six panels

| # | Panel | Type | Axis or category | Values | Note |
|---|---|---|---|---|---|
| 1 | Where the postings are | Bar | `mart_country_summary[country]` | `[Country Jobs]` | top twelve; the top five hold most of the placed postings |
| 2 | Why a posting has no country | Bar | `mart_country_coverage[unresolved_reason]` | `[Unplaced Jobs]` | several countries named, no country in the text, a region, remote only |
| 3 | Country gap, country by skill | Matrix | `mart_country_skill_gap[skill]` x `country` | `[Country Gap Index]` | the eight countries with the most postings against the eight hard skills the market asks for most |
| 4 | Named, or read from a place | 100% bar | `mart_country_summary[country]` | `[Named Country Jobs]`, `[Place Country Jobs]` | share of that country's own placed postings |
| 5 | Postings by continent | Bar | `mart_country_reach[continent]` | `[Country Jobs]` | placed postings only |
| 6 | What a country row cannot say | Text | | | five lines: how many countries hold a posting, the ranking floor, Africa's reach, the index basis, how much of the feed states work mode and employment type |

### Insight strip

| Cell | Headline | Line |
|---|---|---|
| What this page says | most postings name one country | the rest name several, a region, or nothing |
| What you do with it | Read a country with its own gap, never with the market index | the two divide by different supply |
| What it is worth | a country is ranked only when it has enough postings | the rest are named on the card, not drawn as zero |

### Filters

Same five shared slicers. `Date[Date]` and the country field are the ones that matter: a country selected here leaves the market index on page 5 unchanged, because the two are built on different denominators.

### Build notes

The bar and the matrix share one rule: a country missing from the matrix has too few postings to rank, not a blank value, and the card beside it says so. The matrix is a table visual with conditional formatting rather than a heatmap object, so a country outside the ranking floor shows an empty cell instead of a zero. The continent bar reads `mart_country_reach`, which holds every country named anywhere in the feed, so it does not move when the skill ranking floor changes.

<div class="pg"><img src="assets/powerbi/p8.svg" alt="Page 8 design: six cards, postings by country, why a posting has no country, the country gap matrix, named against read from a place, postings by continent, and what a country row cannot say"></div>

## 13. Build order

1. Load the 34 tables, set the types, and add the 33 relationships (plus the Date table and its 18). Nothing else until a `COUNTROWS` on each table returns what the file holds.
2. Build the date table and mark it. A wrong date table breaks page 7 quietly.
3. Run the query in [DAX-Measures.md](DAX-Measures.md) once. If `[Total Jobs]` and `[Courses]` return numbers, the model is sound; if not, fix the model before touching a visual.
4. Build page 1 and stop. Six cards and six panels that agree with the file mean the model is right, and every later page is repetition.
5. Build pages 2 to 8 in order. Each one introduces one new pattern: a dumbbell, a heatmap, a bullet, a scatter, a path, a health block, a country matrix.
6. Add the interactions last: sync the slicers, wire the tabs, build the tooltip page and the drill-throughs.
7. Publish, then check one number per page against the site, which is built from the same warehouse.

## 14. Checklist before you publish

1. The six KPI cards on page 1 match `[Total Jobs]`, `[Courses]`, `[Skills Tracked]`, `[Role Families]`, `[Countries Placed]` and `[Uncovered Skills]` computed by hand in the model.
2. Every page shows the same five slicers, and clearing one on page 3 changes page 5.
3. Soft skills are off by default on pages 3 and 5, and the slicer still lets a reader turn them on.
4. Every rate on every page has its count in the tooltip or in a column beside it.
5. The pay visuals are blank, not zero, where the sample is under the suppression threshold.
6. The scatter excludes the over-supplied skill and says so in the note.
7. The path page is single-select and the path table is sorted by step.
8. The freshness card reads the latest run, and the gate card reads the same run as the gate table.
9. The source footer is on every page and its links open.
10. The eight tabs navigate, the active tab is styled, and reset filters clears every slicer.
11. `[Placed Share]` and `[Unplaced Share]` add to 100% on page 1, and the country card states the unplaced share in the same words as the panel.
12. `[Dedup Check]` is zero, and no page adds `[Listed Country Mentions]` into a total.

<div class="pg"><img src="assets/powerbi/p7.svg" alt="Page 7 design: weekly family share, posting dates per source, rows kept per source, and the quality gates"></div>

