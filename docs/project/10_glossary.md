# Glossary

> The terms a reader needs to read the site, the marts and the other documents.

<!-- toc -->
**Contents**

- [1. Data terms](#1-data-terms)
- [2. Measure terms](#2-measure-terms)
- [3. Classification terms](#3-classification-terms)
- [4. Process terms](#4-process-terms)

<!-- /toc -->

## 1. Data terms

| Term | Meaning here |
|---|---|
| Posting | One job advertisement as returned by a source, identified by source and source id |
| Current posting | A posting that is not a duplicate and has not expired; the basis of every demand figure |
| Duplicate | A posting whose company and title match another after removing punctuation and case; 830 in the last run |
| Unfiltered feed | A source's most-recent listing with no query applied; the only basis for hiring volume per family |
| Stratified sample | Postings gathered by running one query per role family; good for finding vocabulary, not for counting volume |
| Staging | The cleaned tables that keep one row per posting or course, with provenance |
| Warehouse | The SQLite database holding staging, dimensions, facts, views and marts; rebuilt by every run |
| Dimension | A table of the things being counted: `dim_skill`, `dim_source` |
| Fact | A table of links or measures: postings to skills, courses to skills, the daily snapshot, learning paths |
| View | A named query over staging, such as `v_job_current` |
| Mart | A table built for one question, such as `mart_family_skill_gap` |
| Snapshot | The set of rows seen on one run date, in `fact_daily_snapshot` |
| Provenance | The source name and source URL carried on every row, checked by gate G8 |

## 2. Measure terms

| Term | Meaning here |
|---|---|
| Demand share | Postings naming a skill, divided by current postings (10,826 in the last run) |
| Supply share | Courses teaching a skill, divided by all courses (7,997) |
| Gap index | Demand share divided by the larger of supply share and 0.005; high means demanded and thinly taught |
| Family demand share | Postings in one family naming a skill, divided by postings in that family |
| Thin coverage | A flag on a family and skill pair when fewer than 5 courses in all catalogs mention the skill |
| Hiring volume | Postings per family counted only from unfiltered feeds; 6,767 postings in the last run |
| New skills added | Skills a course teaches that the earlier courses in its family path do not |
| Learning path | Up to 12 courses for one family, ordered so each step adds the most new skills |

## 3. Classification terms

| Term | Meaning here |
|---|---|
| Role family | One of 15 groups a posting is placed in, from source labels, title patterns or tag patterns |
| Family rule | The CSV rule that decided a posting's family, recorded per row in `family_rule` |
| Skill dictionary | The 181 skills with their alias patterns, in `reference/skill_dictionary.csv` |
| Alias pattern | A regular expression that names a skill in text, with word boundaries so Java does not match Javascript |
| Hard skill | A named tool, language, method or domain; 173 of the 181 |
| Soft skill | A skill such as Communication or Leadership, matched as words in text; 8 of the 181, flagged and hidden by default |
| Data role | One of five data titles detected by pattern before family classification; 635 postings in the last run |
| Unclassified | A posting that no rule placed; 7.57% of current postings in the last run |

## 4. Process terms

| Term | Meaning here |
|---|---|
| Stage | One numbered notebook, from 1 collect to 6 site and docs |
| Gate | One of 46 checks over the warehouse that must pass before anything is published |
| Gate group | A family of checks that run together, such as G1 rows loaded or G3 duplicate keys |
| Same-day guard | The rule that a second run on the same day does nothing, unless `FORCE_REFRESH=1` is set |
| Run date | The date a run collected on; printed on every page and stored on every row |
| Bundle | The single PDF holding every document, with a cover and one contents page |
| Export | A CSV written for Power BI; job-level exports are not published |
