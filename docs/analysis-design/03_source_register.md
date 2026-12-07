# Source register

> Every course catalog and job source that was probed, what was found, the terms that apply, and the decision.

<!-- toc -->
**Contents**

- [1. Summary](#1-summary)
- [2. Course catalogs](#2-course-catalogs)
- [3. Job sources](#3-job-sources)
- [4. Rules the collectors follow](#4-rules-the-collectors-follow)
- [5. How Himalayas is read](#5-how-himalayas-is-read)

<!-- /toc -->

## 1. Summary

Checked from live requests and the sources' own terms. **Allowed** means a public API or open license, or a page whose robots rules and terms permit it, used politely. Nothing here bypasses a bot challenge, a login or a key gate.

| Kind | Allowed | Conditional or needs a key | Blocked or skipped |
|---|---|---|---|
| Course catalogs | MIT Learn (OCW), MITx Online, Microsoft Learn, freeCodeCamp | Yale Open Courses | Kaggle Learn, Google Cloud Skills Boost, Stanford Online, OpenLearn, HarvardX, Saylor Academy |
| Job sources | Himalayas, Remotive, Arbeitnow, Jobicy, Remote OK, Greenhouse, Lever, Ashby career boards | Adzuna (needs a free key), JobSearch Sweden (verified, parked) | USAJobs (skipped), The Muse, Bundesagentur für Arbeit (403), ReliefWeb (appname gate), EURES (no published API) |

<img src="assets/source-matrix.svg" alt="Every source probed, with the access found and the decision: twelve allowed, one conditional, one that needs a key, one skipped, ten blocked and one parked">

<p class="cap">Every source probed, what access was found, and the decision. Red rows are blocked and not worked around. The purple row is verified and parked: access works and the terms allow it, and nothing is collected until a capped design is agreed.</p>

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
| Himalayas, `himalayas.app/jobs/api` | Public JSON, no key; categories, seniority, salary | Use the application link, show a source link, own sites only, do not pass to other job boards, remove expired jobs | **Allowed** |
| Remotive, `remotive.com/api/remote-jobs` | Public JSON; the free feed is small and delayed | Attribute and link back, no re-posting, capped calls per day | **Allowed** at one call a day |
| Arbeitnow, `arbeitnow.com/api/job-board-api` | Public JSON, 300 per page | Free, credit appreciated, "do not abuse" | **Allowed** (Germany and Europe bias). It answers HTTP 429 (too many requests) when called repeatedly on one day; the collector retries a few times with a capped backoff, then keeps the earlier rows and the site states the short pull |
| Jobicy, `jobicy.com/api/v2/remote-jobs` | Public JSON, cursor pagination | Credit Jobicy with a direct link | **Allowed** |
| Remote OK, `remoteok.com/api` | Public JSON, a small feed | Link back, mention Remote OK, no logo use | **Allowed** (small, daily) |
| Greenhouse Job Board API, `boards-api.greenhouse.io` | Public JSON, no key, one feed per employer from a curated list | Public by design for career pages; only aggregates are published and every posting keeps its employer link | **Allowed**, one request per employer per day |
| Lever Postings API, `api.lever.co` | Public JSON, no key | Lever documents published postings as publicly viewable and readable by third parties | **Allowed**, one request per employer per day |
| Ashby public job posting API, `api.ashbyhq.com` | Public JSON, no key | Public posting API documented by Ashby; only aggregates are published | **Allowed**, one request per employer per day |
| Adzuna, `developer.adzuna.com` | Needs a free app id and key | Developer terms | **Needs a key**, held until one is registered |
| USAJobs | Needs a key, US federal jobs only | Key gate | **Skipped** (low relevance) |
| The Muse | Cloudflare challenge on automated requests | Challenge page | **Blocked** |
| Bundesagentur für Arbeit Jobsuche (Germany), `rest.arbeitsagentur.de/jobboerse/jobsuche-service` | HTTP 403 with the client id its own documentation publishes | German public job service | **Refused**: no access |
| ReliefWeb (UN OCHA), `api.reliefweb.int` | v1 answers 410 (retired); v2 answers 403, "not using an approved appname" | UN OCHA terms, appname registration | **Refused**: approval gate |
| EURES (EU), `ec.europa.eu/eures` | the public search endpoint answers 405 to the request shape its own front end uses, and no API is published | EU public employment service | **Not used**: undocumented |
| JobSearch (Swedish Public Employment Service), `jobsearch.api.jobtechdev.se` | HTTP 200, no key; 39,824 current ads, with country, employment type and working hours as fields and `must_have` and `nice_to_have` as taxonomy concept ids | Ads licensed CC0 | **Verified, parked**: a capped pull by occupation, its own segment label, and skills read from the concept ids instead of Swedish text matched against an English dictionary |

## 4. Rules the collectors follow

- One identifying User-Agent, at least 1.5 s between requests to the same host, stop on 403 at once, retry a 429 with a capped backoff before stopping, and record the stop as `partial` with its code, which the site states in a notice on every page.
- Remotive at most once a day. Himalayas well under its limits. Raw responses are stored verbatim.
- Every row keeps `source`, `source_url` and `collected_at`. The site credits each job source with its link.
- Postings not seen in a run are marked inactive (the Himalayas terms ask for this).
- Raw data and job-level exports stay out of the public repository, because the job API terms do not allow passing postings on.
- No paid course platform is used as a source or in the project name, and no collection from one was attempted.

## 5. How Himalayas is read

| Read | Endpoint | Used for |
|---|---|---|
| Unfiltered feed | `himalayas.app/jobs/api?limit=20&offset=N` | Hiring volume per role family |
| Family queries | `himalayas.app/jobs/api/search?q=...&page=N` (several queries, several pages each) | Skill extraction only, never hiring volume |
