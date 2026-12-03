# Source register

> Every course catalog and job source that was probed, what was found, the terms that apply, and the decision.

<!-- toc -->
**Contents**

- [1. Summary](#1-summary)
- [2. Course catalogs](#2-course-catalogs)
- [3. Job sources](#3-job-sources)
- [4. Rules the collectors follow](#4-rules-the-collectors-follow)
- [5. How Himalayas is read](#5-how-himalayas-is-read)
- [6. Not used](#6-not-used)

<!-- /toc -->

## 1. Summary

Checked on 2 Dec 2026 from live requests and the sources' own terms. **Allowed** means a public API or open license, or a page whose robots rules and terms permit it, used politely. Nothing here bypasses a bot challenge, a login or a key gate.

| Kind | Allowed | Conditional or needs a key | Blocked or skipped |
|---|---|---|---|
| Course catalogs | MIT Learn (OCW), MITx Online, Microsoft Learn, freeCodeCamp | Yale Open Courses | Kaggle Learn, Google Cloud Skills Boost, Stanford Online, OpenLearn, HarvardX, Saylor Academy |
| Job sources | Himalayas, Remotive, Arbeitnow, Jobicy, Remote OK | Adzuna (needs a free key) | USAJobs (skipped), The Muse |

<img src="assets/source-matrix.svg" alt="Every source probed, with the access found and the decision: nine allowed, one conditional, one that needs a key, one skipped and six blocked">

<p class="cap"><b>Figure 3.</b> Every source probed, what access was found, and the decision. Red rows are blocked and not worked around.</p>

## 2. Course catalogs

| Source | Access found | Terms | Decision |
|---|---|---|---|
| MIT Learn (OCW), `api.learn.mit.edu` | Public JSON API, 100 per page | CC BY-NC-SA, attribution | **Allowed** |
| MITx Online, `api.mitxonline.mit.edu/api/v2/courses` | Public JSON API, no key | MIT terms; metadata only, link back | **Allowed** |
| Microsoft Learn Catalog, `learn.microsoft.com/api/catalog` | Public JSON, one call returns everything | Microsoft API Terms of Use; metadata and links only, content may not be re-hosted | **Allowed** (credit Microsoft) |
| freeCodeCamp curriculum, GitHub repo | Open source repo, fetched as one tarball | BSD-3-Clause, robots allows all | **Allowed** (curriculum structure only) |
| Yale Open Courses, `oyc.yale.edu` | HTML pages, no API; robots only disallows `/search` | CC BY-NC-SA on materials | **Conditional**: 1 request per 2 s, low value, last in the queue |
| Kaggle Learn | No API; terms limit use to personal non-commercial and restrict automation | Kaggle Terms of Use | **Blocked for automation** |
| Google Cloud Skills Boost | 403 to automated requests, no public API | Site gate | **Blocked** |
| Stanford Online | 403 on robots.txt and pages, no API | Site gate | **Blocked** |
| OpenLearn (Open University) | Cloudflare challenge on every automated request | Challenge page | **Blocked**, not bypassed |
| HarvardX / Harvard Online | No API; non-commercial terms, no alteration of content | Harvard Terms of Use | **Blocked** (no clean access path) |
| Saylor Academy | No API; robots.txt returns 403 | Site gate | **Blocked** |

## 3. Job sources

| Source | Access found | Terms | Decision |
|---|---|---|---|
| Himalayas, `himalayas.app/jobs/api` | Public JSON, no key; categories, seniority, salary; about 119.6k jobs in total | Use the application link, show a source link, own sites only, do not pass to other job boards, remove expired jobs | **Allowed** |
| Remotive, `remotive.com/api/remote-jobs` | Public JSON; the free feed returns 16 jobs, delayed 24 h | Attribute and link back, no re-posting, max 4 calls a day | **Allowed** at 1 call a day |
| Arbeitnow, `arbeitnow.com/api/job-board-api` | Public JSON, 300 per page | Free, credit appreciated, "do not abuse" | **Allowed** (Germany and Europe bias) |
| Jobicy, `jobicy.com/api/v2/remote-jobs` | Public JSON, cursor pagination | Credit Jobicy with a direct link | **Allowed** |
| Remote OK, `remoteok.com/api` | Public JSON, about 100 jobs | Link back, mention Remote OK, no logo use | **Allowed** (small, daily) |
| Adzuna, `developer.adzuna.com` | Needs a free app id and key | Developer terms | **Needs a key**, held until one is registered |
| USAJobs | Needs a key, US federal jobs only | Key gate | **Skipped** (low relevance) |
| The Muse | Cloudflare challenge on automated requests | Challenge page | **Blocked** |

## 4. Rules the collectors follow

- One identifying User-Agent, at least 1.5 s between requests to the same host, stop on 403 or 429.
- Remotive at most once a day. Himalayas well under its limits. Raw responses are stored verbatim.
- Every row keeps `source`, `source_url` and `collected_at`. The site credits each job source with its link.
- Postings not seen in a run are marked inactive (the Himalayas terms ask for this).
- Raw data and job-level exports stay out of the public repository, because the job API terms do not allow passing postings on.

## 5. How Himalayas is read

| Read | Endpoint | Used for |
|---|---|---|
| Unfiltered feed | `himalayas.app/jobs/api?limit=20&offset=N` | Hiring volume per role family |
| Family queries | `himalayas.app/jobs/api/search?q=...&page=N` (55 queries, 6 pages each) | Skill extraction only, never hiring volume |

## 6. Not used

> No paid course platform is used as a source or in the project name. No collection from one was attempted.
