# Page 1: every number and the measure behind it

> Run of 13 Dec 2026. Each figure on the Overview page, the measure that produces it (definitions in dashboard/measures.dax), and the value. The page this list was first checked against (docs/assets/powerbi/new/overview.html) is no longer built, so these values are NOT checked against a rendered page; they are checked by the cross-checks in section 3.

## 1. How the numbers are produced

Power BI Desktop is not available where the pipeline runs, so the DAX could not be executed here. `pipeline/measure_values.py` writes each measure again in pandas, one function per measure with the same name, and the page is drawn from those functions. The DAX itself has not been executed. The values below are what these definitions return in pandas on the exported tables, and the cross-checks in section 3 prove that each total reached by two routes agrees. The first time the model is loaded in Power BI, section 2 is the list to compare against the cards: any card that differs is a measure or relationship to fix.

## 2. Every number on the page, and the page-8 figures the documents quote

| Area | Shown as | Value | Measure |
|---|---|---:|---|
| Header | Quality gates passed | 274/334 (counted by the run, not audited) | `[Gates Passed] / [Gates Run]` |
| Header | RUN | 13 DEC 2026 | `[Last Run Date]` |
| KPI 1.1 | Current postings | 23,026 | `[Total Jobs]` |
| KPI 1.2 | Course items | 8,037 | `[Courses]` |
| KPI 1.3 | Role families | 14 | `[Role Families]` |
| KPI 1.4 | Skills mapped | 181 | `[Skills Tracked]` |
| KPI 1.5 | Unassigned postings | 9.8% | `[Unassigned Share]` |
| Map panel | postings placeable (numerator) | 20,360 | `[Placed Jobs]` |
| Map panel | postings placeable (denominator) | 23,026 | `[Market Jobs]` |
| Map caption | United States | 9,116 | `[Country Jobs] for US` |
| Map caption | Germany | 1,979 | `[Country Jobs] for DE` |
| Map caption | United Kingdom | 1,941 | `[Country Jobs] for GB` |
| Map caption | countries placed | 125 | `[Countries Placed]` |
| Map strip | ONE COUNTRY | 20,360 | `[Placed Jobs]` |
| Map strip | ONE COUNTRY share | 88.4% | `[Placed Share]` |
| Map strip | SEVERAL COUNTRIES | 1,001 | `[Several Countries Jobs]` |
| Map strip | SEVERAL COUNTRIES share | 4.3% | `[Several Countries Jobs] / [Market Jobs]` |
| Map strip | NOT PLACEABLE | 1,665 | `[Not Placeable Jobs]` |
| Map strip | NOT PLACEABLE share | 7.2% | `[Not Placeable Jobs] / [Market Jobs]` |
| Top demanded skills | Recruiting: job mentions | 4,534 | `[Skill Job Count]` |
| Top demanded skills | Recruiting: course mentions | 0 | `[Skill Course Count]` |
| Top demanded skills | Recruiting: gap signal | No mentions | `[Gap Signal]` |
| Top demanded skills | Generative AI: job mentions | 4,441 | `[Skill Job Count]` |
| Top demanded skills | Generative AI: course mentions | 103 | `[Skill Course Count]` |
| Top demanded skills | Generative AI: gap signal | High | `[Gap Signal]` |
| Top demanded skills | Python: job mentions | 4,175 | `[Skill Job Count]` |
| Top demanded skills | Python: course mentions | 97 | `[Skill Course Count]` |
| Top demanded skills | Python: gap signal | High | `[Gap Signal]` |
| Top demanded skills | APIs: job mentions | 4,154 | `[Skill Job Count]` |
| Top demanded skills | APIs: course mentions | 81 | `[Skill Course Count]` |
| Top demanded skills | APIs: gap signal | High | `[Gap Signal]` |
| Top demanded skills | SQL: job mentions | 3,456 | `[Skill Job Count]` |
| Top demanded skills | SQL: course mentions | 212 | `[Skill Course Count]` |
| Top demanded skills | SQL: gap signal | Low | `[Gap Signal]` |
| Top demanded skills | Supply Chain / Logistics: job mentions | 3,375 | `[Skill Job Count]` |
| Top demanded skills | Supply Chain / Logistics: course mentions | 175 | `[Skill Course Count]` |
| Top demanded skills | Supply Chain / Logistics: gap signal | Low | `[Gap Signal]` |
| Top demanded skills | CRM: job mentions | 3,353 | `[Skill Job Count]` |
| Top demanded skills | CRM: course mentions | 7 | `[Skill Course Count]` |
| Top demanded skills | CRM: gap signal | High | `[Gap Signal]` |
| Insight | ranked skills with no course | 36 | `[Uncovered Skills]` |
| Insight | ranked skills | 176 | `[Skills Ranked]` |
| Insight | Recruiting postings | 4,534 | `[Skill Job Count] for the skill [Top Uncovered Skill]` |
| Insight | Recruiting share of postings | 19.7% | `[Demand Share]` |
| Insight | postings that fit no single country, share | 11.6% | `[Unplaced Jobs] / [Market Jobs]` |
| Insight | postings that fit no single country | 2,666 | `[Unplaced Jobs]` |
| Insight | postings with unrecognised location text | 619 | `[Unrecognised Location Jobs]` |
| Page 8 | United States share of placed postings | 44.8% | `[Country Jobs] for US / [Placed Jobs]` |
| Page 8 | Germany share of placed postings | 9.7% | `[Country Jobs] for DE / [Placed Jobs]` |
| Page 8 | United Kingdom share of placed postings | 9.5% | `[Country Jobs] for GB / [Placed Jobs]` |
| Page 8 | top five countries share of placed postings | 71.8% | `top five [Country Jobs] / [Placed Jobs]` |
| Page 8 | countries that appear only in postings naming several countries | 108 | `mart_country_reach: single_jobs 0 and listed_country_mentions above 0` |
| Page 8 | work mode stated | 52.7% | `1 - the unknown member of mart_job_mix[work_mode]` |
| Page 8 | employment type stated | 60.3% | `1 - the unknown member of mart_job_mix[employment_type_std]` |
| Job source mix | Greenhouse | 9,595 | `[Source Region Jobs] by source` |
| Job source mix | Himalayas | 5,049 | `[Source Region Jobs] by source` |
| Job source mix | Arbeitnow | 4,226 | `[Source Region Jobs] by source` |
| Job source mix | Ashby | 2,490 | `[Source Region Jobs] by source` |
| Job source mix | Jobicy | 1,470 | `[Source Region Jobs] by source` |
| Job source mix | Lever | 99 | `[Source Region Jobs] by source` |
| Job source mix | Remote OK | 85 | `[Source Region Jobs] by source` |
| Job source mix | Remotive | 12 | `[Source Region Jobs] by source` |
| Job source mix | Greenhouse share | 41.7% | `[Source Share of Jobs]` |
| Job source mix | top two sources share | 63.6% | `[Top Two Sources Share]` |
| Free course supply | Microsoft Learn | 4,668 | `[Courses] by catalog` |
| Free course supply | MIT Learn | 2,780 | `[Courses] by catalog` |
| Free course supply | MITx | 489 | `[Courses] by catalog` |
| Free course supply | freeCodeCamp | 100 | `[Courses] by catalog` |
| Free course supply | total items | 8,037 | `[Courses]` |
| Free course supply | collected catalogs | 4 | `[Catalogs Collected]` |
| Free course supply | Microsoft Learn share | 58.1% | `[Catalog Share]` |
| Free course supply | free share | 96.9% | `[Free Share]` |
| Higher course representation | Azure: jobs | 2,049 | `[Skill Job Count]` |
| Higher course representation | Azure: courses | 1,619 | `[Skill Course Count]` |
| Higher course representation | Windows / Active Directory: jobs | 346 | `[Skill Job Count]` |
| Higher course representation | Windows / Active Directory: courses | 388 | `[Skill Course Count]` |
| Higher course representation | Teaching: jobs | 417 | `[Skill Job Count]` |
| Higher course representation | Teaching: courses | 242 | `[Skill Course Count]` |
| Higher course representation | ranked skills with a bigger share of courses | 4 | `[Over-Represented Skills]` |
| Salary coverage | postings with annual USD pay | 1,849 | `[Salary Stated Jobs]` |
| Salary coverage | of postings (denominator) | 23,026 | `[Market Jobs]` |
| Salary coverage | reported share | 8.0% | `[Salary Coverage %]` |
| Salary coverage | not reported share | 92.0% | `[Salary Not Stated Share]` |

Lever covers one board from 10 Dec 2026. Spotify's Lever board stopped answering with postings (an empty list with HTTP 200, while SonarSource's board on the same system answered in the same run), so that employer left the curated list. Lever's count is one board's postings; the fall from two boards is the list getting smaller, not fewer jobs at the employers still covered.

83 figures, computed from the exports. Not checked against a rendered page.

Three values on the page are parameters, not measures: the minimum group size (10), the skill ranking threshold (30) and the gap signal bands (High above 15, Medium above 8). The blocked catalog list is text from the source register and has no numbers.

## 3. Cross-checks

| Check | Route A | Route B | Result |
|---|---:|---:|---|
| Total Jobs = Coverage Jobs (mart_country_coverage) | 23,026 | 23,026 | pass |
| Total Jobs = Source Region Jobs (mart_source_region) | 23,026 | 23,026 | pass |
| Total Jobs = denominator_jobs in mart_skill_gap | 23,026 | 23,026 | pass |
| Total Jobs = sum of family_jobs, one value per family (mart_family_skill_gap) | 23,026 | 23,026 | pass |
| Placed Jobs = mart_country_summary jobs | 20,360 | 20,360 | pass |
| Courses = denominator_courses in mart_skill_gap | 8,037 | 8,037 | pass |
| Courses = stg_course rows | 8,037 | 8,037 | pass |
| skill job counts equal mart_skill_gap[jobs] (measure mirror vs column) | 218,356 | 218,356 | pass |
| skill course counts equal mart_skill_gap[courses] | 7,524 | 7,524 | pass |
| Gap Index equals mart_skill_gap[gap_index] to 2 decimals on every skill | 181 | 181 | pass |
| family_jobs = jobs_all_sources for every family row | 2,335 | 2,335 | pass |
