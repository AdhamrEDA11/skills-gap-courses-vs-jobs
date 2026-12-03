# Assumptions and limitations

> What the project assumes to be true, what happens if an assumption fails, and how large each known limit is.

<!-- toc -->
**Contents**

- [1. Assumptions](#1-assumptions)
- [2. Limitations, and how large each is](#2-limitations-and-how-large-each-is)
- [3. What the data cannot support](#3-what-the-data-cannot-support)
- [4. How the limits are carried into the published work](#4-how-the-limits-are-carried-into-the-published-work)

<!-- /toc -->

## 1. Assumptions

| ID | Assumption | If it fails |
|---|---|---|
| A1 | Five public job APIs describe the market well enough to compare with course supply | Family shares and the gap ranking move; the direction of a large gap is still visible, but its size is not a market figure |
| A2 | What a posting states is what the role requires | Demand is understated for roles whose postings are short, and overstated for postings that list every tool the employer uses |
| A3 | Catalog metadata describes what a course teaches | Supply is misread for courses whose description omits a skill the course covers |
| A4 | Alias patterns capture the ways a skill is named | A skill with an unlisted alias looks less demanded than it is; the hit-rate gate catches a broad collapse, not a single miss |
| A5 | Source labels and title patterns place a posting in the right family | Shares shift between families; the unclassified share is the visible symptom and is gated below 25% |
| A6 | Free means zero price at collection time | A course that became paid after collection stays counted as free until the next run |
| A7 | A skill named in a course's title, topics or description is taught by it | Supply is overstated for courses that mention a skill without teaching it |
| A8 | Same company and same title means the same posting | Two genuinely different roles with identical titles at one company count once |
| A9 | A past expiry date means the posting is closed | A posting closed early but not updated stays counted as current |
| A10 | One posting is one unit of demand | An employer posting the same role in three regions counts three times; no weighting is applied, because a weighting would be an assumption |

## 2. Limitations, and how large each is

| ID | Limitation | Size | What a reader should do with it |
|---|---|---|---|
| L1 | The sample is remote boards plus a curated employer list | Employers were chosen, mostly technology firms; Arbeitnow is European | Read family shares as this sample, not the market |
| L2 | Salary is sparse and never converted | Only a minority of postings state a minimum | Treat pay comparisons as indicative and always read the count |
| L3 | English only | All four catalogs are English-language | Do not extend the supply reading to other languages |
| L4 | Matching is lexical, not semantic | Nearly every posting is matched to at least one skill | A skill absent from a posting may still be required; the dictionary is auditable line by line |
| L5 | Some postings cannot be classified | A small share falls to Other / unclassified | Exclude or read that family separately; it is published rather than hidden |
| L6 | Course coverage is four catalogs | Four catalogs, and no more | "No free course teaches this" means none of these four catalogs |
| L7 | The posting window is one month | About one month of posting dates | Seasonal and cyclical effects are invisible |
| L8 | Many family and skill pairs rest on few courses | A share of pairs is flagged thin coverage | Read the flag before acting on a gap in those rows |
| L9 | Course quality is not measured | No completion or rating data covers more than a fraction of rows | A course in a path is a coverage claim, not a recommendation of quality |
| L10 | Duplicate detection is a heuristic | A small share of staging rows is flagged | Demand may be slightly overstated where two different roles share a title |
| L11 | Soft skills are matched as words | Soft skills are a small part of the dictionary; Communication appears in a large share of postings | Soft-skill figures describe wording in postings, not measured ability |
| L12 | One day of history | History grows by one block per run | No trend is published yet; the history file is the start of one |
| L13 | Country is derived from free location text, as application eligibility | Postings with a region phrase, a country list, a remote marker only or an unknown town have no country | Read country views as placed postings only, beside the excluded share |

## 3. What the data cannot support

| Claim | Why the data cannot support it |
|---|---|
| "This skill will get you hired" | No hiring outcomes are observed |
| "This course is the best way to learn X" | No completion, assessment or outcome data |
| "The market needs N thousand people in this family" | The sample is a set of boards and employers, not the market, and one posting is not one hire |
| "Salaries for this family average X" | Only a minority of postings state a salary, in several currencies, with no conversion |
| "This family is growing" | One month of postings and two days of history cannot separate growth from seasonality |
| "Nothing teaches this skill" | Only four free catalogs were read; paid and institutional teaching is out of scope |

## 4. How the limits are carried into the published work

The limits are not kept in this document alone. Every share is published beside its posting count, so a small denominator is visible. Every family and skill pair carries the thin-coverage flag. Every page states the run date and the sample. Soft skills are flagged and hidden by default. And where a figure would need an assumption to produce, the column is left null and the count of non-null values is published instead.
