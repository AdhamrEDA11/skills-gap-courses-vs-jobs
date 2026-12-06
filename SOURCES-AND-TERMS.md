# Sources and terms

This repository publishes aggregated results and course catalogue metadata. It does not redistribute job postings.

## Job sources (aggregates only)

Himalayas, Remotive, Arbeitnow, Jobicy, Remote OK, and the public career-board APIs of Greenhouse, Lever and Ashby. Each is read through its public API, within its stated limits (one request per employer per day for the career boards; one call a day for Remotive and Remote OK). Posting text, posting-level exports and raw API responses are not committed: `data/raw.db*`, `data/warehouse.db` and the whole of `data/exports/` are git-ignored (the folder is rebuilt by every run and mirrored into a private spreadsheet), and the daily workflow refuses to commit a posting-level file. What is published are counts, shares and rankings per skill, role family, country and source. Where a source asks for credit or a link back, the site credits it on the Sources page.

## Course catalogues (metadata and links)

| Source | Terms as read | Use here |
|---|---|---|
| MIT Learn (OCW) | CC BY-NC-SA, attribution | Course title, subject metadata and link |
| MITx Online | MIT terms, metadata only | Metadata and link |
| Microsoft Learn Catalog | Microsoft API terms, content not to be re-hosted | Metadata and link, credit to Microsoft |
| freeCodeCamp | BSD-3-Clause | Curriculum structure |

Catalogues that block automated access or limit it by their terms are not collected: Kaggle Learn, Google Cloud Skills Boost, Stanford Online, OpenLearn, HarvardX and Saylor Academy. Nothing bypasses a bot challenge.

## Notes

- The full register with access findings and decisions is in `docs/analysis-design/03_source_register.md`.
- The project is a non-commercial analysis. Skill matching is by word match and shows mentions, not proficiency.
- Source terms change. If a source asks for removal, its rows can be dropped from the next run.
