# Slicer map: which slicer reaches which numbers

Checked against the {model_relationships_total} relationships (and the Date table's {model_date_relationships}) in `pipeline/warehouse/model_rels.py` and the {run_label_short} exports. The DAX has not been executed (no Power BI engine here), so "reaches" means the relationship and the measure are in place and the data checks pass.

## Fixed

| Slicer | Reaches | How | Evidence |
|---|---|---|---|
| Role family | Total Jobs, family summary, source mix | Total Jobs reads `mart_source_family` (source x family), filtered by `dim_role_family` | Per family it equals `mart_family_summary[jobs_all_sources]` in all {families_rows} family rows ({families_named} named plus the unclassified bucket), {postings} in total |
| Role family | Skill-level numbers | Skill Job Count reads `mart_family_skill_gap`, which carries role_family and skill_id | Summed over all families it equals `mart_skill_gap[jobs]` for 181 of 181 skills, so the unfiltered figure does not change |
| Role family | Skill demand share and gap index | Demand Share divides by Total Jobs, so it is the family demand share when a family is selected | Matches the mart's own family gap_index by construction (same demand and supply formula) |
| Job source | Total Jobs, source mix, region, coverage | `dim_source` filters `mart_source_family`, `mart_source_region`, `mart_country_coverage` | All three sum to {postings} |
| Country, region group | Country totals, reach, country skill numbers | `dim_country_region` to `dim_country` to the country marts | Country skill numbers cover the countries with 30 or more placed postings |

## History (skill_daily, the only table kept across runs)

| Slicer | Reaches | How | Evidence |
|---|---|---|---|
| Skill | `skill_daily` (the trend by run date) | `dim_skill[skill_id]` to `skill_daily[skill_id]` | 724 rows = 4 run dates x 181 skills; skill_id and skill name agree with `dim_skill` on every row (guard, group "Daily history") |
| Date | `skill_daily` | calculated `Date[Date]` to `skill_daily[run_date]` | not run in Power BI; the guard checks that every run_date is a real date and that no day is missing in the range |

Trend measures use only days whose `run_quality` is `full` (every job source pulled ok): a day with a failed source has a different job denominator, so its shares are not comparable. `Runs Recorded` counts the full days, `Runs Not Comparable` the rest, and `Skill Share Change` is blank unless both the day and the day before are full. Today the four run dates are all `unknown` (they predate the flag), so the trend measures are blank until a full day is recorded. `skill_daily` is the only table that keeps more than the latest run. Every other table in the model holds the latest run only. No other slicer reaches it (declared in `reference/model_contract.json`).

## Not filterable, with the reason (the visual goes blank and Scope Note says why, it never stays silently unchanged)

| Slicer | Visual | Why |
|---|---|---|
| Job source | Skill counts, demand share, gap index | `mart_source_family_skill` (source x family x skill, one row per pair per source in the {run_label_short} export, {source_family_skill_sources} job sources) is kept as history like the other drill tables: one block of rows per run date, related to the Date table on `run_date`, so a date filter returns that day. Summed over source it equals `mart_family_skill_gap[jobs]` for every one of the {family_skill_pairs} family and skill pairs. `Source Skill Signature Jobs` reads it, so the source slicer now moves the skill number. |
| Job source | Country numbers | The table now exists: `mart_source_country` (source x country, {source_country_rows} rows in the {run_label_short} export, {source_country_sources} job sources, {source_country_countries} countries). Its jobs sum to {source_country_jobs}, the same as `mart_country_summary[jobs]`. The relationships from `dim_source` and `dim_country` are in the model, but no measure reads the table yet, so the source slicer still changes nothing on the country visuals. |
| Role family | Country numbers | No family x country table. A family x country x skill table would be large and thin (many cells under 30 postings). Not planned. |
| Role family and country together | Skill numbers | Same: blank, with Scope Note. |
| Role family | Salary, feed counts by source | `usd_salary_jobs` and the feed counts exist per family only, not per source. |
| Role family | Course counts, supply share | A course belongs to a skill, not to a family. Supply is market-wide by design (the same {courses} courses in the denominator). |
| Employment type, work mode | Everything except `mart_job_mix` | Only that mart carries them (source_kind x type x mode). The posting-level table is unpublished. |
| Job source | Course measures | **Fixed.** `stg_course[source]` now relates to `dim_catalog` (the 4 course sources, `sql/marts/35_dim_catalog.sql`), so a job source never filters courses and a catalog never filters jobs. `dim_source` stays for the job marts, `pipeline_run` and `gate_results`. Use `dim_source` as the job source slicer and `dim_catalog` as the catalog slicer. |

## Notes
* Skill 7 (Julia) is in `dim_skill` and `mart_skill_gap` with jobs = 0 and 2 courses. The family and country marts are built from postings that name a skill, so a skill with no postings has no rows there. That is correct. It is also why the 1:* relationships show 180 of 181 skills used.
* Country code `NA` (Namibia) is a real code in `dim_country`. It is text in the exports and in the private Sheet (read back: one row, "NA"). Pandas reads "NA" as null by default, so the country reads in `pipeline/docs/build_powerbi.py` now pass `keep_default_na=False`. In Power Query keep the column as Text and do not use a null-replacement step. It has no placed postings in this run, so no number is affected.

## Region, run log and one-to-one tables
* **Region is two dimensions.** `dim_country_region` (3 values) filters `dim_country` only. `dim_source_region` (5 values, including Worldwide and Europe + North America) filters `mart_source_region` only. Picking Worldwide no longer touches any country page.
* **pipeline_run has no relationship.** It is a run log with its own `source` column. A slicer on it cannot filter `dim_source`.
* **No relationship is one-to-one.** mart_skill_gap, mart_family_summary, mart_country_summary and mart_country_reach are unique per key but are declared one-to-many, single direction, so Power BI never filters both ways. Open question: I could not run Power BI here to confirm it accepts one-to-many when the many side is unique. If it forces one-to-one, the fallback is to drop those four relationships and filter the marts by their own key column.
* **Course list by skill.** See `Course Skill Matches` and `Courses In Skill Scope`; no bidirectional relationship is used.

## Second audit notes
* **Job mix is market-wide.** `mart_job_mix` is source kind x employment type x work mode. It has no source, country or family column, and a single source cannot be derived from source kind (remote_board and company_board each hold several sources), so those slicers cannot apply. `[Job Mix Scope]` shows a warning label when one is applied. Adding source needs `v_job_current`, so it waits for the warehouse run.
* **Unknown is explicit.** Employment type and work mode already have an explicit member (`unknown`, labelled "Not stated") in `dim_employment_type` and `dim_work_mode`, with no blanks: {employment_unknown}% and {work_mode_unknown}% are the shares of that member and the columns sum to 100%.
* **Posting-country mentions.** `listed_jobs` is renamed `listed_country_mentions`, and `mart_country_reach` keeps the two apart: only `single_jobs` sums to postings ({placed} of {postings}). The listed mentions sum to {listed_mentions}, which is not a posting count.
* **Gap index comparability, country threshold, catalog slicer vs mart columns:** see the measure library, section 3.4.
