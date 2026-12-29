# Project summary

> What this project is, in one page: the question, what the run produces, and how the answer is produced.

<!-- toc -->
**Contents**

- [The question](#the-question)
- [What the run produces](#what-the-run-produces)
- [What it found](#what-it-found)
- [How it is produced](#how-it-is-produced)
- [What it cannot say](#what-it-cannot-say)

<!-- /toc -->

## The question

For each role family, which skills do job postings ask for, how much of that demand does free online course supply cover, and which courses close the most of it. Both sides are measured from public sources, joined through one dictionary, and published with the posting count beside every share.

## What the run produces

| Measure | What it covers |
|---|---|
| Current job postings | Five public job-board APIs and the career-board feeds of a curated employer list, after duplicates and expired postings are removed. A posting counts once per company, title and country |
| Free courses | Four public catalogs |
| Skills | One dictionary used on both sides, with soft skills flagged and hidden by default |
| Role families | Fourteen named families, plus Other / unclassified for what no rule places |
| Skill match | Nearly every posting is matched to at least one skill |
| Gap index | Measured for each pair of a family and a skill |
| Quality gates | Every gate passes before anything is published, and a final set of model checks (keys, references, the country bridge, totals) passes before the site is written |
| Countries | A posting is placed in a country only when its text names exactly one; the rest stay unplaced and the unplaced share is shown |

## What it found

Demand is concentrated: a handful of the largest families, led by software development, sales, marketing and data, carry most of the market in this sample. Supply is not concentrated in the same place. Communication is named in a large share of postings and taught by a very small share of courses. In healthcare, clinical and patient care appears in more than half of that family's postings and in only a handful of courses across all four catalogs.

## How it is produced

Six numbered notebooks run in order: collect from each source at a polite rate, clean and classify into staging, match both sides against the dictionary, run the quality gates, build the marts, then write the site, the exports and the documents. The gates stop the run before anything is published, and every row carries the source name and URL it came from. The whole pipeline reruns from one command, and a scheduled workflow runs it daily with no one at the keyboard.

## What it cannot say

It measures what postings state and what catalogs list. It cannot say whether a course is any good, whether a learner will be hired, or what the market pays in one currency. The sample is five remote-first and European-weighted boards plus a curated list of employer career boards, mostly technology companies, salary is stated in only a minority of postings and never converted, and a small share of postings match no rule and land in Other / unclassified rather than in one of the fourteen named families. Each limit is described, with how to read it, in `09_assumptions_limitations.md`.

<div style="break-before:page"></div>

<img src="../../Analysis-and-Design/diagrams/02-dfd-level-1.png" alt="Data flow diagram, level 1: the six processes, the stores each one writes, and the flows between them">

<p class="cap">The same run as data flow. Six processes, one per notebook; the stores each one writes beside it; the next process reads the previous one's store. The gate decision is the only path to a mart, and the stop path leaves nothing published.</p>

Each stage hands its store to the next: collection writes verbatim rows and nothing else, cleaning writes staging and dimensions, matching writes the two bridge tables, the gates write one result row per check, the marts read facts and views, and the site reads the marts. The only edge into the marts runs through the gate decision, which is why a failed check produces no page, no PDF and no commit.
