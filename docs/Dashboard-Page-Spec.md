# Dashboard page spec

> Eight pages. For each: the question, the visuals with the field or measure in each well, and three insights with numbers from the {run_label_long} run.
>
> **A date filter answers for that day.** Every table the pages read keeps every stored day, and each is related to `Date[Date]`. Put `Date[Date]` on a slicer and pick an earlier day: the cards, bars and tables return that day's rows. With no date selected the pages show the newest stored run, never the sum of every stored day, because every measure that reads a history table is pinned to `[Run Date]`. `Date` carries `Week` and `Week Start` for a weekly axis. Days before the current schema was in force are not stored, so a date with no run returns blank rather than a guess.

**A range answers differently, and the page says so.** With more than one day selected, a count of postings adds the stored days, so a posting that appears on several days is counted once per day: it is posting-days, not distinct postings, and the visual's caption says so. A catalogue figure has no value across several days, because the catalogue is stored once per run and not by day: `[Courses]`, `[Supply Share]`, `[Gap Index]` and anything reading them stay blank on a range with a note saying why, rather than showing zero. `pipeline/site/page_reads.py` prints the same distinction when it reads a page over a range.

## Page 1: Overview

**Question:** How big are the job sample and the course catalogue, and what are their limits?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Postings | Card | `[Total Jobs]` |
| 2 | Courses | Card | `[Courses]` |
| 3 | Skills tracked | Card | `[Skills Tracked]` |
| 4 | Role families | Card | `[Role Families]` |
| 5 | Skills no course teaches | Card | `[Uncovered Skills]` |
| 6 | Postings by source | Bar | `dim_source[source_name]` x `[Total Jobs]` |
| 7 | Courses by provider | Bar | `stg_course[provider]` x `[Courses]` |
| 8 | Region of each source | 100% stacked bar | `mart_source_region[source]` x `[Source Region Share]`, legend `region_group` |
| 9 | Limits | Text box | Four limits from the cards |

**Insights**

1. The sample is {postings} current postings against {courses} courses; {skills_30plus} of the {skills_tracked} tracked skills have 30 or more postings.
2. {cert_count} items carry a certificate of completion ({cert_pct}% of the catalogue); the rest state none or do not say.
3. The postings are not one market: Arbeitnow's {arbeitnow_europe} postings are all in Europe, while Greenhouse's {greenhouse_north_america} North American postings are its largest block and {greenhouse_other} of its postings are other or mixed.

## Page 2: Roles

**Question:** Which role families hold the postings, and does one board see the same market as the whole feed?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Postings per family | Bar | `mart_family_summary[role_family]` x `[Family Jobs]` |
| 2 | One board, two pictures | Dumbbell | `role_family` x `[Family Share of Feed]` and `[Family Share of Himalayas Feed]` |
| 3 | Family mix by source | 100% stacked bar | `mart_source_family[source]` x `[Source Family Share]`, legend `role_family` |
| 4 | Top skills of the family | Table | `mart_family_skill_gap[skill]`, `jobs`, `demand_share` |
| 5 | Share gap | Table | `[Family Share Gap]`, `[Targeted Inflation %]`, `[Family Rank]` |
| 6 | Largest family | Card | `[Largest Family]` |

**Insights**

1. Sales and business development holds {sales_share}% of the unfiltered feed ({sales_jobs} postings) and software development {software_share}% ({software_jobs}).
2. Hardware, research and engineering is {hardware_feed_share}% of the feed ({hardware_feed_jobs}) but only {hardware_himalayas_jobs} postings on Himalayas: the two pictures disagree.
3. {unclassified_share}% of the feed ({unclassified_jobs} postings) fits no family, so the unclassified group is shown, not hidden.

## Page 3: Skills & Pay

**Question:** Which skills do postings ask for, and what does stated pay look like?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Most asked skill | Card | `[Top Skill]` |
| 2 | Soft skill share | Card | `[Soft Skill Share]` |
| 3 | Skills ranked | Card | `[Skills Ranked]` |
| 4 | Pay coverage | Card | `[Salary Coverage %]`, note `[Salary Stated Jobs]` |
| 5 | Senior against entry | Card | `[Senior to Entry]` |
| 6 | Demand against supply | Bullet | `dim_skill[skill]` x `[Demand Share]`, `[Supply Share]` |
| 7 | Family by skill family | Matrix | `mart_family_skill_gap[role_family]` x `dim_skill[family]`, `[Family Demand Share]` |
| 8 | Pay by family | Range bar | `role_family` x `[Salary Mid USD]` |
| 9 | Pay by seniority | Column | `stg_job[seniority]` x `[Salary Mid USD]` |

**Insights**

1. With soft skills hidden - the page's default filter - the card's `[Top Skill]` is {top_skill_name} ({top_skill_jobs} postings, {top_skill_share}%), then Generative AI ({genai_jobs}, {genai_share}%) and Python ({python_jobs} postings, {python_share}%); SQL is at {sql_share}% ({sql_jobs}). Recruiting is a role-family skill (family `hr`) rather than a soft one, so hiding soft skills does not remove it: the card reads what the measure returns, not a technical-only list the model does not have.
2. Soft skills are {soft_mention_pct}% of all skill mentions, which is why the page hides them by default.
3. Only {page1_salary} postings state usable annual USD pay ({page1_salary_pct}% of the sample), so pay is a sample of a sample.

## Page 4: Courses

**Question:** What does the catalogue actually teach?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Catalogue items | Card | `[Courses]` |
| 2 | Free | Card | `[Free Share]` |
| 3 | Median length | Card | `[Median Hours]`, note `[Hours Known %]` |
| 4 | Teaching a tracked skill | Card | `[Courses Teaching a Skill]` |
| 5 | With certificate | Card | `[Certificate Share]` |
| 6 | Links by skill family | Bar | `dim_skill[family]` x `[Course-Skill Links]` |
| 7 | Level | Column | `stg_course[level]` x `[Courses]` |
| 8 | Length band | Column | length band of `duration_hours` x `[Courses]` |
| 9 | Taught by nothing | Table | `mart_skill_gap[skill]`, `jobs`, `courses` where courses = 0 |
| 10 | Course links | Table | `title`, `provider`, `level`, `duration_hours`, `source_url` |

**Insights**

1. Length is counted only where the source states it: no length is inferred, and the panel counts the items that state none apart from those that do.
2. Only {cert_count} items ({cert_pct}%) end in a certificate of completion; every other item either states none or does not say.
3. Levels are the source's own words, normalised to one scale, never translated into a difficulty the source did not state.

## Page 5: Gap

**Question:** Where does demand outrun supply?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Skills with no course | Card | `[Uncovered Skills]` |
| 2 | High demand, low supply | Card | `[High Demand Low Supply]` |
| 3 | Thin coverage | Card | `[Thin Coverage Skills]`, note `[Thin Coverage %]` |
| 4 | Over-supplied | Card | `[Oversupplied Skills]` |
| 5 | Supply against demand | Scatter | x `[Supply Share]`, y `[Demand Share]`, size `[Skill Job Count]`, colour `[Gap Quadrant]` |
| 6 | Ranked gap | Bar | `dim_skill[skill]` x `[Gap Index]`, top 12 |
| 7 | Uncovered skills | Table | `skill`, `jobs`, `courses` |
| 8 | Thin by family | Bar | `mart_family_skill_gap[role_family]` x thin rows |

**Insights**

1. {uncovered_skills} skills with 30 or more postings have no course in the catalogue; the largest is {largest_uncovered_skill} with {largest_uncovered_jobs} postings ({largest_uncovered_share}%).
2. AWS appears in {aws_jobs} postings ({aws_share}%) and {aws_courses} course{aws_courses_plural}: a gap index of {aws_gap}, against {sql_gap} for SQL, which has {sql_courses} courses.
3. {thin_pairs} of the {family_skill_pairs} family and skill pairs are thinly covered; {thin_family_name} has the most, {thin_family_pairs}.

## Page 6: Coverage paths per role family


The path does not close the gap: it covers {path_covered_total} of the {path_required_total} required skills, and the other {path_uncovered_total} have no course in the publishable pool at all. The pool is the courses whose licence allows their per-course rows to be published, which today is the two MIT sources only, so no arrangement of those courses teaches those skills. A reader must not have to count the gap out of the table to find it.
**What this is:** a coverage path under a restricted publishable-course pool. It is not a recommended curriculum. The order is greedy marginal gain (each step adds the most required skills not yet covered), not a prerequisite order. Effort is not totalled: duration is available for none of the courses in the path, so a reliable total cannot be calculated, and step count is not a proxy for effort. The pool is restricted by licence: a course appears only when its provider's terms allow its per-course rows to be published. A one-skill step is a core requirement: every required skill is in its family's top 12 by demand share, at 8% or more of the family's postings.

**Question:** For one family, how much of its required skills can the publishable courses cover, and in what order does greedy marginal gain take them?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Families with a path | Card | `[Families With a Path]` |
| 2 | Average coverage | Card | `[Average Coverage]` |
| 3 | Best and worst | Cards | `MAX` and `MIN` of `[Path Coverage %]` |
| 4 | Longest path | Card | `[Path Hours]` |
| 5 | Coverage by family | Bar | `fact_family_path[role_family]` x `[Path Coverage %]` |
| 6 | The path | Table | `step`, `title`, `provider`, `hours`, `new_skills`, `covered_after`, `source_url` |
| 7 | Where it stops | Table | `role_family` and the required skills with no course |

**Insights**

The per-family coverage and step counts are in the run manifest (`path_by_family`), not in this text.

## Page 7: Trends

**Question:** How does the picture move, and can the numbers be trusted?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Gates | Card | `[Gate Pass Rate]`, note `[Gates Passed]` of `[Gates Run]` |
| 2 | Sources reporting | Card | `[Sources Reporting]` |
| 3 | Sources in error | Card | `[Sources In Error]` |
| 4 | Raw to clean | Card | `[Raw to Clean]` |
| 5 | Runs recorded | Card | `[Runs Recorded]` |
| 6 | Freshness | Card | `[Freshness Flag]` |
| 7 | Family share by week | Line | `Date[Week]` x `[Demand Share]`, legend `role_family` |
| 8 | Posting dates per source | Table | `source_name`, `MIN(posted_at)`, `MAX(posted_at)`, `[Total Jobs]` |
| 9 | Rows kept per source | Column | `pipeline_run[source]` x `[Records Clean]` |
| 10 | Gates this run | Donut | `gate_results[passed]` x `[Gates Run]` |

**Insights**

1. {gates_passed} of {gates_run} quality gates passed in the {run_label_day} run.
2. {sources_reported} sources reported ({sources_phrase}); {clean_rows} of {raw_rows} raw rows ({clean_pct}%) survived cleaning.
3. The history holds {dates_count} run dates ({span_from} to {span_to}), so the trend lines show a shape forming, not a trend.

## Page 8: Countries

**Question:** Where are the postings, and does the gap look the same in each country?

| # | Visual | Type | Fields |
|---|---|---|---|
| 1 | Placed | Card | `[Placed Jobs]`, note `[Placed Share]` |
| 2 | Not placed | Card | `[Unplaced Jobs]`, note `[Unplaced Share]` |
| 3 | Countries | Card | `[Countries Placed]`, note `[Countries Ranked]` |
| 4 | Top country | Card | `[Top Country]`, `[Top Country Share]` |
| 5 | Postings by country | Filled map and bar | `mart_country_summary[country]` x `[Country Jobs]` |
| 6 | Named or from a place | 100% bar | `[Named Country Jobs]`, `[Place Country Jobs]` by country |
| 7 | Why not placed | Bar | `mart_country_coverage[unresolved_reason]` x `[Unplaced Jobs]` |
| 8 | Placed against listed | Clustered bar | `mart_country_reach[country]` x `[Single Country Jobs]`, `[Listed Country Mentions]` |
| 9 | Country gap | Matrix | `mart_country_skill_gap[skill]` x `country`, `[Country Gap Index]` |
| 10 | Top gap skill | Table | `country`, `[Country Top Gap Skill]`, `[Country Skill Demand]` |
| 11 | Job mix | Donut and bar | `mart_job_mix[work_mode]`, `[employment_type_std]`, stated only |
| 12 | Source region and family | 100% bars | `mart_source_region`, `mart_source_family` |

**Insights**

1. {placed} of {postings} postings ({placed_pct}%) are placed in one country; {unplaced} ({unplaced_pct}%) are not, mostly a location naming several countries ({reason_multiple_countries}), text no country could be read from ({reason_unrecognised}) and region-only phrases ({reason_region_only}).
2. The United States holds {us_share}% of placed postings, Germany {de_share}%, the United Kingdom {gb_share}%; the top five hold {top5_share}%.
3. {countries_only_multi} countries appear only inside postings that list several countries; work mode is stated for {work_mode_stated}% of postings and employment type for {employment_stated}%.

## Open guesses

- The salary midpoints on page 3 are typed into `pipeline/docs/build_powerbi.py` and are not recomputed from the marts: the pay panels are the one place in the report where a figure is not derived.
- Page 5 and page 8 gap figures use global course supply.
