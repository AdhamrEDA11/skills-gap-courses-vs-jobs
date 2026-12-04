# Page 1 build steps: Overview

Build this page in Power BI Desktop to match `overview.png`. Page size 1920 x 1080 (Canvas settings, Type: Custom). Field names below are exact names in the model from `docs/Power-BI-Dashboard.md` section 3. Every measure sits on the table `Measures`.

Not tested in Power BI yet: the DAX below is written against the published tables and has not been run in Desktop. Run the check query in section 3 first and compare with the expected values.

## 1. Model before you start

Load the published tables from `data/exports` and create the relationships in section 3.3 of the dashboard document. This page needs these tables only: `dim_source`, `dim_country`, `stg_course`, `mart_country_summary`, `mart_country_coverage`, `mart_skill_gap`, `mart_source_region`, `mart_family_summary`, `pipeline_run`, `gate_results`.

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
Metric = { ( "Mentions", NAMEOF ( Measures[Skill Job Mentions] ), 0 ),
           ( "Share of postings", NAMEOF ( Measures[Skill Demand Share] ), 1 ) }   -- field parameter
```

Relationships: none for these three.

## 2. Canvas, in order

Theme: navy `#0A2A55` rail and bar, blue `#0B57D0` accent, page background `#EFF4FB`, cards white with a 1 px `#D3DEEE` border, 8 px radius. Font Inter (or Segoe UI).

| Block | Visual | Build |
|---|---|---|
| Rail | Rectangle plus 8 page-navigator buttons | Rectangle 262 px wide, navy. Insert, Buttons, Navigator, Page navigator. Order and labels: MARKET Overview (01), Role families (02); SKILLS Demand & pay (03), Course supply (04), Gap analysis (05); GEOGRAPHY Where the jobs are (08); ACTION & QUALITY Learning paths (06), Trends & health (07). Rename each page to its label. |
| Top bar | Rectangle, text boxes, card | Navy bar 94 px high with the wave image. Title text box "Market overview". Status chip: card, Values `[Gates Passed Text]`. Run chip: card, Values `[Run Label]`. |
| Slicers | 3 dropdown slicers | Role family: field `mart_family_summary[role_family]`. Skill: `dim_skill[skill]` (hide if the job tables are not loaded). Job source: `dim_source[source_name]`, visual filter `dim_source[kind]` is `job`. |
| KPI 1 Current postings | Card (new) | Fields: `[Jobs]`. Subtitle text box "Deduplicated · job side". Without `stg_job` use `[Coverage Jobs]`, it gives the same 21,626. |
| KPI 2 Course items | Card (new) | Fields: `[Courses]`. Subtitle "Collected free catalogs". |
| KPI 3 Role families | Card (new) | Fields: `[Role Families]`. Subtitle "30+ postings each". |
| KPI 4 Skills mapped | Card (new) | Fields: `[Skills Tracked]`. Subtitle "Dictionary matches". |
| KPI 5 Unassigned postings | Card (new) | Fields: `[Unassigned Postings Share]`, format 0.0%. Subtitle "Family not assigned". |
| Map, FIG 1.2 | Map (bubble) | Location: `dim_country[country]`. Bubble size: `[Country Jobs]`. Tooltips: `[Country Share of Placed]`, `[Named Country Share]`. Legend: none. Format bubbles blue 80% opacity. Caption text box: bubble area = postings placed in one country. |
| Country split strip, FIG 1.3 | 3 cards | One country: `[Placed Jobs]` with `[Placed Share]`. Several countries: `[Several Country Jobs]` with `[Several Country Share]`. Not placeable: `[Not Placeable Jobs]` with `[Not Placeable Share]`. Sub labels are text boxes. |
| Top demanded skills, FIG 1.2 | Table | Columns: `mart_skill_gap[skill]`, `[Skill Job Mentions]`, `[Skill Course Mentions]`, `[Gap Signal]`. Visual filters: `mart_skill_gap[is_soft_skill]` is 0; `[Skill Job Mentions]` is at least 30; Top N: Top `[Top N Value]` by `[Skill Job Mentions]`. Sort by `[Skill Job Mentions]` descending. Conditional formatting on `[Gap Signal]`: field value from `[Gap Signal Colour]`. |
| Metric and Top N controls | Two slicers | Slicer on `Metric[Metric]` (dropdown). Slicer on `Top N[Top N]` (dropdown). Turn off Edit interactions from the map to the table: the table is global for now. |
| Insight under the table | Card (new) with text | Fields: `[Insight Gap Text]`, `[Insight Coverage Text]`. |
| Job source mix, FIG 1.1 | Clustered bar | Y-axis: `dim_source[source_name]`. X-axis: `[Source Region Jobs]`. Visual filter `dim_source[kind]` is `job`. Tooltips: `[Source Share of Postings]`. Sort descending. Data labels on, no X axis. Insight: card on `[Insight Source Text]`. |
| Free course supply, FIG 1.4 | Clustered bar | Y-axis: `stg_course[source_name]`. X-axis: `[Courses]`. Tooltips: `[Free Share]`. Sort descending. Footer text: `[Courses]` total. Insight: `[Insight Course Text]`. |
| Higher course representation, FIG 1.7 | Table | Columns: `mart_skill_gap[skill]`, `[Skill Job Mentions]`, `[Skill Course Mentions]`. Visual filters: `[Skill Job Mentions]` at least 30; `[Over-represented Flag]` is 1; Top 3 by `[Skill Course Mentions]`. Insight: `[Over-represented Skills]` in a card. |
| Salary coverage, FIG 1.5 | Card, stacked bar, 3 text boxes | Big number: `[Salary Stated Jobs]` with subtitle "of" `[Jobs]` postings. 100% stacked bar: Values `[Salary Stated Jobs]` and `[Salary Not Stated Jobs]` (two measures, no axis). Labels: `[Salary Coverage %]`. Text boxes: USD / Annual salary basis; 10+ / Minimum group size; 30+ / Skill ranking threshold. Insight: `[Insight Salary Text]`. |
| Catalog coverage limits, FIG 1.6 | Table | Columns: `Blocked Catalogs[catalog]`, `Blocked Catalogs[reason]`, `Blocked Catalogs[status]`. Hide the header row, status column font grey, letter spacing 1. |
| FIG captions | Text boxes | One 11 px grey line under each panel with the figure number and the tables used. |
| Footer | 3 text boxes | Left: "Coverage: remote-first and employer boards · word-match skills only". Centre: "Map counts and panels: current run · not additive across sources". Right: "Mentions ≠ proficiency · thin coverage: fewer than 5 courses". |

Page-level filters: none. Do not filter `stg_job[is_duplicate]` here, `[Jobs]` already holds it.

## 3. Measures, as a DAX query

Open DAX query view, paste, run. The output row must show the values in the comment. Then select Update model with changes to keep the measures.

```
DEFINE
  MEASURE Measures[Skill Job Mentions]    = SUM ( mart_skill_gap[jobs] )
  MEASURE Measures[Skill Course Mentions] = SUM ( mart_skill_gap[courses] )
  MEASURE Measures[Skill Demand Share]    = SUM ( mart_skill_gap[demand_share] )
  MEASURE Measures[Skill Gap Index]       = MAX ( mart_skill_gap[gap_index] )
  MEASURE Measures[Gap Signal] =
      SWITCH ( TRUE (),
          [Skill Course Mentions] = 0, "No mentions",
          [Skill Gap Index] > 15, "High",
          [Skill Gap Index] > 8, "Medium",
          "Low" )
  MEASURE Measures[Gap Signal Colour] =
      SWITCH ( [Gap Signal], "High", "#E6EFFD", "Medium", "#FFF4DC", "Low", "#EDF2FA", "#FFFFFF" )
  MEASURE Measures[Top N Value] = SELECTEDVALUE ( 'Top N'[Top N], 7 )
  MEASURE Measures[Ranked Skills] =
      COUNTROWS ( FILTER ( mart_skill_gap, mart_skill_gap[jobs] >= 30 ) )
  MEASURE Measures[Ranked Skills No Course] =
      COUNTROWS ( FILTER ( mart_skill_gap, mart_skill_gap[jobs] >= 30 && mart_skill_gap[courses] = 0 ) )
  MEASURE Measures[Over-represented Flag] =
      IF ( MAX ( mart_skill_gap[supply_share] ) > MAX ( mart_skill_gap[demand_share] ), 1, 0 )
  MEASURE Measures[Over-represented Skills] =
      COUNTROWS ( FILTER ( mart_skill_gap,
          mart_skill_gap[jobs] >= 30 && mart_skill_gap[supply_share] > mart_skill_gap[demand_share] ) )
  MEASURE Measures[Unassigned Postings Share] =
      DIVIDE (
          CALCULATE ( SUM ( mart_family_summary[all_jobs] ), mart_family_summary[role_family] = "Other / unclassified" ),
          SUM ( mart_family_summary[all_jobs] ) )
  MEASURE Measures[Several Country Jobs] =
      CALCULATE ( SUM ( mart_country_coverage[jobs] ), mart_country_coverage[unresolved_reason] = "multiple_countries" )
  MEASURE Measures[Not Placeable Jobs] = [Unplaced Jobs] - [Several Country Jobs]
  MEASURE Measures[Several Country Share] = DIVIDE ( [Several Country Jobs], [Coverage Jobs] )
  MEASURE Measures[Not Placeable Share]   = DIVIDE ( [Not Placeable Jobs], [Coverage Jobs] )
  MEASURE Measures[Unrecognised Text Jobs] =
      CALCULATE ( SUM ( mart_country_coverage[jobs] ), mart_country_coverage[unresolved_reason] = "unrecognised" )
  MEASURE Measures[Source Share of Postings] =
      DIVIDE ( [Source Region Jobs], CALCULATE ( [Source Region Jobs], ALL ( dim_source ) ) )
  MEASURE Measures[Top Source Share] =
      DIVIDE ( MAXX ( VALUES ( dim_source[source_name] ), [Source Region Jobs] ),
               CALCULATE ( [Source Region Jobs], ALL ( dim_source ) ) )
  MEASURE Measures[Top Two Sources Share] =
      DIVIDE ( SUMX ( TOPN ( 2, VALUES ( dim_source[source_name] ), [Source Region Jobs], DESC ), [Source Region Jobs] ),
               CALCULATE ( [Source Region Jobs], ALL ( dim_source ) ) )
  MEASURE Measures[Top Course Source Share] =
      DIVIDE ( MAXX ( VALUES ( stg_course[source_name] ), [Courses] ), CALCULATE ( [Courses], ALL ( stg_course ) ) )
  MEASURE Measures[Salary Not Stated Jobs] = [Jobs] - [Salary Stated Jobs]
  MEASURE Measures[Gates Passed Text] =
      "Quality gates passed (" & SUM ( gate_results[passed] ) & "/" & COUNTROWS ( gate_results ) & ")"
  MEASURE Measures[Run Label] = "RUN · " & UPPER ( FORMAT ( MAX ( pipeline_run[run_date] ), "DD MMM YYYY" ) )
  MEASURE Measures[Insight Gap Text] =
      [Ranked Skills No Course] & " of " & [Ranked Skills] & " ranked skills have no course. "
      & FORMAT ( [Placed Share] , "0%" ) & " of postings sit in one country."
  MEASURE Measures[Insight Coverage Text] =
      FORMAT ( [Unplaced Share], "0.0%" ) & " of postings (" & FORMAT ( [Unplaced Jobs], "#,0" )
      & ") fit no single country, " & FORMAT ( [Unrecognised Text Jobs], "#,0" ) & " with unrecognised text."
  MEASURE Measures[Insight Source Text] =
      FORMAT ( [Top Source Share], "0.0%" ) & " of postings come from one board; two boards supply "
      & FORMAT ( [Top Two Sources Share], "0.0%" ) & "."
  MEASURE Measures[Insight Course Text] =
      FORMAT ( [Top Course Source Share], "0.0%" ) & " of items come from one catalog; "
      & FORMAT ( [Free Share], "0.0%" ) & " of all items are free."
  MEASURE Measures[Insight Salary Text] =
      "Only " & FORMAT ( [Salary Coverage %], "0.0%" ) & " of postings state annual USD pay."

EVALUATE
ROW (
    "Jobs",                     [Coverage Jobs],               -- 21,626
    "Courses",                  [Courses],                     -- 8,007
    "Unassigned share",         [Unassigned Postings Share],   -- 0.1118
    "Ranked skills",            [Ranked Skills],               -- 173
    "Ranked, no course",        [Ranked Skills No Course],     -- 34
    "Over-represented skills",  [Over-represented Skills],     -- 3
    "One country",              [Placed Jobs],                 -- 18,786
    "Several countries",        [Several Country Jobs],        -- 679
    "Not placeable",            [Not Placeable Jobs],          -- 2,161
    "Salary stated",            [Salary Stated Jobs],          -- 878
    "Top source share",         [Top Source Share],            -- 0.4466 (Greenhouse)
    "Gate text",                [Gates Passed Text]            -- Quality gates passed (80/80)
)
```

Notes on the query. `[Top Source Share]`, `[Top Course Source Share]` and the insight texts depend on visual or slicer context, so in the query they read the whole model; in the visuals they follow the page filters. `[Jobs]` needs `stg_job`; the check uses `[Coverage Jobs]` for that reason. `[Unplaced Jobs]`, `[Placed Jobs]`, `[Placed Share]`, `[Unplaced Share]`, `[Coverage Jobs]`, `[Country Jobs]`, `[Country Share of Placed]`, `[Named Country Share]`, `[Source Region Jobs]`, `[Courses]`, `[Free Share]`, `[Role Families]`, `[Skills Tracked]`, `[Salary Stated Jobs]` and `[Salary Coverage %]` already exist in `dashboard/measures.dax`.

## 4. Known limits

- The existing library measure `[Oversupplied Skills]` uses a stricter rule (5% of courses and under 5% of postings) and returns 0 on this run. The page uses `[Over-represented Skills]`: ranked skills whose share of courses is larger than their share of postings (Azure, Windows / Active Directory, Teaching).
- The skills table is global. Clicking a country does not filter it, because `mart_skill_gap` has no country column. `mart_country_skill_gap` holds the per-country rows and belongs on page 8.
- Gap signal thresholds follow section 4.6: High above 15, Medium above 8, otherwise Low; no courses shows No mentions.
- Arbeitnow errored and Himalayas was partial on the 4 Dec run. The footer says so.
