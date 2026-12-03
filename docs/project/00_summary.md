# Project summary

> What this project is, in one page: the question, the numbers from the last run, and how the answer is produced.

<!-- toc -->
**Contents**

- [The question](#the-question)
- [The last run, in numbers](#the-last-run-in-numbers)
- [What it found](#what-it-found)
- [How it is produced](#how-it-is-produced)
- [What it cannot say](#what-it-cannot-say)

<!-- /toc -->

## The question

For each role family, which skills do job postings ask for, how much of that demand does free online course supply cover, and which courses close the most of it. Both sides are measured from public sources, joined through one dictionary, and published with the posting count beside every share.

## The last run, in numbers

| Measure | Value |
|---|---|
| Current job postings | 10,826, from 5 public job APIs |
| Free courses | 7,997, from 4 public catalogs |
| Skills in one dictionary, used on both sides | 181 (173 hard, 8 soft) |
| Role families | 15, covering 92.4% of postings |
| Postings matched to at least one skill | 95.3% |
| Family and skill pairs measured, with a gap index | 2,143 |
| Quality gates run before publication | 46, all passed |
| Run date | 2026-12-02 |

## What it found

Demand is concentrated: Software Development (1,795 postings), Sales and Business Development (1,264), Marketing and Content (1,192) and Data and AI (1,064) carry most of the market in this sample. Supply is not concentrated in the same place. Communication is named in 2,554 postings (23.6%) and taught by 41 of 7,997 courses (0.5%). In Healthcare, Clinical and Patient Care appears in 56.1% of that family's postings and in 12 courses across all four catalogs.

## How it is produced

Six numbered notebooks run in order: collect from each source at a polite rate, clean and classify into staging, match both sides against the dictionary, run 46 quality gates, build the marts, then write the site, the exports and the documents. The gates stop the run before anything is published, and every row carries the source name and URL it came from. The whole pipeline reruns from one command, and a scheduled workflow runs it daily with no one at the keyboard.

## What it cannot say

It measures what postings state and what catalogs list. It cannot say whether a course is any good, whether a learner will be hired, or what the market pays in one currency. The sample is five remote-first and European-weighted boards, salary is stated in 26.6% of postings and never converted, and 7.57% of postings fall outside the 15 families. Each limit is stated with its measured size in `09_assumptions_limitations.md`.

<div style="break-before:page"></div>

<img src="analysis-design/diagrams/02-dfd-level-1.png" alt="Data flow diagram, level 1: the six processes, the stores each one writes, and the flows between them">

<p class="cap">The same run as data flow. Six processes, one per notebook; the stores each one writes beside it; the next process reads the previous one's store. The gate decision is the only path to a mart, and the stop path leaves nothing published.</p>

Each stage hands its store to the next: collection writes verbatim rows and nothing else, cleaning writes staging and dimensions, matching writes the two bridge tables, the gates write one result row per check, the marts read facts and views, and the site reads the marts. The only edge into the marts runs through the gate decision, which is why a failed check produces no page, no PDF and no commit.
