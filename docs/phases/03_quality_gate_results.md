# Quality gate results

> The result of every quality gate in the last pipeline run; a failed gate stops the run before anything is published.

<!-- toc -->
**Contents**

- [1. Summary](#1-summary)
- [2. Results by gate](#2-results-by-gate)
- [3. Rows per source](#3-rows-per-source)
- [4. All checks](#4-all-checks)

<!-- /toc -->

## 1. Summary

Run date 2026-12-02. Gates are defined in `notebooks/04_quality_gates.ipynb`.

| Checks run | Passed | Failed |
|---|---|---|
| 46 | 46 | 0 |

<img src="assets/gate-flow.svg" alt="The ten gate groups in execution order with the number of checks in each, and the two outcomes: publish, or stop the run">

<p class="cap"><b>Figure 8.</b> The ten gate groups in the order they run, with the number of checks in each, and the two outcomes.</p>

## 2. Results by gate

| Gate | Checks | Passed |
|---|---|---|
| G1 rows loaded > 0 | 9 | 9 |
| G2 no null/empty title or url | 9 | 9 |
| G3 no duplicate key | 9 | 9 |
| G4 no future posted dates | 1 | 1 |
| G5 salary min<=max | 1 | 1 |
| G6 skill hit rate >= 50% of current postings | 5 | 5 |
| G7 role families with 30+ postings >= 3 and unclassified < 25% | 1 | 1 |
| G8 source_name and source_url present | 9 | 9 |
| G9 data dictionary matches warehouse columns | 1 | 1 |
| R1 dropped rows with empty title | 1 | 1 |

## 3. Rows per source

<!-- dense -->
| Source | Requests | Raw records | Clean rows | Status |
|---|---|---|---|---|
| mit_ocw | 127 | 12640 | 2781 | ok |
| mitx_online | 5 | 478 | 478 | ok |
| ms_learn | 1 | 4637 | 4637 | ok |
| freecodecamp | 103 | 783 | 101 | ok |
| himalayas | 390 | 7800 | 5557 | ok,ok |
| arbeitnow | 30 | 5996 | 5485 | ok |
| jobicy | 10 | 500 | 499 | ok |
| remoteok | 1 | 100 | 99 | ok |
| remotive | 1 | 16 | 16 | ok |

## 4. All checks

| Gate | Scope | Result | Detail |
|---|---|---|---|
| G1 rows loaded > 0 | arbeitnow | pass | 5485 |
| G1 rows loaded > 0 | freecodecamp | pass | 101 |
| G1 rows loaded > 0 | himalayas | pass | 5557 |
| G1 rows loaded > 0 | jobicy | pass | 499 |
| G1 rows loaded > 0 | mit_ocw | pass | 2781 |
| G1 rows loaded > 0 | mitx_online | pass | 478 |
| G1 rows loaded > 0 | ms_learn | pass | 4637 |
| G1 rows loaded > 0 | remoteok | pass | 99 |
| G1 rows loaded > 0 | remotive | pass | 16 |
| G2 no null/empty title or url | arbeitnow | pass |  |
| G2 no null/empty title or url | freecodecamp | pass |  |
| G2 no null/empty title or url | himalayas | pass |  |
| G2 no null/empty title or url | jobicy | pass |  |
| G2 no null/empty title or url | mit_ocw | pass |  |
| G2 no null/empty title or url | mitx_online | pass |  |
| G2 no null/empty title or url | ms_learn | pass |  |
| G2 no null/empty title or url | remoteok | pass |  |
| G2 no null/empty title or url | remotive | pass |  |
| G3 no duplicate key | arbeitnow | pass | primary key enforced |
| G3 no duplicate key | freecodecamp | pass | primary key enforced |
| G3 no duplicate key | himalayas | pass | primary key enforced |
| G3 no duplicate key | jobicy | pass | primary key enforced |
| G3 no duplicate key | mit_ocw | pass | primary key enforced |
| G3 no duplicate key | mitx_online | pass | primary key enforced |
| G3 no duplicate key | ms_learn | pass | primary key enforced |
| G3 no duplicate key | remoteok | pass | primary key enforced |
| G3 no duplicate key | remotive | pass | primary key enforced |
| G4 no future posted dates | all | pass |  |
| G5 salary min<=max | all | pass |  |
| G6 skill hit rate >= 50% of current postings | arbeitnow | pass | 4568/4968 |
| G6 skill hit rate >= 50% of current postings | himalayas | pass | 5173/5281 |
| G6 skill hit rate >= 50% of current postings | jobicy | pass | 473/474 |
| G6 skill hit rate >= 50% of current postings | remoteok | pass | 90/90 |
| G6 skill hit rate >= 50% of current postings | remotive | pass | 13/13 |
| G7 role families with 30+ postings >= 3 and unclassified < 25% | all | pass | 14 families; 7.6% unclassified |
| G8 source_name and source_url present | arbeitnow | pass |  |
| G8 source_name and source_url present | freecodecamp | pass |  |
| G8 source_name and source_url present | himalayas | pass |  |
| G8 source_name and source_url present | jobicy | pass |  |
| G8 source_name and source_url present | mit_ocw | pass |  |
| G8 source_name and source_url present | mitx_online | pass |  |
| G8 source_name and source_url present | ms_learn | pass |  |
| G8 source_name and source_url present | remoteok | pass |  |
| G8 source_name and source_url present | remotive | pass |  |
| G9 data dictionary matches warehouse columns | all | pass | undocumented: [] unknown: [] |
| R1 dropped rows with empty title | all | pass | see notebook 02 output |
