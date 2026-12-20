# Page 1: every number and the measure behind it

> Run of 20 Dec 2026. Each figure on the Overview page, the measure that produces it (definitions in dashboard/measures.dax), and the value. The page this list was first checked against (docs/assets/powerbi/new/overview.html) is no longer built, so these values are NOT checked against a rendered page; they are checked by the cross-checks in section 3.

## 1. How the numbers are produced

Power BI Desktop is not available where the pipeline runs, so the DAX could not be executed here. `pipeline/measure_values.py` writes each measure again in pandas, one function per measure with the same name, and the page is drawn from those functions. The DAX itself has not been executed. The values below are what these definitions return in pandas on the exported tables, and the cross-checks in section 3 prove that each total reached by two routes agrees. The first time the model is loaded in Power BI, section 2 is the list to compare against the cards: any card that differs is a measure or relationship to fix.

## 2. Every number on the page, and the page-8 figures the documents quote

| Area | Shown as | Value | Measure |
|---|---|---:|---|
| Header | Quality gates passed | 280 of 334 passed · 0 blocking failures · 52 advisory · 2 not checked | `[Gates Passed] / [Gates Run] / [Gates Not Checked], counted by pipeline/gate_tally.py` |
| Header | What the gate figures mean | an advisory flag is a check that does not gate (median listing age by board); a not-checked gate covers nothing in this run because the source was below the row floor the check needs | `gate_tally.note, one line under the card` |
| Header | RUN | 20 DEC 2026 | `[Last Run Date]` |
| KPI 1.1 | Current postings | 23,277 | `[Total Jobs]` |
| KPI 1.2 | Course items | 8,048 | `[Courses]` |
| KPI 1.3 | Role families | 14 | `[Role Families]` |
| KPI 1.4 | Skills mapped | 181 | `[Skills Tracked]` |
| KPI 1.5 | Unassigned postings | 9.7% | `[Unassigned Share]` |
| Map panel | postings placeable (numerator) | 20,738 | `[Placed Jobs]` |
| Map panel | postings placeable (denominator) | 23,277 | `[Market Jobs]` |
| Map caption | United States | 9,672 | `[Country Jobs] for US` |
| Map caption | Germany | 1,873 | `[Country Jobs] for DE` |
| Map caption | United Kingdom | 1,885 | `[Country Jobs] for GB` |
| Map caption | countries placed | 112 | `[Countries Placed]` |
| Map strip | ONE COUNTRY | 20,738 | `[Placed Jobs]` |
| Map strip | ONE COUNTRY share | 89.1% | `[Placed Share]` |
| Map strip | SEVERAL COUNTRIES | 927 | `[Several Countries Jobs]` |
| Map strip | SEVERAL COUNTRIES share | 4.0% | `[Several Countries Jobs] / [Market Jobs]` |
| Map strip | NOT PLACEABLE | 1,612 | `[Not Placeable Jobs]` |
| Map strip | NOT PLACEABLE share | 6.9% | `[Not Placeable Jobs] / [Market Jobs]` |
| Top demanded skills | Generative AI: job mentions | 4,685 | `[Skill Job Count]` |
| Top demanded skills | Generative AI: course mentions | 103 | `[Skill Course Count]` |
| Top demanded skills | Generative AI: gap signal | High | `[Gap Signal]` |
| Top demanded skills | Recruiting: job mentions | 4,587 | `[Skill Job Count]` |
| Top demanded skills | Recruiting: course mentions | 0 | `[Skill Course Count]` |
| Top demanded skills | Recruiting: gap signal | No mentions | `[Gap Signal]` |
| Top demanded skills | Python: job mentions | 4,282 | `[Skill Job Count]` |
| Top demanded skills | Python: course mentions | 97 | `[Skill Course Count]` |
| Top demanded skills | Python: gap signal | High | `[Gap Signal]` |
| Top demanded skills | APIs: job mentions | 4,060 | `[Skill Job Count]` |
| Top demanded skills | APIs: course mentions | 81 | `[Skill Course Count]` |
| Top demanded skills | APIs: gap signal | High | `[Gap Signal]` |
| Top demanded skills | Supply Chain / Logistics: job mentions | 3,528 | `[Skill Job Count]` |
| Top demanded skills | Supply Chain / Logistics: course mentions | 175 | `[Skill Course Count]` |
| Top demanded skills | Supply Chain / Logistics: gap signal | Low | `[Gap Signal]` |
| Top demanded skills | CRM: job mentions | 3,525 | `[Skill Job Count]` |
| Top demanded skills | CRM: course mentions | 7 | `[Skill Course Count]` |
| Top demanded skills | CRM: gap signal | High | `[Gap Signal]` |
| Top demanded skills | SQL: job mentions | 3,483 | `[Skill Job Count]` |
| Top demanded skills | SQL: course mentions | 212 | `[Skill Course Count]` |
| Top demanded skills | SQL: gap signal | Low | `[Gap Signal]` |
| Insight | ranked skills with no course | 34 | `[Uncovered Skills]` |
| Insight | ranked skills | 174 | `[Skills Ranked]` |
| Insight | Recruiting postings | 4,587 | `[Skill Job Count] for the skill [Top Uncovered Skill]` |
| Insight | Recruiting share of postings | 19.7% | `[Demand Share]` |
| Insight | postings that fit no single country, share | 10.9% | `[Unplaced Jobs] / [Market Jobs]` |
| Insight | postings that fit no single country | 2,539 | `[Unplaced Jobs]` |
| Insight | postings with unrecognised location text | 601 | `[Unrecognised Location Jobs]` |
| Page 8 | United States share of placed postings | 46.6% | `[Country Jobs] for US / [Placed Jobs]` |
| Page 8 | Germany share of placed postings | 9.0% | `[Country Jobs] for DE / [Placed Jobs]` |
| Page 8 | United Kingdom share of placed postings | 9.1% | `[Country Jobs] for GB / [Placed Jobs]` |
| Page 8 | top five countries share of placed postings | 73.1% | `top five [Country Jobs] / [Placed Jobs]` |
| Page 8 | countries that appear only in postings naming several countries | 121 | `mart_country_reach: single_jobs 0 and listed_country_mentions above 0` |
| Page 8 | work mode stated | 53.9% | `1 - the unknown member of mart_job_mix[work_mode]` |
| Page 8 | employment type stated | 61.5% | `1 - the unknown member of mart_job_mix[employment_type_std]` |
| Job source mix | Greenhouse | 9,412 | `[Source Region Jobs] by source` |
| Job source mix | Himalayas | 5,589 | `[Source Region Jobs] by source` |
| Job source mix | Arbeitnow | 4,079 | `[Source Region Jobs] by source` |
| Job source mix | Ashby | 2,474 | `[Source Region Jobs] by source` |
| Job source mix | Jobicy | 1,526 | `[Source Region Jobs] by source` |
| Job source mix | Lever | 100 | `[Source Region Jobs] by source` |
| Job source mix | Remote OK | 85 | `[Source Region Jobs] by source` |
| Job source mix | Remotive | 12 | `[Source Region Jobs] by source` |
| Job source mix | Greenhouse share | 40.4% | `[Source Share of Jobs]` |
| Job source mix | top two sources share | 64.4% | `[Top Two Sources Share]` |
| Free course supply | Microsoft Learn | 4,679 | `[Courses] by catalog` |
| Free course supply | MIT Learn | 2,778 | `[Courses] by catalog` |
| Free course supply | MITx | 490 | `[Courses] by catalog` |
| Free course supply | freeCodeCamp | 101 | `[Courses] by catalog` |
| Free course supply | total items | 8,048 | `[Courses]` |
| Free course supply | collected catalogs | 4 | `[Catalogs Collected]` |
| Free course supply | Microsoft Learn share | 58.1% | `[Catalog Share]` |
| Free course supply | free share | 96.9% | `[Free Share]` |
| Higher course representation | Azure: jobs | 2,081 | `[Skill Job Count]` |
| Higher course representation | Azure: courses | 1,620 | `[Skill Course Count]` |
| Higher course representation | Windows / Active Directory: jobs | 353 | `[Skill Job Count]` |
| Higher course representation | Windows / Active Directory: courses | 390 | `[Skill Course Count]` |
| Higher course representation | Teaching: jobs | 464 | `[Skill Job Count]` |
| Higher course representation | Teaching: courses | 242 | `[Skill Course Count]` |
| Higher course representation | ranked skills with a bigger share of courses | 4 | `[Over-Represented Skills]` |
| Salary coverage | postings with annual USD pay | 2,290 | `[Salary Stated Jobs]` |
| Salary coverage | of postings (denominator) | 23,277 | `[Market Jobs]` |
| Salary coverage | reported share | 9.8% | `[Salary Coverage %]` |
| Salary coverage | not reported share | 90.2% | `[Salary Not Stated Share]` |

Lever covers one board from 10 Dec 2026. Spotify's Lever board stopped answering with postings (an empty list with HTTP 200, while SonarSource's board on the same system answered in the same run), so that employer left the curated list. Lever's count is one board's postings; the fall from two boards is the list getting smaller, not fewer jobs at the employers still covered.

84 figures, computed from the exports. Not checked against a rendered page.

Three values on the page are parameters, not measures: the minimum group size (10), the skill ranking threshold (30) and the gap signal bands (High above 15, Medium above 8). The blocked catalog list is text from the source register and has no numbers.

## 3. Cross-checks

| Check | Route A | Route B | Result |
|---|---:|---:|---|
| Total Jobs = Coverage Jobs (mart_country_coverage) | 23,277 | 23,277 | pass |
| Total Jobs = Source Region Jobs (mart_source_region) | 23,277 | 23,277 | pass |
| Placed Jobs = mart_country_summary jobs | 20,738 | 20,738 | pass |
| Total Jobs = denominator_jobs in mart_skill_gap | 23,277 | 23,277 | pass |
| Total Jobs = sum of family_jobs, one value per family (mart_family_skill_gap) | 23,277 | 23,277 | pass |
| skill job counts equal mart_skill_gap[jobs] (measure mirror vs column) | 222,758 | 222,758 | pass |
| skill course counts equal mart_skill_gap[courses] | 7,534 | 7,534 | pass |
| Courses = denominator_courses in mart_skill_gap | 8,048 | 8,048 | pass |
| Courses = distinct course_key in stg_course | 8,048 | 8,048 | pass |
| Gap Index equals mart_skill_gap[gap_index] to 2 decimals on every skill | 181 | 181 | pass |
| family_jobs = jobs_all_sources for every family row | 2,363 | 2,363 | pass |
| every published course-skill pair is in the stored set | 1 | 1 | pass |
| the pairs the export withholds are courses whose metadata is not published | 1 | 1 | pass |

## 4. Which days each table covers

Generated by `pipeline/history_coverage.py` from `data/history`, not typed: the documents job runs it with `--check`, which fails when this section and the stored days disagree.

The Date table starts on **2026-12-10**, the first day every one of the 17 tables it takes its start from has a row, so the slicer offers no date the model cannot answer.

These tables are in the model and hold days before the slicer's start, which no selection can reach: `mart_skill_gap` from 2026-12-02; `pipeline_run` from 2026-12-02; `skill_daily` from 2026-12-02; `mart_country_coverage` from 2026-12-03; `mart_job_mix` from 2026-12-03; `mart_source_family` from 2026-12-03; `mart_source_region` from 2026-12-03; `fact_family_path` from 2026-12-05; `gate_results` from 2026-12-05; `mart_country_reach` from 2026-12-05; `mart_country_summary` from 2026-12-05; `mart_family_summary` from 2026-12-05; `mart_source_country` from 2026-12-05; `fact_course_skill` from 2026-12-07; `mart_country_skill_gap` from 2026-12-07; `mart_family_skill_gap` from 2026-12-07; `mart_source_family_skill` from 2026-12-07.

These files are stored under `data/history` and are not tables in the model, so no page reads them at any date: `run_daily` from 2026-12-02; `board_volume` from 2026-12-10; `source_coverage` from 2026-12-12.

18 tables are related to `Date`; the 17 above are the ones whose first day decides where it starts. `pipeline_run` is related too, with its first stored day 2026-12-02, and cannot move the start because it does not begin later than those 17. It is in the table below, so nothing here looks missed.

| Table | First stored day | Last stored day | Days stored |
|---|---:|---:|---:|
| `mart_skill_gap` | 2026-12-02 | 2026-12-20 | 19 |
| `pipeline_run` | 2026-12-02 | 2026-12-20 | 19 |
| `run_daily` | 2026-12-02 | 2026-12-20 | 19 |
| `skill_daily` | 2026-12-02 | 2026-12-20 | 19 |
| `mart_country_coverage` | 2026-12-03 | 2026-12-20 | 18 |
| `mart_job_mix` | 2026-12-03 | 2026-12-20 | 18 |
| `mart_source_family` | 2026-12-03 | 2026-12-20 | 18 |
| `mart_source_region` | 2026-12-03 | 2026-12-20 | 18 |
| `fact_family_path` | 2026-12-05 | 2026-12-20 | 16 |
| `gate_results` | 2026-12-05 | 2026-12-20 | 16 |
| `mart_country_reach` | 2026-12-05 | 2026-12-20 | 16 |
| `mart_country_summary` | 2026-12-05 | 2026-12-20 | 16 |
| `mart_family_summary` | 2026-12-05 | 2026-12-20 | 16 |
| `mart_source_country` | 2026-12-05 | 2026-12-20 | 16 |
| `fact_course_skill` | 2026-12-07 | 2026-12-20 | 14 |
| `mart_country_skill_gap` | 2026-12-07 | 2026-12-20 | 14 |
| `mart_family_skill_gap` | 2026-12-07 | 2026-12-20 | 14 |
| `mart_source_family_skill` | 2026-12-07 | 2026-12-20 | 14 |
| `board_volume` | 2026-12-10 | 2026-12-20 | 11 |
| `course_day` | 2026-12-10 | 2026-12-19 | 10 |
| `source_coverage` | 2026-12-12 | 2026-12-20 | 9 |
