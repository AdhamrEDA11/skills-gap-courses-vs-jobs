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

| Source | Kind | Endpoint used | Raw records | Rows loaded | Key field |
|---|---|---|---|---|---|
| MIT Learn (OCW) | course | `api.learn.mit.edu/api/v1/learning_resources` | 12,640 | 2,781 | `id` |
| MITx Online | course | `api.mitxonline.mit.edu/api/v2/courses` | 478 | 478 | `id` |
| Microsoft Learn catalog | course | `learn.microsoft.com/api/catalog/` | 4,637 | 4,637 | `uid` |
| freeCodeCamp | course | raw curriculum files in the repository | 783 blocks | 101 | superblock name |
| Himalayas | job | `himalayas.app/jobs/api` and `/api/search` | 7,800 | 5,557 | `guid` |
| Arbeitnow | job | `arbeitnow.com/api/job-board-api` | 5,996 | 5,485 | `slug` |
| Jobicy | job | `jobicy.com/api/v2/remote-jobs` | 500 | 499 | `id` |
| Remote OK | job | `remoteok.com/api` | 100 | 99 | `id` |
| Remotive | job | `remotive.com/api/remote-jobs` | 16 | 16 | `id` |

Raw records are what the source returned, counted before cleaning. Rows loaded are what reached the staging table after the rules in this document. The difference is explained per source in section 4.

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
| First element of the response | dropped | It is the API's legal notice, not a posting, which is why 100 records become 99 rows |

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

## 5. Columns the warehouse adds, with no source field

| Column | Table | Rule |
|---|---|---|
| `role_family` | `stg_job` | Data role by title first, then the source's own label (Himalayas parent category, Jobicy industry, Remotive category), then title patterns, then tag patterns, else `Other / unclassified` |
| `family_rule` | `stg_job` | Which of those steps decided the family: `title:data_role`, `source_label`, `title_pattern`, `tag_pattern` or `none` |
| `data_role`, `is_data_job` | `stg_job` | Five data titles matched by pattern before family classification; 635 postings in the last run |
| `in_unfiltered_feed` | `stg_job` | 1 for Arbeitnow, Jobicy and Remote OK, and for Himalayas and Remotive rows seen in their unfiltered feeds; 7,343 staging rows, 6,767 after duplicates |
| `is_duplicate` | `stg_job` | 1 when company plus title, reduced to letters and digits, was already seen; the surviving row is the one from the higher-priority source: Himalayas, Jobicy, Remotive, Remote OK, Arbeitnow. 830 rows |
| `is_active` | `stg_job` | 0 when `expires_at` is in the past; 0 rows in the last run, which is why the current count equals staging minus duplicates |
| `region_group` | `stg_job` | Europe, North America, Europe + North America, Worldwide or Other / mixed, from the source's location values |
| `collected_at` | both staging tables | The run date |
| `run_date` | `pipeline_run`, `fact_daily_snapshot`, `gate_results` | The run date, so every figure is dated |

## 6. What was dropped, and why

| Source | Records in | Rows out | Dropped | Reason |
|---|---|---|---|---|
| MIT Learn (OCW) | 12,640 | 2,781 | 9,859 | Resources that are not courses (videos, documents) and courses that are not free |
| freeCodeCamp | 783 blocks | 101 | 682 | The structure files carry no per-block title; one course is made per superblock, and blocks become the block count |
| Himalayas | 7,800 | 5,557 | 2,243 | The same posting returned by several family queries; the staging key keeps one row |
| Arbeitnow | 5,996 | 5,485 | 511 | The same posting on more than one page |
| Jobicy | 500 | 499 | 1 | One record without a usable id |
| Remote OK | 100 | 99 | 1 | The legal notice at the head of the response |
| Remotive | 16 | 16 | 0 | Nothing dropped |
| Any source | 11,656 job rows | 10,826 current | 830 | Duplicate company and title across sources |

Empty titles are counted separately by gate R1 and were 0 in the last run. A row is never dropped silently: each of these counts is visible in `pipeline_run` or in the gate results, and the gate that would catch an unexpected drop is G1 for rows loaded and R1 for empty titles.

## 7. What is not carried through

| Not carried | Where it stops | Why |
|---|---|---|
| Posting description text | Stays in `stg_job`, never in a mart or an export | It is the source's text; the job APIs do not allow republishing it |
| Posting-level rows | `data/raw.db`, `data/warehouse.db`, `stg_job.csv`, `fact_job_skill.csv` | Git-ignored for the same reason; only aggregates are published |
| Company names | Stays in staging | Not needed for any published figure, and it keeps the published surface aggregate |
| Course descriptions | Stays in `stg_course` | Used for skill matching only; the published page links to the course instead |
| Fields a source states inconsistently | Dropped at the source, not filled in | A filled value would be an estimate; the column stays null and the count of non-null values is published |
