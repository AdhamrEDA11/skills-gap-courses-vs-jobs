# Page 1 build steps: Overview

Build this page in Power BI Desktop to match `overview.png`. Page size 1920 x 1080 (Canvas settings, Type: Custom). Field names below are exact names in the model from `docs/Power-BI-Dashboard.md` section 3. Every measure sits on the table `Measures`.

Not tested in Power BI yet: the DAX below is written against the published tables and has not been run in Desktop. Run the check query in section 3 first and compare with the expected values.

## 1. Model before you start

Load the tables from the public repository over the Web connector (`Power-BI-Sheet-Load.md`) and create the {model_relationships_total} relationships listed in the model section of `DAX-Measures` (the same list as `pipeline/warehouse/model_rels.py` and the model diagram). Every one is one-to-many, single direction. `pipeline_run` relates only to the Date table on its run date, and to no dimension. This page needs these tables only: `dim_source`, `dim_country`, `stg_course`, `mart_country_summary`, `mart_country_coverage`, `mart_skill_gap`, `mart_source_region`, `mart_family_summary`, `pipeline_run`, `gate_results`, plus the dimensions they relate to: `dim_catalog` (course sources, for `stg_course`), `dim_country_region` (3 values, for `dim_country`) and `dim_source_region` (5 values, for `mart_source_region`).

Add three small tables (Modeling, New table):

```
Blocked Catalogs =
DATATABLE ( "catalog", STRING, "reason", STRING, "status", STRING,
    { { "Kaggle Learn", "Terms limit automation", "BLOCKED" },
      { "Google Cloud Skills Boost", "403 to automated requests", "BLOCKED" },
      { "Stanford Online", "403 on pages and robots", "BLOCKED" },
      { "OpenLearn", "Cloudflare challenge", "BLOCKED" },
      { "HarvardX", "No clean access path", "BLOCKED" },
      { "Saylor Academy", "robots.txt returns 403", "BLOCKED" } } )

Top N = GENERATESERIES ( 3, 15, 1 )          -- creates the table and the measure [Top N Value]
Metric = { ( "Mentions", NAMEOF ( Measures[Skill Job Count] ), 0 ),
           ( "Share of postings", NAMEOF ( Measures[Demand Share] ), 1 ) }   -- field parameter
```

Relationships: none for these three.

### Power Query rules

* **Reference columns by name, never by position.** Columns get added to the exports between runs (`level_raw` was added to `stg_course`; more will follow). A step such as `Table.SelectColumns(Source, {"skill_id", "jobs"})` or `Table.TransformColumnTypes(Source, {{"skill_id", Int64.Type}})` keeps working. Anything that reads `Table.ColumnNames(...){3}`, `Table.RemoveColumns` by index, or a "Changed Type" step generated for a fixed column list that includes columns you did not choose, breaks or silently shifts. Do not promote or reorder columns by position either.
* Set types by name for the typed columns in `docs/Power-BI-Sheet-Load.md` and leave every other column to the default.
* Keep `country_iso2` as Text. The code NA (Namibia) must not become null.
* Do not add a null-replacement step to key columns.

### Skill filter on the course list

A skill slicer filters `fact_course_skill`, which sits below `stg_course`, so the filter does not climb to the course rows by itself. No relationship is made bidirectional. Instead: in a course table put `Course Skill Matches` on the visual as a filter (is not blank): each course row filters `fact_course_skill` too, so only courses that teach the selected skill keep a pair. For a count of those courses use `Courses In Skill Scope`, which copies the surviving course keys onto `stg_course[course_key]` with TREATAS. Those two measures are the only place this direction is used.

## 2. Canvas, in order

Theme: navy `#0A2A55` rail and bar, blue `#0B57D0` accent, page background `#EFF4FB`, cards white with a 1 px `#D3DEEE` border, 8 px radius. Font Inter (or Segoe UI).

| Block | Visual | Build |
|---|---|---|
| Rail | Rectangle plus 8 page-navigator buttons | Rectangle 262 px wide, navy. Insert, Buttons, Navigator, Page navigator. Order and labels: MARKET Overview (01), Role families (02); SKILLS Demand & pay (03), Course supply (04), Gap analysis (05); GEOGRAPHY Where the jobs are (08); ACTION & QUALITY Coverage paths (06), Trends & health (07). Rename each page to its label. |
| Top bar | Rectangle, text boxes, card | Navy bar 94 px high with the wave image. Title text box "Market overview". Status chip: card, Values `[Gates Passed Text]`. Run chip: card, Values `[Run Label]`. |
| Slicers | 3 dropdown slicers | Role family: field `mart_family_summary[role_family]`. Skill: `dim_skill[skill]` (hide if the job tables are not loaded). Job source: `dim_source[source_name]`, visual filter `dim_source[kind]` is `job`. |
| KPI 1 Current postings | Card (new) | Fields: `[Total Jobs]`. Subtitle text box "Deduplicated · job side". `[Total Jobs]` reads `mart_family_summary`, so it needs no job table; `[Coverage Jobs]` gives the same count by another route. |
| KPI 2 Course items | Card (new) | Fields: `[Courses]`. Subtitle "Collected free catalogs". |
| KPI 3 Role families | Card (new) | Fields: `[Role Families]`. Subtitle "Incl. unassigned bucket". |
| KPI 4 Skills mapped | Card (new) | Fields: `[Skills Tracked]`. Subtitle "Dictionary matches". |
| KPI 5 Unassigned postings | Card (new) | Fields: `[Unassigned Share]`, format 0.0%. Subtitle "Family not assigned". |
| Map, FIG 1.2 | Map (bubble) | Location: `dim_country[country]`. Bubble size: `[Country Jobs]`. Tooltips: `[Country Share of Placed Jobs]`, `[Named Country Share]`. Legend: none. Format bubbles blue 80% opacity. Caption text box: bubble area = postings placed in one country. |
| Country split strip, FIG 1.3 | 3 cards | One country: `[Placed Jobs]` with `[Placed Share]`. Several countries: `[Several Countries Jobs]` with `[Several Countries Share]`. Not placeable: `[Not Placeable Jobs]` with `[Not Placeable Share]`. Sub labels are text boxes. |
| Top demanded skills, FIG 1.2 | Table | Columns: `mart_skill_gap[skill]`, `[Skill Job Count]`, `[Skill Course Count]`, `[Gap Signal]`. Visual filters: `mart_skill_gap[is_soft_skill]` is 0; `[Skill Job Count]` is at least 30; Top N: Top `[Top N Value]` by `[Skill Job Count]`. Sort by `[Skill Job Count]` descending. Conditional formatting on `[Gap Signal]`: field value from `[Gap Signal Colour]`. |
| Metric and Top N controls | Two slicers | Slicer on `Metric[Metric]` (dropdown). Slicer on `Top N[Top N]` (dropdown). Turn off Edit interactions from the map to the table: the table is global for now. |
| Insight under the table | Card (new) with text | Fields: text boxes bound to `[Uncovered Skills]`, `[Skills Ranked]`, `[Demand Share]`, `[Unplaced Share]`. |
| Job source mix, FIG 1.1 | Clustered bar | Y-axis: `dim_source[source_name]`. X-axis: `[Source Region Jobs]`. Visual filter `dim_source[kind]` is `job`. Tooltips: `[Source Share of Jobs]`. Sort descending. Data labels on, no X axis. Insight: card on `text box bound to `[Top Source Share]` and `[Top Two Sources Share]``. |
| Free course supply, FIG 1.4 | Clustered bar | Y-axis: `stg_course[source_name]`. X-axis: `[Courses]`. Tooltips: `[Free Share]`. Sort descending. Footer text: `[Courses]` total. Insight: `text box bound to `[Top Catalog Share]` and `[Free Share]``. |
| Higher course representation, FIG 1.7 | Table | Columns: `mart_skill_gap[skill]`, `[Skill Job Count]`, `[Skill Course Count]`. Visual filters: `[Skill Job Count]` at least 30; `[Over-Represented Flag]` is 1; Top 3 by `[Skill Course Count]`. Insight: `[Over-Represented Skills]` in a card. |
| Salary coverage, FIG 1.5 | Card, stacked bar, 3 text boxes | Big number: `[Salary Stated Jobs]` with subtitle "of" `[Total Jobs]` postings. 100% stacked bar: Values `[Salary Stated Jobs]` and `[Salary Not Stated Jobs]` (two measures, no axis). Labels: `[Salary Coverage %]`. Text boxes: USD / Annual salary basis; 10+ / Minimum group size; 30+ / Skill ranking threshold. Insight: `text box bound to `[Salary Coverage %]``. |
| Catalog coverage limits, FIG 1.6 | Table | Columns: `Blocked Catalogs[catalog]`, `Blocked Catalogs[reason]`, `Blocked Catalogs[status]`. Hide the header row, status column font grey, letter spacing 1. |
| FIG captions | Text boxes | One 11 px grey line under each panel with the figure number and the tables used. |
| Footer | 3 text boxes | Left: "Coverage: remote-first and employer boards · word-match skills only". Centre: "Map counts and panels: current run · not additive across sources". Right: "Mentions ≠ proficiency · thin coverage: fewer than 5 courses". |

Page-level filters: none. `[Total Jobs]` already holds the duplicate rule.

## 3. Measures

Page 1 uses the measure library in `dashboard/measures-model.dax` and nothing else. There is no second set of page measures: the names in section 2 are the library names, and `docs/Page1-Numbers.md` lists every figure on this page with its measure and its value. Paste `dashboard/measures-model.dax` once (DAX query view, then Update model with changes) before you build the cards.

Check query. Run it after the library and compare with the values in the comments. They come from `pipeline/model/measure_values.py`, which defines each measure again in pandas and is checked against the mart columns on every build.

```
EVALUATE
ROW (
    "Total Jobs",            [Total Jobs],            -- {postings}
    "Courses",               [Courses],               -- {courses}
    "Unassigned Share",      [Unassigned Share],      -- {page1_unassigned_pct}
    "Skills Ranked",         [Skills Ranked],         -- {page1_ranked}
    "Uncovered Skills",      [Uncovered Skills],      -- {page1_uncovered}
    "Over-Represented",      [Over-Represented Skills], -- {page1_over}
    "Placed Jobs",           [Placed Jobs],           -- {placed}
    "Several Countries",     [Several Countries Jobs], -- {page1_several}
    "Not Placeable",         [Not Placeable Jobs],    -- {page1_not_placeable}
    "Salary Stated",         [Salary Stated Jobs],    -- {page1_salary}
    "Top Source Share",      [Top Source Share],      -- 0.4433
    "Gates",                 [Gates Passed Text]      -- {gates}
)
```

Two things the page needs that are not measures: the `Top N` and `Metric` tables from section 1 (a field parameter and a number series, which Power BI creates as tables), and the insight sentences, which are text boxes whose numbers are bound to the measures named in the table in `docs/Page1-Numbers.md`. `[Skill Job Count]`, `[Family Skill Jobs]` and `[Country Skill Jobs]` are blank when more than one skill is in context, by design: a posting names several skills, so those counts cannot be added (`docs/DAX-Measures.md`, section 3).

## 4. Known limits

- The existing library measure `[Oversupplied Skills]` uses a stricter rule (5% of courses and under 5% of postings) and returns 0 on this run. The page uses `[Over-Represented Skills]`: ranked skills whose share of courses is larger than their share of postings (Azure, Windows / Active Directory, Teaching).
- The skills table is global. Clicking a country does not filter it, because `mart_skill_gap` has no country column. `mart_country_skill_gap` holds the per-country rows and belongs on page 8.
- Gap signal thresholds follow section 4.6: High above 15, Medium above 8, otherwise Low; no courses shows No mentions.
- Arbeitnow has status error in the 4 Dec pipeline log and Himalayas was partial. The footer says so. The Arbeitnow rows in the marts are real and from the same day: 25 pages were fetched before the source answered HTTP 429, and the log recorded 0 requests because the collector lost its counters (fixed in `notebooks/01_collect.ipynb`; the next run records the real counts). The counts are a short sample, not a full pull. On the 5 Dec run (`pipeline_run.csv`) Arbeitnow was `ok` with 29 requests and Himalayas was `partial:429,ok`.
