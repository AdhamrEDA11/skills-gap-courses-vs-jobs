# 2. Source register

Checked on 2 Dec 2026 from live requests and the sources' own terms. "Allowed" means a public API or open license, or a page whose robots rules and terms permit it, used politely. Nothing here bypasses a bot challenge, a login or a key gate.

## 2.1 Course catalogs

| Source | Access found | Size seen | Terms / license | Decision |
|---|---|---|---|---|
| MIT Learn (OCW), api.learn.mit.edu | Public JSON API, 100 per page | 9,213 records (2,587 courses after cleaning, v1) | CC BY-NC-SA, attribution | **Allowed** (done in v1) |
| MITx Online, api.mitxonline.mit.edu/api/v2/courses | Public JSON API, no key | 478 courses | MIT terms; metadata only; link back | **Allowed** |
| Microsoft Learn Catalog API, learn.microsoft.com/api/catalog | Public JSON, one call returns everything, no key | 3,508 modules, 841 learning paths, 135 courses, 153 certifications, 143 exams, 35 roles | Microsoft API Terms of Use. FAQ: API gives metadata and links, content may not be re-hosted | **Allowed** (metadata and links only, credit Microsoft) |
| freeCodeCamp curriculum, GitHub repo | Open source repo, fetched as one tarball (not the rate-limited API) | about 1,000+ lessons/challenge blocks (to be counted) | BSD-3-Clause license in repo, robots allows all | **Allowed** (curriculum structure only) |
| Yale Open Courses (oyc.yale.edu) | HTML pages, no API. robots only disallows /search | small, about 40 courses | CC BY-NC-SA on materials | **Conditional**: HTML at 1 request per 2 s, low value, last in the queue |
| Kaggle Learn | No API. Terms limit use to personal non-commercial and restrict automated access | about 30 micro-courses | Kaggle Terms of Use | **Blocked for automation.** The 30 titles may be hand-entered as a small static seed with a link back, flagged as manual |
| Google Cloud Skills Boost | Returns 403 to automated requests, no public API | n/a | Site gate | **Blocked** |
| Stanford Online | 403 on robots.txt and pages for automated requests, no API | n/a | Site gate | **Blocked** |
| OpenLearn (Open University) | Cloudflare challenge on every automated request, no public API | n/a | Challenge page | **Blocked.** Not bypassed. Alternative to check later: data.open.ac.uk (CC BY 3.0 linked data), likely dated |
| HarvardX / Harvard Online | No API. Site terms: non-commercial use only, no alteration of content. edX asks for crawl-delay 10 and serves a heavy JS app | n/a | Harvard Terms of Use | **Blocked** (unclear permission to harvest metadata, no clean access path) |
| Saylor Academy | No API, robots.txt returns 403 to automated requests | n/a | Site gate | **Blocked** |

## 2.2 Job-market sources

| Source | Access found | Size seen | Terms | Decision |
|---|---|---|---|---|
| Himalayas, himalayas.app/jobs/api | Public JSON, cursor pagination, no key (free key gives 60 req/min) | 117,848 jobs total, has categories, seniority, salary | API terms: use applicationLink, show a source link, show only on own sites, do not pass to other job boards, remove expired jobs | **Allowed** (filter to data categories; dashboard private/own use with source links) |
| Remotive, remotive.com/api/remote-jobs | Public JSON, category filter | about 16 data jobs per category call (feed is small and delayed 24 h) | Attribute and link back, no re-posting to third-party job sites, max 4 calls per day | **Allowed** at 1 call per day |
| Arbeitnow, arbeitnow.com/api/job-board-api | Public JSON, 300 per page, hourly refresh | 300 per page, several pages | Free, credit appreciated, "do not abuse" | **Allowed** (Germany/Europe bias) |
| Jobicy, jobicy.com/api/v2/remote-jobs | Public JSON, cursor pagination, tag filter | 20+ per call, more by cursor | Credit Jobicy with a direct link | **Allowed** |
| RemoteOK, remoteok.com/api | Public JSON, about 100 jobs | about 100 | Link back and mention Remote OK, no logo use | **Allowed** (small, daily) |
| Adzuna, developer.adzuna.com | Needs a free app_id and app_key | n/a until registered | Developer terms | **Needs a key.** Requires Adham to register (free). Held until he does |
| USAJobs | Needs key, US federal jobs only | n/a | Key gate | **Skipped** (low relevance) |
| The Muse | Cloudflare challenge on automated requests | n/a | Challenge page | **Blocked** |

## 2.3 Rules the collectors follow
- One identifying User-Agent, at least 1.5 s between requests to the same host, stop on 403/429.
- Remotive at most once a day. Himalayas well under its limits. Raw responses stored verbatim.
- Every row keeps `source`, `source_url`, `collected_at`. Dashboard footer credits each job source with its link.
- Expired postings are marked inactive at the next run (Himalayas terms ask for this).

## 2.4 What this gives
- Courses: 5 usable sources (MIT OCW, MITx Online, Microsoft Learn, freeCodeCamp, Yale optional). Expected clean volume: about 2,600 + 478 + roughly 4,500 + 1,000 = 8,000+ catalog items before the data-relevance filter.
- Jobs: 5 usable sources plus Adzuna if a key is provided. Himalayas alone can supply thousands of data postings.
- Five of the ten requested catalogs were blocked or unusable. That is reported as a finding, not worked around.

## 2.5 Not used
- **Coursera:** not used as a source or in naming. No collection was attempted.
- **Himalayas search endpoint** (`/jobs/api/search?q=...&page=N`) is used for skill extraction by family (55 queries x 6 pages). Hiring volume per family is read only from the unfiltered feeds.
- **Remotive:** 1 call per day returns 16 jobs (free API cap).
