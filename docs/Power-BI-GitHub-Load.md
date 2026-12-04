# Load page 1 data straight from GitHub

Repo: https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs
Branch `main`, folder `data/exports` (https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/tree/main/data/exports). Public repo: no token, nothing saved on your machine.

## Route and why

Power BI reads each CSV from `raw.githubusercontent.com` with the Web connector, anonymous. One function (`fnGet`) holds the URL and the CSV parsing, and eleven short queries call it. The file `powerbi-github-load.txt` has all twelve blocks.

I did not use Get data > GitHub. It reads repository statistics (issues, commits), not file contents, and the sample connector on Microsoft's site is an OAuth tutorial, not a built-in file reader. I did not use the contents API either: it is unauthenticated, limited to 60 requests per hour, and the file URLs it returns are built at run time, which Power BI refuses to refresh in the service. The raw URLs have no limit that matters here and refresh cleanly.

Power BI cannot create several queries from one paste, so this takes twelve pastes of a few lines each, not eleven full manual loads.

## Steps

**1.** Open Power BI Desktop, blank report. Open `powerbi-github-load.txt` in Notepad.

**2.** Home > **Get data** > **Blank query** (under Other in the legacy dialog; search "Blank" in the new one). The Power Query Editor opens.

**3.** In the editor: **View** > **Advanced Editor**. Select all, delete, paste BLOCK 0 (the `fnGet` function), select **Done**. In Query Settings (right side) set the name to `fnGet`.

**4.** A yellow bar may say credentials are needed. Select **Edit Credentials**, choose **Anonymous**, keep the level at `https://raw.githubusercontent.com/`, **Connect**. This is needed once.

**5.** Home > New Source > Blank Query (in the editor), Advanced Editor, paste BLOCK 1 (`dim_source`), Done, rename to `dim_source`. Repeat for blocks 2 to 11, using the name in each block's header. The names must match exactly: `dim_source`, `dim_country`, `dim_skill`, `stg_course`, `mart_country_summary`, `mart_country_coverage`, `mart_skill_gap`, `mart_family_summary`, `mart_source_region`, `gate_results`, `pipeline_run`.

**6.** Each block already sets the column types (keys such as `country_iso2`, `skill_id` and `source` stay Text, so Namibia, NA, is not read as empty). Nothing else to set.

**7.** Right-click `fnGet` in the Queries pane and make sure **Enable load** is off. Home > **Close & Apply**. stg_course is the slow one (about 6 MB).

**8.** Check row counts in Data view: `dim_source` 12, `dim_country` 235, `dim_skill` 181, `stg_course` 8,007, `mart_country_summary` 92, `mart_country_coverage` 42, `mart_skill_gap` 181, `mart_family_summary` 15, `mart_source_region` 26, `gate_results` 80, `pipeline_run` 12.

**9.** Create the `Measures` table (Home > Enter data, name it `Measures`), then the relationships in Model view, Home > Manage relationships > New:

| From (one side) | To (many side) | Cardinality | Cross filter |
|---|---|---|---|
| `dim_country[country_iso2]` | `mart_country_summary[country_iso2]` | One to many | Single |
| `dim_source[source]` | `stg_course[source]` | One to many | Single |
| `dim_source[source]` | `mart_source_region[source]` | One to many | Single |
| `dim_source[source]` | `mart_country_coverage[source]` | One to many | Single |

Delete any other relationship Power BI created automatically. Do not relate the other tables.

**10.** DAX query view: paste `page1-measures.dax`, Run, check the values, Update model with changes. The build steps are in `Page1-Build-Steps.md`.

To refresh later: Home > Refresh. The data tracks `main`; the files were last committed from the 4 Dec 2026 run.

## Fallback: one Web query per file

Get data > **Web** > Basic, paste one URL, OK, Anonymous, Connect, Transform Data, rename to the file name. Eleven times. Base `https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/data/exports/` plus:

`dim_source.csv`, `dim_country.csv`, `dim_skill.csv`, `stg_course.csv`, `mart_country_summary.csv`, `mart_country_coverage.csv`, `mart_skill_gap.csv`, `mart_family_summary.csv`, `mart_source_region.csv`, `gate_results.csv`, `pipeline_run.csv`

Then set the types as in `Power-BI-Load-Guide.md` step 6.

## What I verified and what I did not

Verified from my machine: the contents API answers without a token and lists 19 files (60 requests per hour, anonymous); all eleven raw URLs download, match the committed files byte for byte, and parse as CSV with the expected row counts and headers (including the multi-line quoted text in `stg_course`); every typed column in the blocks holds only values of that type. Verified from Microsoft Learn: Text/CSV and Web connector behaviour, anonymous authentication level, View > Advanced Editor. Verified from sources: Power BI cannot paste several text queries at once (Stack Overflow, Chris Webb's blog).

Not verified: the M code has not been run in Power BI Desktop (no Power Query engine here). The exact wording "Blank query" in Desktop, "Enable load" and Manage relationships come from memory. If a block shows an error, send me the message text.
