# Load the data into Power BI Desktop

First load for page 1 (Overview). About 20 minutes.

**Route:** the published CSV exports, not the SQL Server warehouse. The warehouse is rebuilt inside every pipeline run and does not stay up as a server, so there is no server or database name to connect to (README: "the SQL Server warehouse lives only inside the run"). The exports are the same tables the page reads, already aggregated. The zip `powerbi-page1-data.zip` holds the 11 files page 1 needs, a `LOAD-ORDER.txt` and `page1-measures.dax`.

**What this load gives you.** All page 1 visuals except the two that read job-level data: `[Jobs]` on page 1 is rebuilt from `mart_source_region`, so it still shows 21,626. `stg_job` and `fact_job_skill` are not published; later pages need a local pipeline run.

## Steps

**1.** Unzip `powerbi-page1-data.zip` to a folder you keep, for example `C:\SkillsGap\powerbi-page1-data`. Power BI stores the path, so do not move it later.

**2.** Open Power BI Desktop, start a blank report. Home > **Get data**. The dialog is either the new Power Query Get data experience (a left pane with Home, New sources, Recent, OneLake catalog) or the legacy dialog (categories All, File, Database, and so on). Both list the same connectors.

**3.** Choose **Text/CSV**. In the legacy dialog it is under File; in the new one, search for it. Select **Connect** (legacy). A file browser opens.

**4.** Pick `dim_source.csv` and select **Open**. The Navigator shows a preview with three dropdowns: File Origin, Delimiter, Data Type Detection. Keep File Origin as 65001: Unicode (UTF-8) and Delimiter as Comma. Set Data Type Detection to **Based on entire dataset** (the files are small; the 200-row default can misread a column). Select **Transform Data**, not Load, so you can check types (step 6).

**5.** Repeat steps 2 to 4 for each file in the order in `LOAD-ORDER.txt`. In Power Query Editor (Home > New Source > Text/CSV) you can add the next file without closing it. The query is named after the file; check the name in the Query Settings pane on the right (Properties > Name) and drop `.csv` if it is there. Query names must be exactly `dim_source`, `dim_country`, `dim_skill`, `stg_course`, `mart_country_summary`, `mart_country_coverage`, `mart_skill_gap`, `mart_family_summary`, `mart_source_region`, `gate_results`, `pipeline_run`.

**6.** Set data types in Power Query Editor, click the column header icon and choose the type:

| Table | Column | Type |
|---|---|---|
| `dim_country`, `mart_country_summary` | `country_iso2` | Text. The code for Namibia is NA; check it is still NA in the preview, not null |
| `dim_source`, `mart_source_region`, `mart_country_coverage`, `stg_course` | `source` | Text |
| `dim_skill` | `skill_id` | Text (a key, not a number) |
| `dim_skill` | `is_soft_skill` | Whole number |
| `stg_course` | `is_free` | Whole number |
| `gate_results` | `passed` | Whole number |
| `mart_skill_gap` | `jobs`, `courses`, `denominator_jobs`, `denominator_courses` | Whole number |
| `mart_skill_gap` | `demand_share`, `supply_share`, `gap_index` | Decimal number |
| `mart_family_summary` | `jobs_all_sources`, `jobs_unfiltered_feed`, `usd_salary_jobs` | Whole number |
| `mart_country_summary` | `jobs`, `named_jobs`, `place_jobs` | Whole number |
| `mart_country_coverage`, `mart_source_region` | `jobs` | Whole number |
| `pipeline_run` | `run_date` | Date |
| `dim_source` | `source_url` | Text (set its data category to Web URL later) |

Check each file's columns against the header row. If a column is missing from this list, leave the type Power Query chose.

**7.** Home > **Close & Apply**. Power BI loads all 11 queries. Open **Data view** (the table icon at the left edge) and compare the row counts in the status bar with the table: `dim_source` 12, `dim_country` 235, `dim_skill` 181, `stg_course` 8,007, `mart_country_summary` 92, `mart_country_coverage` 42, `mart_skill_gap` 181, `mart_family_summary` 15, `mart_source_region` 26, `gate_results` 80, `pipeline_run` 12.

**8.** Create the empty `Measures` table: Home > **Enter data**, rename the column to `x`, name the table `Measures`, Load. All measures go there.

**9.** Open **Model view** (the third icon at the left edge). Power BI may have auto-created relationships. Open Home > **Manage relationships**, delete every relationship that is not in the list below, then add these with **New relationship**:

| From (one side) | To (many side) | Cardinality | Cross filter direction |
|---|---|---|---|
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many (1:*) | Single |
| `dim_source[source]` | `stg_course[source]` | One to many (1:*) | Single |
| `dim_source[source]` | `mart_source_region[source]` | One to many (1:*) | Single |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many (1:*) | Single |

Make sure all four read Active. Do not relate `mart_skill_gap`, `mart_family_summary`, `gate_results` or `pipeline_run` to anything: they are already aggregated and relating them doubles the numbers. Later pages add `dim_country` to `mart_country_skill_gap` and `mart_country_reach`, and the job tables relate to `dim_source` and `dim_country`; not needed now.

**10.** Add the measures: **DAX query view** (the fourth icon at the left edge). Open `page1-measures.dax`, paste it, select **Run**. The result row must show 21,626, 8,007, 11.2% unassigned, 173 ranked skills, 34 with no course, 3 over-represented, 18,786, 679, 2,161, 878, 44.7%, "Quality gates passed (80/80)". Then select **Update model with changes** to keep the measures. Then create the `Blocked Catalogs`, `Top N` and `Metric` tables from section 1 of `Page1-Build-Steps.md`.

**11.** Build the page with `Page1-Build-Steps.md`.

## If a step fails

- **A country is missing from the map and Namibia has no data:** `country_iso2` was loaded as a type that read NA as empty. Set it to Text in Power Query and refresh.
- **Numbers repeat or are too big:** a relationship you did not create is active in Model view. Delete it.
- **DAX query errors on a table or column name:** the query name differs from the file name. Rename it in Power Query.

## Not checked

The Power BI wording above comes from Microsoft's pages for the Text/CSV connector (learn.microsoft.com/en-us/power-query/connectors/text-csv) and Get data (learn.microsoft.com/en-us/power-bi/connect-data/desktop-data-sources). Button names for Manage relationships, Enter data and the DAX query view follow the current ribbon from memory; a different Desktop version may word them slightly differently. The DAX has not been run in Power BI.

## Why not the other routes

- **Folder connector** (Get data > Folder, then Combine): it stacks files that share one layout into a single table. These files have different columns, so it would merge them into nonsense.
- **SQL Server connector** (Get data > SQL Server database, server, database, Import): only useful if the warehouse is kept running somewhere you can reach. It is not today.
