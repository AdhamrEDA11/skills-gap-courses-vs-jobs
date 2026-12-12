# Source mapping

> Every field that enters the warehouse, where it comes from in the source response, the column it lands in, the rule applied to it, and what was dropped.

<!-- toc -->
**Contents**

- [1. How to read the mapping](#1-how-to-read-the-mapping)
- [2. Sources at a glance](#2-sources-at-a-glance)
- [3. Course catalogs](#3-course-catalogs)
- [4. Job sources](#4-job-sources)
- [5. Columns the warehouse adds, with no source field](#5-columns-the-warehouse-adds-with-no-source-field)
- [6. What was dropped, and why](#6-what-was-dropped-and-why)
- [7. What is not carried through](#7-what-is-not-carried-through)

<!-- /toc -->

## 1. How to read the mapping

Each source has one table. A row names the field in the source response, the column it becomes, and the rule applied. Three functions do most of the work and are named by the rule where they apply: `txt()` strips markup and collapses whitespace, `iso()` turns an epoch or a date string into an ISO timestamp, and `region()` maps a list of country or region names onto one of four groups. Identifiers are built as `source:source_id`, so a key is never ambiguous across sources.

| Term | Meaning in this document |
|---|---|
| Staging column | A column of `stg_job` or `stg_course`, defined in `sql/schema/11_staging.sql` |
| Warehouse column | A column of a view or a mart, defined in `sql/views/` or `sql/marts/` |
| Rule | The transformation between the two, as implemented in `notebooks/02_clean_load.ipynb` |
| Not carried | A field present in the response that the project does not use, with the reason |

## 2. Sources at a glance

| Source | Kind | Endpoint used | Key field |
|---|---|---|---|
| MIT Learn (OCW) | course | `api.learn.mit.edu/api/v1/learning_resources` | `id` |
| MITx Online | course | `api.mitxonline.mit.edu/api/v2/courses` | `id` |
| Microsoft Learn catalog | course | `learn.microsoft.com/api/catalog/` | `uid` |
| freeCodeCamp | course | raw curriculum files in the repository | superblock name |
| Himalayas | job | `himalayas.app/jobs/api` and `/api/search` | `guid` |
| Arbeitnow | job | `arbeitnow.com/api/job-board-api` | `slug` |
| Jobicy | job | `jobicy.com/api/v2/remote-jobs` | `id` |
| Remote OK | job | `remoteok.com/api` | `id` |
| Remotive | job | `remotive.com/api/remote-jobs` | `id` |
| Greenhouse boards | job | `boards-api.greenhouse.io/v1/boards/{employer}/jobs?content=true` | `id` |
| Lever boards | job | `api.lever.co/v0/postings/{employer}` | `id` |
| Ashby boards | job | `api.ashbyhq.com/posting-api/job-board/{employer}` | `id` |

Raw records are what the source returned, counted before cleaning. Rows loaded are what reached the staging table after the rules in this document. The difference is explained per source in section 4.

<!-- source-coverage -->
**What this run actually read, reconstructed.** This run did not record its own coverage, so the figures below were put together afterwards from the board's own API and the run's log, and the sources it says nothing about are marked unknown. The figures on every page come from these pulls, and they are not the whole market. **himalayas** was read at a fixed depth: 7,800 of the 122,682 postings it reported when we read it (6.4%). That source is a recency window on the board, not the board: a share of this sample is not a share of it.

| Source | Records read | Board reported | Coverage | Share |
|---|---|---|---|---|
| mit_ocw | 12,549 | &mdash; | unknown | &mdash; |
| greenhouse | 11,099 | &mdash; | unknown | &mdash; |
| himalayas | 7,800 | 122,682 | sampled | 6.4% |
| ms_learn | 4,668 | &mdash; | unknown | &mdash; |
| arbeitnow | 4,525 | &mdash; | unknown | &mdash; |
| ashby | 2,636 | &mdash; | unknown | &mdash; |
| jobicy | 1,650 | &mdash; | unknown | &mdash; |
| freecodecamp | 784 | &mdash; | unknown | &mdash; |
| mitx_online | 489 | &mdash; | unknown | &mdash; |
| lever | 108 | &mdash; | unknown | &mdash; |
| remoteok | 100 | &mdash; | unknown | &mdash; |
| remotive | 12 | &mdash; | unknown | &mdash; |

Coverage as the collector recorded it for the 2026-12-12 run: `full` is every page the endpoint offers, `sampled` a fixed depth of a board that reports a bigger total, `partial` a pull that stopped early, `unknown` no total stated and no proven end. The table is generated from `data/history/source_coverage.csv` at build time.
<!-- /source-coverage -->

## 3. Course catalogs

### MIT Learn (OCW)

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `id` | `course_key`, `source_id` | `mit_ocw:` plus the id |
| `title` | `title` | `txt()` |
| `description` | `description` | `txt()` |
| `offered_by.name` | `provider` | Copied |
| `runs[].level` | `level` | Distinct level names, joined with a comma |
| `runs[].year` | `year_taught` | Highest year across runs |
| `runs[].instructors` | `instructors` | First and last names, first 8, joined with a semicolon |
| `topics[].name` | `topics` | Joined with a semicolon |
| `certification_type.name` | `certificate` | Copied |
| `views` | `popularity` | Copied as reported |
| `last_modified` | `last_modified` | Copied |
| `url` or `learn_url` | `source_url` | First present |
| `resource_type`, `free` | none | A row is kept only when `resource_type` is `course` and `free` is true |
| `price_usd`, `is_free` | `price_usd`, `is_free` | 0.0 and 1, because only free rows are kept |

### MITx Online

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `id` | `course_key`, `source_id` | `mitx_online:` plus the id |
| `title` | `title` | `txt()` |
| `page.description` | `description` | `txt()` |
| `page.instructors[].name` | `instructors` | First 8, joined with a semicolon |
| `courseruns[].language` | `language` | The run marked as primary language |
| `courseruns[].start_date` | `year_taught` | Highest year across runs |
| `certificate_type` | `certificate` | Copied |
| `required_prerequisites` | `has_prerequisites` | 1 when true, else 0 |
| `topics[].name` | `topics` | Joined with a semicolon |
| `min_price`, `max_price` | `price_usd`, `is_free` | Price is `min_price`; a row is free when both prices are zero or absent |
| `page.page_url` | `source_url` | Falls back to `https://mitxonline.mit.edu/` |
| `max_weeks`, `min_weeks` | `duration_hours` | Not carried: the field is weeks, not hours, and converting it would be an estimate |

### Microsoft Learn catalog

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `uid` | `course_key`, `source_id` | `ms_learn:` plus the uid |
| `title` | `title` | `txt()` |
| `summary` | `description` | `txt()` |
| `levels[]` | `level` | Joined with a comma |
| `duration_in_minutes` | `duration_hours` | Divided by 60; `duration_in_hours` used when minutes are absent |
| `locale` | `language` | First locale |
| `roles[]`, `products[]`, `subjects[]` | `topics` | Concatenated and joined with a semicolon |
| `rating.average` | `rating` | Copied when the rating is an object |
| `popularity` | `popularity` | Copied |
| `last_modified` | `last_modified`, `year_taught` | Copied; the year is the first four characters |
| `url` | `source_url` | Copied |
| Response key (`modules`, `learningPaths`, `courses`, `certifications`) | `provider` | Becomes `Microsoft Learn (module)`, `(learning path)`, `(course)` or `(certification)` |

### freeCodeCamp

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| Superblock file name | `course_key`, `source_id`, `title` | The file name, with hyphens turned into spaces and title-cased for the title |
| `chapters[].modules[].dashedName` and `chapters[].dashedName` | `description` | Joined into one line of text, used for skill matching |
| Count of blocks | `topics` | Written as `<n> blocks` |
| Block names, module names | `description` | Already included in the description line |
| `language` | `language` | `en`, the only language in the structure files |
| `price_usd`, `is_free` | `price_usd`, `is_free` | 0.0 and 1 |
| `source_url` | `source_url` | `https://www.freecodecamp.org/learn/<superblock>/` |
| `duration_hours`, `level`, `certificate` | not carried | The structure files carry no duration, level or certificate |

## 4. Job sources

### Himalayas

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `guid` | `job_key`, `source_id` | `himalayas:` plus the guid |
| `title` | `title` | `txt()`; an empty title drops the row |
| `companyName` | `company` | Copied |
| `pubDate` | `posted_at` | `iso()` |
| `expiryDate` | `expires_at` | `iso()`; a past date sets `is_active` to 0 |
| `seniority[]` | `seniority` | Joined with a comma |
| `employmentType` | `employment_type` | Copied |
| `locationRestrictions[]` | `location`, `region_group` | Joined with a comma; `region()` decides the group |
| `minSalary`, `maxSalary` | `salary_min`, `salary_max` | Copied as stated, no conversion |
| `currency`, `salaryPeriod` | `currency`, `salary_period` | Copied |
| `parentCategories[]` | `category` | Joined with a comma; the first value drives the family rule |
| `categories[]` | `tags` | Joined with a semicolon; used for skill matching and tag-pattern family rules |
| `description` or `excerpt` | `description` | `txt()`, description preferred |
| `applicationLink` or `guid` | `source_url` | Application link preferred |

### Arbeitnow

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `slug` | `job_key`, `source_id` | `arbeitnow:` plus the slug |
| `title`, `company_name` | `title`, `company` | `txt()` on the title |
| `created_at` | `posted_at` | `iso()` |
| `job_types[]` | `employment_type` | Joined with a comma |
| `location` | `location` | Copied |
| `region_group` | `region_group` | Set to `Europe`: the board is European |
| `tags[]` | `tags` | Joined with a semicolon |
| `description` | `description` | `txt()` |
| `url` | `source_url` | Copied |
| `expires_at`, salary fields, `seniority` | not carried | The API states none of them |

### Jobicy

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `id` | `job_key`, `source_id` | `jobicy:` plus the id |
| `jobTitle`, `companyName` | `title`, `company` | `txt()` on the title |
| `pubDate`, `expiryDate` | `posted_at`, `expires_at` | `iso()` |
| `jobLevel` | `seniority` | Copied |
| `jobType[]` | `employment_type` | Joined with a comma |
| `jobGeo` | `location`, `region_group` | Copied; the string is split on commas and slashes and passed to `region()`, with `anywhere` and `worldwide` mapped to Worldwide |
| `salaryMin`, `salaryMax`, `salaryCurrency`, `salaryPeriod` | the four salary columns | Copied as stated |
| `jobIndustry[]` | `category` | Joined with a comma; matched against the Jobicy industry rules |
| `jobDescription` or `jobExcerpt` | `description` | `txt()`, description preferred |
| `url` | `source_url` | Copied |
| `tags` | `tags` | Empty: the API returns none |

### Remote OK

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `id` | `job_key`, `source_id` | `remoteok:` plus the id |
| `position` | `title` | `txt()` |
| `company` | `company` | Copied |
| `epoch` | `posted_at` | `iso()` converts the Unix timestamp |
| `location` | `location`, `region_group` | `region()` on the single value, Worldwide when absent |
| `salary_min`, `salary_max` | `salary_min`, `salary_max` | Copied |
| `currency`, `salary_period` | `currency`, `salary_period` | `USD` and `annual` when a salary is present, else null, because the API states salaries only in that form |
| `tags[]` | `tags` | Joined with a semicolon |
| `description` | `description` | `txt()` |
| `url` | `source_url` | Copied |
| First element of the response | dropped | It is the API's legal notice, not a posting, which is why the response has one record more than the rows loaded |

### Remotive

<!-- widefirst -->
| Source field | Staging column | Rule |
|---|---|---|
| `id` | `job_key`, `source_id` | `remotive:` plus the id |
| `title`, `company_name` | `title`, `company` | `txt()` on the title |
| `publication_date` | `posted_at` | `iso()` |
| `job_type` | `employment_type` | Copied |
| `candidate_required_location` | `location`, `region_group` | Worldwide when the value is `Worldwide`, else `region()` |
| `category` | `category` | Matched against the Remotive category rules |
| `tags[]` | `tags` | Joined with a semicolon |
| `description` | `description` | `txt()` |
| `url` | `source_url` | Copied |
| Salary fields | not carried | The API states none |

### Greenhouse, Lever and Ashby career boards

One feed per employer, read from the curated list in `reference/employers.csv` (ATS, board token, display name). The employer name comes from that list. Fields not named here are not carried.

| Staging column | Greenhouse | Lever | Ashby |
|---|---|---|---|
| `job_key`, `source_id` | `greenhouse:` plus `id` | `lever:` plus `id` | `ashby:` plus `id` |
| `title` | `title` | `text` | `title` |
| `posted_at` | `first_published`, else `updated_at` | `createdAt` | `publishedAt` |
| `location` | `location.name` | `categories.location` | `location`, with `address.addressCountry` appended when it is not already in the text |
| `employment_type` | not published | `categories.commitment` | `employmentType` |
| `category`, `tags` | department names | department, team | department, team |
| `salary_*`, `currency`, `salary_period` | not published | `salaryRange` when present | not carried |
| `description` | `content` | `descriptionPlain` | `descriptionPlain` |
| `source_url` | `absolute_url` | `hostedUrl` | `jobUrl` |
| `work_mode` | `remote` when the location text says remote | `workplaceType` | `isRemote`, else `workplaceType` |

Greenhouse publishes no employment type, so its postings are `unknown` rather than guessed. Region group for these feeds comes from the resolved country, not from the location text.

## 5. Columns the warehouse adds, with no source field

| Column | Table | Rule |
|---|---|---|
| `role_family` | `stg_job` | Data role by title first, then the source's own label (Himalayas parent category, Jobicy industry, Remotive category), then title patterns, then tag patterns, else `Other / unclassified` |
| `family_rule` | `stg_job` | Which of those steps decided the family: `title:data_role`, `source_label`, `title_pattern`, `tag_pattern` or `none` |
| `data_role`, `is_data_job` | `stg_job` | Five data titles matched by pattern before family classification |
| `in_unfiltered_feed` | `stg_job` | 1 for Arbeitnow, Jobicy and Remote OK, and for Himalayas and Remotive rows seen in their unfiltered feeds |
| `is_duplicate` | `stg_job` | 1 when the `dedup_key` was already seen; the surviving row is the one from the higher-priority source: Himalayas, Jobicy, Remotive, Remote OK, Arbeitnow, then the employer boards. |
| `dedup_key` | `stg_job` | Company, title and resolved country, each reduced to letters and digits and joined with a bar. The same role open in two countries has two keys, so it stays two postings. A posting with no single country has an empty country part. |
| `is_active` | `stg_job` | 0 when `expires_at` is in the past; the current count is staging minus duplicates and expired rows |
| `region_group` | `stg_job` | Europe, North America, Europe + North America, Worldwide or Other / mixed, from the source's location values |
| `collected_at` | both staging tables | The run date |
| `country_iso2`, `country` | `stg_job` | The one country the location text means, found by `pipeline/geo.py` with the lookups in `reference/`; null when no single country can be named. See the method below |
| `employment_type_std` | `stg_job` | One closed value (full_time, part_time, contract, temporary, internship, freelance, other, unknown) from the source's own string by the ordered rules in `reference/employment_type_rules.csv`; the source string stays in `employment_type` |
| `work_mode` | `stg_job` | remote, hybrid, onsite or unknown, taken only from what the source states: a remote-only board is remote by scope, Arbeitnow's own remote flag, or a hybrid word in the title |
| `source_kind` | `stg_job` | `remote_board` for the five boards, `company_board` for the Greenhouse, Lever and Ashby feeds, so every view can separate the two samples |
| `job_country` | bridge | One row per posting and country. A posting that resolves to one country has one row (`named` or `place`). A posting that names several countries has one row for each country it names (`listed`), found by `resolve_all()` in `pipeline/geo.py`; its `country_iso2` in `stg_job` stays null, and a country is never added that the text does not name. |
| `dim_country` | dimension | Code, name, continent, UN region and sub-region, and the coarse site region group, for every country in the lookup. Continent and UN region come from the committed `reference/country_continent.csv`, taken from the datasets/country-codes table (https://github.com/datasets/country-codes); Kosovo is added by hand. |
| `country_method` | `stg_job` | `named` when the text names the country, `place` when a city or region in the lookup belongs to exactly one country, `unresolved` otherwise |
| `country_unresolved_reason` | `stg_job` | Set only when unresolved: `no_text`, `remote_only`, `region_only`, `region_and_country`, `multiple_countries` or `unrecognised` |
| `run_date` | `pipeline_run`, `fact_daily_snapshot`, `gate_results` | The run date, so every figure is dated |

### Country resolution method

Location text is free text, so a country is derived, never copied. The derivation is one function, `resolve()` in `pipeline/geo.py`, applied to `stg_job.location` in `notebooks/02_clean_load.ipynb`. It reads three committed files and calls no service at run time:

| File | Holds |
|---|---|
| `reference/country_lookup.csv` | Every country with its English name, common variants and local-language names (Deutschland, Nederland, Schweiz, Türkiye, UK, USA) |
| `reference/place_lookup.csv` | Cities and regions that belong to exactly one country, including the city strings Arbeitnow publishes; a name shared by two countries is left out |
| `reference/location_phrases.csv` | Region phrases (Europe, EMEA, LATAM, Worldwide, Anywhere) and workplace words (Remote, Hybrid, Homeoffice) |

The rules, in order:

1. The text is lower-cased, accents are removed and punctuation becomes a space. Aliases match whole words only, longest first, so Niger is not read inside Nigeria. Two-letter codes count only when written in capitals and only for codes that are not also everyday words (IN, IT, AT and NO are never read as countries).
2. One distinct country named: the posting is `named` with that country.
3. Two or more countries named: `unresolved`, reason `multiple_countries`. Lists of eligible countries therefore never collapse to one of them.
4. A region phrase next to a country (for example Europe, Germany): `unresolved`, reason `region_and_country`, because the posting is open to more than the country.
5. No country named, one city or region from the lookup: `place`. If the places belong to different countries, `unresolved`, reason `multiple_countries`.
6. Region phrases alone resolve to nothing (`region_only`). Workplace words alone are `remote_only`, empty text is `no_text`, and text the lookups do not recognise is `unrecognised`.

The meaning is application eligibility, not the workplace: most boards are remote-first, so a country is where a candidate may apply from or where the employer states the role is based. How much each source resolves is held in `mart_country_coverage`, and gate G10 stops a run when the fields are inconsistent or when a larger source resolves less than half of its current postings.

## 6. What was dropped, and why

| Source | What is dropped | Reason |
|---|---|---|
| MIT Learn (OCW) | Resources that are not courses (videos, documents) and courses that are not free | Only free courses are in scope |
| freeCodeCamp | Blocks collapse into one course per superblock | The structure files carry no per-block title; one course is made per superblock, and blocks become the block count |
| Himalayas | The same posting returned by several family queries | The staging key keeps one row |
| Arbeitnow | The same posting on more than one page | The staging key keeps one row |
| Jobicy | A record without a usable id | No key, no row |
| Remote OK | The legal notice at the head of the response | It is the API's notice, not a posting |
| Remotive | Nothing is normally dropped | The free feed is small |
| Any source | Duplicate company, title and country across sources | The higher-priority source survives |

Empty titles are counted separately by gate R1 and are expected to be none. A row is never dropped silently: each of these counts is visible in `pipeline_run` or in the gate results, and the gate that would catch an unexpected drop is G1 for rows loaded and R1 for empty titles.

## 7. What is not carried through

| Not carried | Where it stops | Why |
|---|---|---|
| Posting description text | Stays in `stg_job`, never in a mart or an export | It is the source's text; the job APIs do not allow republishing it |
| Posting-level rows | `data/raw.db`, the SQL Server warehouse, `stg_job.csv`, `fact_job_skill.csv`, `fact_daily_snapshot.csv`; the `job_country` bridge is never exported | Git-ignored or not exported, for the same reason; only aggregates are published |
| Company names | Stays in staging | Not needed for any published figure, and it keeps the published surface aggregate |
| Course descriptions | Stays in `stg_course` | Used for skill matching only; the published page links to the course instead |
| Fields a source states inconsistently | Dropped at the source, not filled in | A filled value would be an estimate; the column stays null and the count of non-null values is published |
