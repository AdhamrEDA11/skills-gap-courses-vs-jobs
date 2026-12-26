# DAX measures

> Use the same measure definitions in the report, the query window and the model.

## Load the model

Open the import definition in `dashboard/model.bim`. The public manifest maps each Power BI table to its file. The pipeline prepares those files before refresh. Keep the single-direction relationships in the definition.

Mark dim_date[Date] as the date key. Filter complete_day to complete dates for comparisons that need every source. Remove that filter to inspect older history. An empty observation means the input was unavailable.

## Measure scope

The measures live on fact_publication and retain their display folders. Use Measures-query.dax to evaluate them together. The optional job measures require private local exports.

Source role totals and skill counts use distinct columns. Country placements exclude places that appear only in a list. Course attributes exist only for permitted catalogs. Provider aggregates cover the whole published catalog. The course and source selectors are independent.

## Definitions

### Model

**Total Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(ISCROSSFILTERED(dim_country), IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_source), BLANK(), SUM(fact_country_daily[jobs])), CALCULATE(SUM(fact_source_role[role_jobs]), REMOVEFILTERS(dim_skill), REMOVEFILTERS(fact_source_role[skill_id]))), dim_date[Date] = _asof)
```

**Market Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_source_role[role_jobs]), REMOVEFILTERS(dim_skill), REMOVEFILTERS(fact_source_role[skill_id])), REMOVEFILTERS(fact_source_role), REMOVEFILTERS(fact_role_daily), REMOVEFILTERS(dim_role_family), REMOVEFILTERS(dim_source), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_country_daily), dim_date[Date] = _asof)
```

**Scope Note**

```dax
SWITCH(TRUE(), ISCROSSFILTERED(dim_source) && ISCROSSFILTERED(dim_country), "No source by country table is published", ISCROSSFILTERED(dim_source), "Skill counts do not follow the job source slicer: no source by skill table is published", ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "No role family by country table is published", ISCROSSFILTERED(dim_country), "Country skill counts cover only the countries with 30 or more placed postings", BLANK())
```

**Gap Index Basis**

```dax
SWITCH(TRUE(), ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "Not available: no family by country table", ISCROSSFILTERED(dim_country), "Country demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), ISCROSSFILTERED(dim_role_family), "Family demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), "Market demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"))
```

**Gap Floor**

```dax
0.005
```

**Published Run Date**

```dax
MAX(fact_publication[run_date])
```

**Published Tables**

```dax
COUNTROWS(fact_publication)
```

**Published Rows**

```dax
SUM(fact_publication[rows])
```

**Empty Published Tables**

```dax
COUNTROWS(FILTER(fact_publication, fact_publication[rows] = 0))
```

**Stale Days**

```dax
DATEDIFF([Published Run Date], [Run Date], DAY)
```

**Courses**

```dax
SUM(fact_provider[courses])
```

**Free Courses**

```dax
ROUND(SUMX(fact_provider, fact_provider[courses] * fact_provider[free_share]), 0)
```

**Free Share**

```dax
DIVIDE([Free Courses], [Courses])
```

**Skills Tracked**

```dax
DISTINCTCOUNT(dim_skill[skill])
```

**Skill Families**

```dax
DISTINCTCOUNT(dim_skill[family])
```

**Soft Skills**

```dax
CALCULATE(DISTINCTCOUNT(dim_skill[skill]), dim_skill[is_soft_skill] = 1)
```

**Role Families**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_role_daily, fact_role_daily[jobs_all_sources] > 0 && fact_role_daily[role_family] <> "Other / unclassified")), dim_date[Date] = _asof)
```

**Role Families Ranked**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_role_daily, fact_role_daily[jobs_unfiltered_feed] >= 30)), dim_date[Date] = _asof)
```

**Sources**

```dax
DISTINCTCOUNT(dim_source[source])
```

**Job Sources**

```dax
CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "job")
```

**Course Sources**

```dax
CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "course")
```

**Measures In Model**

```dax
COUNTROWS(ALL(fact_publication[generated_at]))
```

**Run Date**

```dax
VAR Selected = MAX(dim_date[Date]) RETURN IF(HASONEVALUE(dim_date[Date]) || Selected <= [Published Run Date], Selected, [Published Run Date])
```

### Market

**Feed Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_role_daily[jobs_unfiltered_feed]), dim_date[Date] = _asof)
```

**Unclassified Share of Feed**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(fact_role_daily[jobs_unfiltered_feed]), fact_role_daily[role_family] = "Other / unclassified"), [Feed Jobs]), dim_date[Date] = _asof)
```

**Unassigned Share**

```dax
DIVIDE(CALCULATE([Total Jobs], dim_role_family[is_unclassified] = 1), [Market Jobs])
```

**Salary Stated Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_role_daily[usd_salary_jobs]), dim_date[Date] = _asof)
```

**Salary Coverage %**

```dax
DIVIDE([Salary Stated Jobs], [Total Jobs])
```

**Skills per Posting**

```dax
DIVIDE([Skill Mentions], [Total Jobs])
```

**Course-Skill Links**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(bridge_course_skill), dim_date[Date] = _asof)
```

**Catalogue Depth**

```dax
DIVIDE([Course-Skill Links], [Courses])
```

**Postings per Skill**

```dax
DIVIDE([Skill Mentions], [Skills Tracked])
```

**Stored Day Demand Share**

```dax
AVERAGE(fact_skill_daily[demand_share])
```

**Last Run Date**

```dax
[Run Date]
```

**Catalogs Collected**

```dax
DISTINCTCOUNT(fact_provider[source])
```

**Catalog Share**

```dax
DIVIDE([Courses], CALCULATE([Courses], REMOVEFILTERS(fact_provider[source]), REMOVEFILTERS(dim_source)))
```

**Source Share of Jobs**

```dax
DIVIDE([Source Region Jobs], [Market Jobs])
```

**Top Two Sources Share**

```dax
SUMX(TOPN(2, VALUES(dim_source[source]), [Source Region Jobs], DESC), [Source Share of Jobs])
```

**Top Source Share**

```dax
DIVIDE(MAXX(VALUES(dim_source[source]), [Source Region Jobs]), [Market Jobs])
```

**Top Catalog Share**

```dax
DIVIDE(MAXX(VALUES(fact_provider[source]), [Courses]), CALCULATE([Courses], REMOVEFILTERS(fact_provider[source]), REMOVEFILTERS(dim_source)))
```

**Salary Not Stated Jobs**

```dax
[Total Jobs] - [Salary Stated Jobs]
```

**Salary Not Stated Share**

```dax
1 - [Salary Coverage %]
```

### Families

**Family Feed Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_role_daily[jobs_unfiltered_feed]), dim_date[Date] = _asof)
```

**Family Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_role_daily[jobs_all_sources]), dim_date[Date] = _asof)
```

**Family Share of Feed**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Family Feed Jobs], CALCULATE([Family Feed Jobs], ALL(fact_role_daily[role_family]))), dim_date[Date] = _asof)
```

**Targeted Inflation %**

```dax
DIVIDE([Family Jobs] - [Family Feed Jobs], [Family Jobs])
```

**Family Himalayas Feed Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_role_daily[jobs_himalayas_feed]), dim_date[Date] = _asof)
```

**Family Share of Himalayas Feed**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Family Himalayas Feed Jobs], CALCULATE([Family Himalayas Feed Jobs], ALL(fact_role_daily[role_family]))), dim_date[Date] = _asof)
```

**Family Share Gap**

```dax
([Family Share of Feed] - [Family Share of Himalayas Feed]) * 100
```

**Family Rank**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(RANKX(ALL(fact_role_daily[role_family]), [Family Feed Jobs], , DESC, DENSE), dim_date[Date] = _asof)
```

**Family Skills**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(fact_role_skill[skill]), dim_date[Date] = _asof)
```

**Family Skill Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_role_skill[skill_id]), SUM(fact_role_skill[jobs])), dim_date[Date] = _asof)
```

**Family Demand Share**

```dax
DIVIDE([Family Skill Jobs], [Total Jobs])
```

**Family Gap Index**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_role_skill[skill_id]) && HASONEVALUE(fact_role_skill[role_family]), MAX(fact_role_skill[gap_index])), dim_date[Date] = _asof)
```

**Family Skill Lift**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(dim_role_family[role_family]) && HASONEVALUE(dim_skill[skill_id]), DIVIDE(DIVIDE(SUM(fact_role_skill[jobs]), MAX(fact_role_skill[family_jobs])), DIVIDE(CALCULATE(SUM(fact_role_skill[jobs]), REMOVEFILTERS(dim_role_family)) - SUM(fact_role_skill[jobs]), [Market Jobs] - MAX(fact_role_skill[family_jobs])))), dim_date[Date] = _asof)
```

**Source Skill Signature Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_source_role[skill_id]), SUM(fact_source_role[skill_jobs])), dim_date[Date] = _asof, fact_source_role[row_kind] = "skill")
```

**Family Top Skill**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(fact_role_skill[skill]), [Family Demand Share], DESC), fact_role_skill[skill], ", "), dim_date[Date] = _asof)
```

**Largest Family**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(fact_role_daily[role_family]), [Family Feed Jobs], DESC), fact_role_daily[role_family], ", "), dim_date[Date] = _asof)
```

### Demand

**Skill Job Count**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(dim_skill[skill_id]) && NOT ISCROSSFILTERED(dim_source) && NOT (ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family)), IF(ISCROSSFILTERED(dim_country), SUM(fact_country_skill[jobs]), SUM(fact_role_skill[jobs]))), dim_date[Date] = _asof)
```

**Skill Mentions**

```dax
SUMX(VALUES(dim_skill[skill_id]), [Skill Job Count])
```

**Demand Share**

```dax
DIVIDE([Skill Job Count], [Total Jobs])
```

**Demand Rank**

```dax
RANKX(ALL(dim_skill[skill]), [Skill Job Count], , DESC, DENSE)
```

**Skills Ranked**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30))
```

**Soft Skill Mentions**

```dax
SUMX(VALUES(dim_skill[skill_id]), CALCULATE([Skill Job Count], dim_skill[is_soft_skill] = 1))
```

**Soft Skill Share**

```dax
DIVIDE([Soft Skill Mentions], CALCULATE([Skill Mentions], ALL(dim_skill)))
```

**Top Skill**

```dax
CONCATENATEX(TOPN(1, VALUES(dim_skill[skill]), [Skill Job Count], DESC), dim_skill[skill], ", ")
```

### Supply

**Skill Course Count**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(VAR _scoped = ISCROSSFILTERED(fact_provider) || ISFILTERED(dim_catalog) VAR _pairs = CALCULATETABLE(SUMMARIZE(fact_provider, fact_provider[source], fact_provider[provider]), KEEPFILTERS(TREATAS(VALUES(dim_catalog[source]), fact_provider[source]))) RETURN IF(_scoped, IF([Run Date] = [Published Run Date] && HASONEVALUE(dim_skill[skill_id]) && NOT ISEMPTY(_pairs), COALESCE(CALCULATE(SUM(bridge_provider_skill[courses]), TREATAS(_pairs, bridge_provider_skill[source], bridge_provider_skill[provider])), 0)), IF(MAX(dim_date[courses]) > 0, COALESCE(DISTINCTCOUNT(bridge_course_skill[course_key]), 0))), dim_date[Date] = _asof)
```

**Course Skill Matches**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(bridge_course_skill), dim_date[Date] = _asof)
```

**Courses In Skill Scope**

```dax
IF(ISFILTERED(dim_skill) || ISCROSSFILTERED(dim_skill), SUM(bridge_provider_skill[courses]), [Courses])
```

**Supply Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(VAR _scoped = ISCROSSFILTERED(fact_provider) || ISFILTERED(dim_catalog) VAR _base = IF(_scoped, CALCULATE([Courses], KEEPFILTERS(TREATAS(VALUES(dim_catalog[source]), fact_provider[source]))), MAX(dim_date[courses])) RETURN DIVIDE([Skill Course Count], _base), dim_date[Date] = _asof)
```

**Courses With Hours**

```dax
SUM(fact_provider[hours_stated])
```

**Hours Known %**

```dax
DIVIDE([Courses With Hours], [Courses])
```

**Avg Hours**

```dax
DIVIDE(SUMX(fact_provider, fact_provider[hours_stated] * fact_provider[hours_avg]), SUM(fact_provider[hours_stated]))
```

**Median Hours Band**

```dax
VAR T = FILTER(CALCULATETABLE(VALUES(fact_course_profile[hours_bucket]), fact_course_profile[row_kind] = "hours"), fact_course_profile[hours_bucket] <> "not stated") VAR Tab = ADDCOLUMNS(T, "@b", fact_course_profile[hours_bucket], "@o", CALCULATE(MIN(fact_course_profile[hours_order])), "@c", CALCULATE(CALCULATE(SUM(fact_course_profile[hours_courses]), REMOVEFILTERS(fact_course_profile[level])))) VAR Run = ADDCOLUMNS(Tab, "@run", SUMX(FILTER(Tab, [@o] <= EARLIER([@o])), [@c])) VAR Total = SUMX(Tab, [@c]) VAR Band = MINX(FILTER(Run, [@run] >= Total / 2), [@o]) RETURN MAXX(FILTER(Run, [@o] = Band), [@b])
```

**Certificate Share**

```dax
DIVIDE(SUMX(fact_provider, fact_provider[courses] * fact_provider[certificate_share]), [Courses])
```

**Beginner Share**

```dax
DIVIDE(CALCULATE(CALCULATE(SUM(fact_course_profile[level_courses]), REMOVEFILTERS(fact_course_profile[hours_bucket]), REMOVEFILTERS(fact_course_profile[hours_order])), fact_course_profile[level] = "Beginner"), [Courses])
```

**Provider Share**

```dax
DIVIDE([Courses], CALCULATE([Courses], ALL(fact_provider[provider])))
```

**Top Provider**

```dax
CONCATENATEX(TOPN(1, VALUES(fact_provider[provider]), [Courses], DESC), fact_provider[provider], ", ")
```

**Published Courses Teaching a Skill**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(bridge_course_skill[course_key]), dim_date[Date] = _asof, dim_course[metadata_published] = 1)
```

**Published Courses Teaching Nothing**

```dax
SUM(dim_catalog[published_courses]) - [Published Courses Teaching a Skill]
```

**Courses Updated Recently**

```dax
ROUND(SUMX(fact_provider, fact_provider[courses] * fact_provider[updated_recent_share]), 0)
```

### Gap

**Gap Index**

```dax
VAR _share = [Supply Share] RETURN IF(NOT ISBLANK(_share), DIVIDE([Demand Share], MAX(_share, [Gap Floor])))
```

**Gap Quadrant**

```dax
SWITCH(TRUE(), [Demand Share] >= 0.05 && [Supply Share] < 0.01, "High demand, low supply", [Demand Share] >= 0.05, "High demand, well supplied", [Supply Share] >= 0.05, "Low demand, oversupplied", "Low demand, low supply")
```

**High Demand Low Supply**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Demand Share] >= 0.05 && [Supply Share] < 0.01))
```

**Uncovered Skills**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0))
```

**Top Uncovered Skill**

```dax
CONCATENATEX(TOPN(1, FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Skill Job Count], DESC), dim_skill[skill], ", ")
```

**Over-Represented Skills**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Supply Share] > [Demand Share]))
```

**Gap Signal**

```dax
SWITCH(TRUE(), [Skill Course Count] = 0, "No mentions", [Gap Index] > 15, "High", [Gap Index] > 8, "Medium", "Low")
```

**Gap Signal Colour**

```dax
SWITCH([Gap Signal], "High", "#E6EFFD", "Medium", "#FFF4DC", "Low", "#EDF2FA", "#FFFFFF")
```

**Over-Represented Flag**

```dax
IF([Supply Share] > [Demand Share], 1, 0)
```

**Uncovered Demand Share**

```dax
SUMX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Demand Share])
```

**Oversupplied Skills**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Supply Share] >= 0.05 && [Demand Share] < 0.05))
```

**Thin Coverage Skills**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(COUNTROWS(fact_role_skill), fact_role_skill[thin_coverage] = 1), dim_date[Date] = _asof)
```

**Thin Coverage %**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Thin Coverage Skills], COUNTROWS(fact_role_skill)), dim_date[Date] = _asof)
```

**Taught But Not Asked**

```dax
COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Course Count] > 0 && [Skill Job Count] = 0))
```

**Median Gap Index**

```dax
MEDIANX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30), [Gap Index])
```

**Priority Score**

```dax
[Demand Share] * [Gap Index]
```

### Paths

**Path Steps**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_learning_path), dim_date[Date] = _asof)
```

**Path Coverage %**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_learning_path[role_family]), DIVIDE(MAX(fact_learning_path[covered_after]), MAX(fact_learning_path[required]))), dim_date[Date] = _asof)
```

**Path Hours**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_learning_path[hours]), dim_date[Date] = _asof)
```

**Path Missing Skills**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_learning_path[role_family]), MAX(fact_learning_path[required]) - MAX(fact_learning_path[covered_after])), dim_date[Date] = _asof)
```

**Families With a Path**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(fact_learning_path[role_family]), dim_date[Date] = _asof)
```

**Average Coverage**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(AVERAGEX(VALUES(fact_learning_path[role_family]), [Path Coverage %]), dim_date[Date] = _asof)
```

**Average Path Hours**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(AVERAGEX(VALUES(fact_learning_path[role_family]), [Path Hours]), dim_date[Date] = _asof)
```

**Best Covered Family**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(fact_learning_path[role_family]), [Path Coverage %], DESC), fact_learning_path[role_family], ", "), dim_date[Date] = _asof)
```

**Coverage Rank**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(RANKX(ALL(fact_learning_path[role_family]), [Path Coverage %], , DESC, DENSE), dim_date[Date] = _asof)
```

**Hours per Step**

```dax
DIVIDE([Path Hours], [Path Steps])
```

### Health

**Gates Passed Text**

```dax
"Quality gates passed (" & [Gates Passed] & "/" & [Gates Run] & ")"
```

**Run Label**

```dax
"RUN · " & UPPER(FORMAT([Last Run Date], "DD MMM YYYY"))
```

**Gate Pass Rate**

```dax
DIVIDE([Gates Passed], [Gates Run])
```

**Gates Passed**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_gate, fact_gate[passed] = 1 && NOT CONTAINSSTRING(fact_gate[detail], "NOT CHECKED") && NOT CONTAINSSTRING(fact_gate[detail], "EXEMPT"))), dim_date[Date] = _asof)
```

**Gates Not Checked**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_gate, CONTAINSSTRING(fact_gate[detail], "NOT CHECKED") || CONTAINSSTRING(fact_gate[detail], "EXEMPT"))), dim_date[Date] = _asof)
```

**Gates Run**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_gate), dim_date[Date] = _asof)
```

**Sources Reporting**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(fact_run), dim_date[Date] = _asof)
```

**Sources In Error**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_run, CONTAINSSTRING(fact_run[status], "error"))), dim_date[Date] = _asof)
```

**Sources Partial**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_run, CONTAINSSTRING(fact_run[status], "partial"))), dim_date[Date] = _asof)
```

**Records Clean**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_run[records_clean]), dim_date[Date] = _asof)
```

**Records Raw**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_run[records_raw]), dim_date[Date] = _asof)
```

**Raw to Clean**

```dax
DIVIDE([Records Clean], [Records Raw])
```

**Days Since Last Pull**

```dax
DATEDIFF(MAX(fact_run[run_date]), TODAY(), DAY)
```

**Freshness Flag**

```dax
SWITCH(TRUE(), [Days Since Last Pull] > 3, "Stale", [Days Since Last Pull] > 1, "Check", "Fresh")
```

**Runs Recorded**

```dax
CALCULATE(DISTINCTCOUNT(fact_skill_daily[run_date]), fact_skill_daily[run_quality] = "full")
```

**Runs Not Comparable**

```dax
CALCULATE(DISTINCTCOUNT(fact_skill_daily[run_date]), fact_skill_daily[run_quality] <> "full", fact_skill_daily[has_daily] = 1)
```

**Skill Share Change**

```dax
VAR Today = CALCULATE(AVERAGE(fact_skill_daily[demand_share]), fact_skill_daily[run_quality] = "full") VAR Before = CALCULATE(AVERAGE(fact_skill_daily[demand_share]), DATEADD(dim_date[Date], -1, DAY), fact_skill_daily[run_quality] = "full") RETURN IF(NOT ISBLANK(Today) && NOT ISBLANK(Before), Today - Before)
```

### Countries

**Job Mix Scope**

```dax
IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_country) || ISCROSSFILTERED(dim_source), "Job mix is market-wide: it has no source, country or family column, so those slicers do not apply", BLANK())
```

**Coverage Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_source_location[coverage_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_source_location[country_iso2]), REMOVEFILTERS(fact_source_location[source_kind])), dim_date[Date] = _asof)
```

**Placed Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(CALCULATE(SUM(fact_source_location[coverage_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_source_location[country_iso2]), REMOVEFILTERS(fact_source_location[source_kind])), fact_source_location[country_method] <> "unresolved"), dim_date[Date] = _asof)
```

**Unplaced Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(CALCULATE(SUM(fact_source_location[coverage_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_source_location[country_iso2]), REMOVEFILTERS(fact_source_location[source_kind])), fact_source_location[country_method] = "unresolved"), dim_date[Date] = _asof)
```

**Several Countries Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(CALCULATE(SUM(fact_source_location[coverage_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_source_location[country_iso2]), REMOVEFILTERS(fact_source_location[source_kind])), fact_source_location[unresolved_reason] = "multiple_countries"), dim_date[Date] = _asof)
```

**Not Placeable Jobs**

```dax
[Unplaced Jobs] - [Several Countries Jobs]
```

**Several Countries Share**

```dax
DIVIDE([Several Countries Jobs], [Market Jobs])
```

**Not Placeable Share**

```dax
DIVIDE([Not Placeable Jobs], [Market Jobs])
```

**Unrecognised Location Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(CALCULATE(SUM(fact_source_location[coverage_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[region_group]), REMOVEFILTERS(fact_source_location[country_iso2]), REMOVEFILTERS(fact_source_location[source_kind])), fact_source_location[unresolved_reason] = "unrecognised"), dim_date[Date] = _asof)
```

**Placed Share**

```dax
DIVIDE([Placed Jobs], [Market Jobs])
```

**Unplaced Share**

```dax
DIVIDE([Unplaced Jobs], [Market Jobs])
```

**Countries Placed**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_country_daily, fact_country_daily[has_placement] = 1)), dim_date[Date] = _asof)
```

**Country Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_country_daily[jobs]), dim_date[Date] = _asof)
```

**Country Share of Placed Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Country Jobs], CALCULATE([Country Jobs], ALL(fact_country_daily))), dim_date[Date] = _asof)
```

**Country Share of All Jobs**

```dax
DIVIDE([Country Jobs], [Market Jobs])
```

**Named Country Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_country_daily[named_jobs]), dim_date[Date] = _asof)
```

**Place Country Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_country_daily[place_jobs]), dim_date[Date] = _asof)
```

**Named Country Share**

```dax
DIVIDE([Named Country Jobs], [Country Jobs])
```

**Top Country**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, CALCULATETABLE(VALUES(fact_country_daily[country]), fact_country_daily[has_placement] = 1), [Country Jobs], DESC), fact_country_daily[country], ", "), dim_date[Date] = _asof)
```

**Top Country Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(MAXX(CALCULATETABLE(VALUES(fact_country_daily[country]), fact_country_daily[has_placement] = 1), [Country Jobs]), CALCULATE([Country Jobs], ALL(fact_country_daily))), dim_date[Date] = _asof)
```

**Top Five Countries Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(SUMX(TOPN(5, CALCULATETABLE(VALUES(fact_country_daily[country]), fact_country_daily[has_placement] = 1), [Country Jobs], DESC), [Country Jobs]), CALCULATE([Country Jobs], ALL(fact_country_daily))), dim_date[Date] = _asof)
```

**Single Country Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_country_daily[single_jobs]), dim_date[Date] = _asof)
```

**Listed Country Mentions**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(SUM(fact_country_daily[listed_country_mentions]), dim_date[Date] = _asof)
```

**Countries Reached**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_country_daily, fact_country_daily[single_jobs] + fact_country_daily[listed_country_mentions] > 0)), dim_date[Date] = _asof)
```

**Countries Listed Only**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(fact_country_daily, fact_country_daily[single_jobs] = 0 && fact_country_daily[listed_country_mentions] > 0)), dim_date[Date] = _asof)
```

**Listed to Single Ratio**

```dax
DIVIDE([Listed Country Mentions], [Single Country Jobs])
```

**Country Skill Threshold**

```dax
30
```

**Country Skill Coverage**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(ISCROSSFILTERED(dim_country), IF(COUNTROWS(fact_country_skill) > 0, "Inside: " & [Country Skill Threshold] & " or more placed postings, skill comparison available", "Below the " & [Country Skill Threshold] & " posting threshold: no skill comparison for this selection")), dim_date[Date] = _asof)
```

**Countries Ranked**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DISTINCTCOUNT(fact_country_skill[country]), dim_date[Date] = _asof)
```

**Country Skill Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_country_skill[skill_id]), SUM(fact_country_skill[jobs])), dim_date[Date] = _asof)
```

**Country Skill Demand**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Country Skill Jobs], MAX(fact_country_skill[country_jobs])), dim_date[Date] = _asof)
```

**Country Gap Index**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(IF(HASONEVALUE(fact_country_skill[skill_id]) && HASONEVALUE(fact_country_skill[country_iso2]), MAX(fact_country_skill[gap_index])), dim_date[Date] = _asof)
```

**Country Priority Score**

```dax
[Country Skill Demand] * [Country Gap Index]
```

**Country Top Gap Skill**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CONCATENATEX(TOPN(1, VALUES(fact_country_skill[skill]), [Country Priority Score], DESC), fact_country_skill[skill], ", "), dim_date[Date] = _asof)
```

**Country Thin Skills**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(COUNTROWS(fact_country_skill), fact_country_skill[thin_coverage] = 1), dim_date[Date] = _asof)
```

**Board Jobs Remote**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[source_kind] = "remote_board"), dim_date[Date] = _asof)
```

**Board Jobs Company**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[source_kind] = "company_board"), dim_date[Date] = _asof)
```

**Work Mode Stated Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[work_mode] <> "unknown"), SUM(fact_job_mix[jobs])), dim_date[Date] = _asof)
```

**Remote Share of Stated**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[work_mode] = "remote"), CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[work_mode] <> "unknown")), dim_date[Date] = _asof)
```

**Employment Stated Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[employment_type_std] <> "unknown"), SUM(fact_job_mix[jobs])), dim_date[Date] = _asof)
```

**Full Time Share of Stated**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE(CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[employment_type_std] = "full_time"), CALCULATE(SUM(fact_job_mix[jobs]), fact_job_mix[employment_type_std] <> "unknown")), dim_date[Date] = _asof)
```

**Source Region Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_source_location[region_jobs]), REMOVEFILTERS(dim_country), REMOVEFILTERS(fact_source_location[country_method]), REMOVEFILTERS(fact_source_location[unresolved_reason]), REMOVEFILTERS(fact_source_location[country_iso2])), dim_date[Date] = _asof)
```

**Source Region Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Source Region Jobs], CALCULATE([Source Region Jobs], ALL(fact_source_location[region_group]))), dim_date[Date] = _asof)
```

**Source Family Jobs**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(CALCULATE(SUM(fact_source_role[role_jobs]), REMOVEFILTERS(dim_skill), REMOVEFILTERS(fact_source_role[skill_id])), dim_date[Date] = _asof)
```

**Source Family Share**

```dax
VAR _asof = [Run Date] RETURN CALCULATE(DIVIDE([Source Family Jobs], CALCULATE([Source Family Jobs], ALL(fact_source_role[role_family]))), dim_date[Date] = _asof)
```
