# Slicer map: which slicer reaches which numbers

Checked against the 23 relationships in `pipeline/model_rels.py` and the 4 Dec 2026 exports. The DAX has not been executed (no Power BI engine here), so "reaches" means the relationship and the measure are in place and the data checks pass.

## Fixed

| Slicer | Reaches | How | Evidence |
|---|---|---|---|
| Role family | Total Jobs, family summary, source mix | Total Jobs reads `mart_source_family` (source x family), filtered by `dim_role_family` | Per family it equals `mart_family_summary[jobs_all_sources]` in 15 of 15 families, 21,626 in total |
| Role family | Skill-level numbers | Skill Job Count reads `mart_family_skill_gap`, which carries role_family and skill_id | Summed over all families it equals `mart_skill_gap[jobs]` for 181 of 181 skills, so the unfiltered figure does not change |
| Role family | Skill demand share and gap index | Demand Share divides by Total Jobs, so it is the family demand share when a family is selected | Matches the mart's own family gap_index by construction (same demand and supply formula) |
| Job source | Total Jobs, source mix, region, coverage | `dim_source` filters `mart_source_family`, `mart_source_region`, `mart_country_coverage` | All three sum to 21,626 |
| Country, region group | Country totals, reach, country skill numbers | `dim_region` to `dim_country` to the country marts | Country skill numbers cover the 30 countries with 30 or more placed postings (175,397 skill mentions) |

## Not filterable, with the reason (the visual goes blank and Scope Note says why, it never stays silently unchanged)

| Slicer | Visual | Why |
|---|---|---|
| Job source | Skill counts, demand share, gap index | No source x skill table is published. Needs `fact_job_skill`, which is unpublished (posting-level). Fix: add `mart_source_family_skill` (source, role_family, skill_id, jobs) to notebook 05 and re-run. It is a plain group by, but I cannot run the warehouse here, so I did not write unverified SQL into the pipeline. |
| Job source | Country numbers | No source x country table. Same fix: `mart_source_country` (source, country_iso2, jobs) from `v_job_current`. The published `mart_country_coverage` has source but no country. |
| Role family | Country numbers | No family x country table. A family x country x skill table would be large and thin (many cells under 30 postings). Not planned. |
| Role family and country together | Skill numbers | Same: blank, with Scope Note. |
| Role family | Salary, feed counts by source | `usd_salary_jobs` and the feed counts exist per family only, not per source. |
| Role family | Course counts, supply share | A course belongs to a skill, not to a family. Supply is market-wide by design (the same 8,007 courses in the denominator). |
| Employment type, work mode | Everything except `mart_job_mix` | Only that mart carries them (source_kind x type x mode). The posting-level table is unpublished. |
| Job source | Course measures | **Defect, open.** `dim_source` holds job and course sources. Selecting a job source filters `stg_course` to zero rows, so course counts drop to 0 and the gap index jumps to its floor. Selecting a course catalog does the same to the job side. Fix needs your decision: split off a `dim_catalog` (4 course sources) for `stg_course`, and keep `dim_source` for jobs, pipeline_run and gate_results. Until then the source slicer must offer job sources only on job pages, and catalogs only on the course page. |

## Notes
* Skill 7 (Julia) is in `dim_skill` and `mart_skill_gap` with jobs = 0 and 2 courses. The family and country marts are built from postings that name a skill, so a skill with no postings has no rows there. That is correct. It is also why the 1:* relationships show 180 of 181 skills used.
* Country code `NA` (Namibia) is a real code in `dim_country`. It is text in the exports and in the private Sheet (read back: one row, "NA"). Pandas reads "NA" as null by default, so the country reads in `pipeline/build_powerbi.py` now pass `keep_default_na=False`. In Power Query keep the column as Text and do not use a null-replacement step. It has no placed postings in this run, so no number is affected.
