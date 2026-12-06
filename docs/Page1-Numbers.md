# Page 1: every number and the measure behind it

> Run of 6 Dec 2026. Each figure on the Overview page, the measure that produces it (definitions in dashboard/measures.dax), and the value. The page this list was first checked against (docs/assets/powerbi/new/overview.html) is no longer built, so these values are NOT checked against a rendered page; they are checked by the cross-checks in section 3.

## 1. How the numbers are produced

Power BI Desktop is not available where the pipeline runs, so the DAX could not be executed here. `pipeline/measure_values.py` writes each measure again in pandas, one function per measure with the same name, and the page is drawn from those functions. The DAX itself has not been executed. The values below are what these definitions return in pandas on the exported tables, and the cross-checks in section 3 prove that each total reached by two routes agrees. The first time the model is loaded in Power BI, section 2 is the list to compare against the cards: any card that differs is a measure or relationship to fix.

## 2. Every number on the page

| Area | Shown as | Value | Measure |
|---|---|---:|---|
| Header | Quality gates passed | 116/116 | `[Gates Passed] / [Gates Run]` |
| Header | RUN | 06 DEC 2026 | `[Last Run Date]` |
| KPI 1.1 | Current postings | 24,129 | `[Total Jobs]` |
| KPI 1.2 | Course items | 8,012 | `[Courses]` |
| KPI 1.3 | Role families | 15 | `[Role Families]` |
| KPI 1.4 | Skills mapped | 181 | `[Skills Tracked]` |
| KPI 1.5 | Unassigned postings | 10.6% | `[Unassigned Share]` |
| Map panel | postings placeable (numerator) | 20,928 | `[Placed Jobs]` |
| Map panel | postings placeable (denominator) | 24,129 | `[Market Jobs]` |
| Map caption | United States | 8,374 | `[Country Jobs] for US` |
| Map caption | Germany | 2,539 | `[Country Jobs] for DE` |
| Map caption | United Kingdom | 2,005 | `[Country Jobs] for GB` |
| Map caption | countries placed | 113 | `[Countries Placed]` |
| Map strip | ONE COUNTRY | 20,928 | `[Placed Jobs]` |
| Map strip | ONE COUNTRY share | 86.7% | `[Placed Share]` |
| Map strip | SEVERAL COUNTRIES | 891 | `[Several Countries Jobs]` |
| Map strip | SEVERAL COUNTRIES share | 3.7% | `[Several Countries Jobs] / [Market Jobs]` |
| Map strip | NOT PLACEABLE | 2,310 | `[Not Placeable Jobs]` |
| Map strip | NOT PLACEABLE share | 9.6% | `[Not Placeable Jobs] / [Market Jobs]` |
| Top demanded skills | Recruiting: job mentions | 4,574 | `[Skill Job Count]` |
| Top demanded skills | Recruiting: course mentions | 0 | `[Skill Course Count]` |
| Top demanded skills | Recruiting: gap signal | No mentions | `[Gap Signal]` |
| Top demanded skills | Generative AI: job mentions | 4,318 | `[Skill Job Count]` |
| Top demanded skills | Generative AI: course mentions | 103 | `[Skill Course Count]` |
| Top demanded skills | Generative AI: gap signal | Medium | `[Gap Signal]` |
| Top demanded skills | Python: job mentions | 4,225 | `[Skill Job Count]` |
| Top demanded skills | Python: course mentions | 97 | `[Skill Course Count]` |
| Top demanded skills | Python: gap signal | Medium | `[Gap Signal]` |
| Top demanded skills | APIs: job mentions | 4,058 | `[Skill Job Count]` |
| Top demanded skills | APIs: course mentions | 80 | `[Skill Course Count]` |
| Top demanded skills | APIs: gap signal | High | `[Gap Signal]` |
| Top demanded skills | Brand Strategy: job mentions | 3,615 | `[Skill Job Count]` |
| Top demanded skills | Brand Strategy: course mentions | 9 | `[Skill Course Count]` |
| Top demanded skills | Brand Strategy: gap signal | High | `[Gap Signal]` |
| Top demanded skills | SQL: job mentions | 3,437 | `[Skill Job Count]` |
| Top demanded skills | SQL: course mentions | 213 | `[Skill Course Count]` |
| Top demanded skills | SQL: gap signal | Low | `[Gap Signal]` |
| Top demanded skills | Supply Chain / Logistics: job mentions | 3,351 | `[Skill Job Count]` |
| Top demanded skills | Supply Chain / Logistics: course mentions | 174 | `[Skill Course Count]` |
| Top demanded skills | Supply Chain / Logistics: gap signal | Low | `[Gap Signal]` |
| Insight | ranked skills with no course | 34 | `[Uncovered Skills]` |
| Insight | ranked skills | 175 | `[Skills Ranked]` |
| Insight | Recruiting postings | 4,574 | `[Skill Job Count] for the skill [Top Uncovered Skill]` |
| Insight | Recruiting share of postings | 19.0% | `[Demand Share]` |
| Insight | postings that fit no single country, share | 13.3% | `[Unplaced Jobs] / [Market Jobs]` |
| Insight | postings that fit no single country | 3,201 | `[Unplaced Jobs]` |
| Insight | postings with unrecognised location text | 923 | `[Unrecognised Location Jobs]` |
| Job source mix | Greenhouse | 9,602 | `[Source Region Jobs] by source` |
| Job source mix | Arbeitnow | 6,074 | `[Source Region Jobs] by source` |
| Job source mix | Himalayas | 5,201 | `[Source Region Jobs] by source` |
| Job source mix | Ashby | 2,461 | `[Source Region Jobs] by source` |
| Job source mix | Jobicy | 482 | `[Source Region Jobs] by source` |
| Job source mix | Lever | 208 | `[Source Region Jobs] by source` |
| Job source mix | Remote OK | 88 | `[Source Region Jobs] by source` |
| Job source mix | Remotive | 13 | `[Source Region Jobs] by source` |
| Job source mix | Greenhouse share | 39.8% | `[Source Share of Jobs]` |
| Job source mix | top two sources share | 65.0% | `[Top Two Sources Share]` |
| Free course supply | Microsoft Learn | 4,649 | `[Courses] by catalog` |
| Free course supply | MIT Learn | 2,780 | `[Courses] by catalog` |
| Free course supply | MITx | 482 | `[Courses] by catalog` |
| Free course supply | freeCodeCamp | 101 | `[Courses] by catalog` |
| Free course supply | total items | 8,012 | `[Courses]` |
| Free course supply | collected catalogs | 4 | `[Catalogs Collected]` |
| Free course supply | Microsoft Learn share | 58.0% | `[Catalog Share]` |
| Free course supply | free share | 97.0% | `[Free Share]` |
| Higher course representation | Azure: jobs | 2,074 | `[Skill Job Count]` |
| Higher course representation | Azure: courses | 1,607 | `[Skill Course Count]` |
| Higher course representation | Windows / Active Directory: jobs | 362 | `[Skill Job Count]` |
| Higher course representation | Windows / Active Directory: courses | 384 | `[Skill Course Count]` |
| Higher course representation | Teaching: jobs | 463 | `[Skill Job Count]` |
| Higher course representation | Teaching: courses | 242 | `[Skill Course Count]` |
| Higher course representation | ranked skills with a bigger share of courses | 4 | `[Over-Represented Skills]` |
| Salary coverage | postings with annual USD pay | 1,319 | `[Salary Stated Jobs]` |
| Salary coverage | of postings (denominator) | 24,129 | `[Market Jobs]` |
| Salary coverage | reported share | 5.5% | `[Salary Coverage %]` |
| Salary coverage | not reported share | 94.5% | `[Salary Not Stated Share]` |

76 figures, computed from the exports. Not checked against a rendered page.

Three values on the page are parameters, not measures: the minimum group size (10), the skill ranking threshold (30) and the gap signal bands (High above 15, Medium above 8). The blocked catalog list is text from the source register and has no numbers.

## 3. Cross-checks

| Check | Route A | Route B | Result |
|---|---:|---:|---|
| Total Jobs = Coverage Jobs (mart_country_coverage) | 24,129 | 24,129 | pass |
| Total Jobs = Source Region Jobs (mart_source_region) | 24,129 | 24,129 | pass |
| Total Jobs = denominator_jobs in mart_skill_gap | 24,129 | 24,129 | pass |
| Total Jobs = sum of family_jobs, one value per family (mart_family_skill_gap) | 24,129 | 24,129 | pass |
| Placed Jobs = mart_country_summary jobs | 20,928 | 20,928 | pass |
| Courses = denominator_courses in mart_skill_gap | 8,012 | 8,012 | pass |
| Courses = stg_course rows | 8,012 | 8,012 | pass |
| skill job counts equal mart_skill_gap[jobs] (measure mirror vs column) | 226,306 | 226,306 | pass |
| skill course counts equal mart_skill_gap[courses] | 7,641 | 7,641 | pass |
| Gap Index equals mart_skill_gap[gap_index] to 2 decimals on every skill | 181 | 181 | pass |
| family_jobs = jobs_all_sources for every family row | 2,331 | 2,331 | pass |
