# Introduction

> The problem this project answers, why it matters, what it sets out to do, and who it is written for.

<!-- toc -->
**Contents**

- [The problem](#the-problem)
- [Why it matters](#why-it-matters)
- [The objective](#the-objective)
- [What the reader can do with it](#what-the-reader-can-do-with-it)
- [The evidence base of each run](#the-evidence-base-of-each-run)
- [Who this is written for](#who-this-is-written-for)

<!-- /toc -->

## The problem

Someone deciding what to learn, and someone deciding what to teach, face the same missing number. Job postings state what a role needs. Free course catalogs state what a course teaches. Neither states the difference, and the difference is the decision.

The question is narrow on purpose: **for each role family, which skills do postings ask for, how much of that demand does free course supply cover, and which courses close the most of it.** Every part of that sentence is measured from the two sides rather than asserted.

## Why it matters

The gap is not uniform, and a learner who assumes it is spends months in the wrong place. Each run, the warehouse holds the current postings and the free courses, joined through one skill dictionary. Three kinds of result show why the measurement is worth doing:

| Finding | What it shows | What it means for a decision |
|---|---|---|
| Demand is concentrated in a few families | The largest families, led by software development, sales, marketing and data, hold most of the postings | A course catalog built for "tech" misses most of the market |
| Supply is thinner than demand for the same skill | Communication is named in a large share of postings and taught by a very small share of courses | The most asked-for skills are the least taught |
| Some families are nearly unserved | In healthcare, clinical and patient care is named in more than half of that family's postings and in almost no course | A gap index far above the one for the top skill overall |

The third row also shows the limit: a large gap can mean the market wants it and the free catalogs do not teach it, or that the family is thinly sampled. The project keeps both readings available instead of collapsing them, which is why every table carries its posting count beside its share.

## The objective

Build one pipeline that, on every run, collects postings and free course metadata from their own public interfaces, cleans and loads them into a warehouse, matches both sides against one skill dictionary, checks itself against quality gates, and publishes the result as a site and as documents where every figure can be traced to a source name and URL.

Stated as a test: after a run, a reader can open any number in any published table and follow it back to the source row, the transformation that produced it, and the gate that let it through.

## What the reader can do with it

The questions the site answers, one per dashboard page, are listed with the page and the mart that holds each, in `02_target_question.md`, under the section that maps a question to its page. That table is the map from a question to the place it is answered, and it is kept there rather than repeated here.

## The evidence base of each run

| Input | What it is | Where it comes from |
|---|---|---|
| Job postings, current | Postings left after duplicates and expiry are removed | Himalayas, Arbeitnow, Jobicy, Remote OK, Remotive and the Greenhouse, Lever and Ashby career-board feeds |
| Postings seen in an unfiltered feed | The subset used for hiring volume per family | Himalayas most-recent feed, Arbeitnow, Jobicy, Remote OK and Remotive, the sources collected without a keyword |
| Free courses | Every course the four catalogs list as free | MIT Learn (OCW), MITx Online, Microsoft Learn catalog, freeCodeCamp curriculum |
| Skills in the dictionary | Hard skills and a few soft skills, flagged and hidden by default | `reference/skill_dictionary.csv`, mined from the postings and reviewed by hand |
| Role families | The families the postings are grouped into, with the classification rules held as data | `reference/role_families.csv` |
| Quality gates | Every gate, and then the model checks, must pass before anything is published | `notebooks/04_quality_gates.ipynb`, results in `gate_results` |

Every figure the pipeline publishes is dated by its run and can be re-derived by running `python pipeline/ops/run.py` and querying the SQL Server warehouse, which is rebuilt by every run and is not published, because the job APIs do not permit republishing postings. This document states no run figures, because they change every day; the site and the exports carry them.

## Who this is written for

| Reader | What they bring | What this set gives them |
|---|---|---|
| A learner choosing what to study | A target role, no map of what it needs | The skills per family with demand counts, and the courses that cover the most of them |
| A curriculum designer or instructor | A catalog, no evidence of what is missing | Supply share per skill, the thin-coverage flag, the courses that add the most new skills |
| An analyst reviewing the method | Doubt about the numbers | Source register, mapping table, gate results, KPI definitions and measured limits |
| A reviewer of the work itself | A request for a data project, not a claim | Requirements with traceability, the phase record, the risk register, and a repository that reruns end to end |
