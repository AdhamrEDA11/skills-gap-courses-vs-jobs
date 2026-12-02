# Quality gate results (last run)

Run date 2026-12-02. Gates are defined in `notebooks/04_quality_gates.ipynb`.

| Gate | Scope | Result | Detail |
|---|---|---|---|
| G1 rows loaded > 0 | arbeitnow | pass | 5818 |
| G1 rows loaded > 0 | freecodecamp | pass | 101 |
| G1 rows loaded > 0 | himalayas | pass | 1913 |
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
| G6 skill hit rate >= 50% of current postings | arbeitnow | pass | 4867/5276 |
| G6 skill hit rate >= 50% of current postings | himalayas | pass | 1774/1819 |
| G6 skill hit rate >= 50% of current postings | jobicy | pass | 490/491 |
| G6 skill hit rate >= 50% of current postings | remoteok | pass | 93/93 |
| G6 skill hit rate >= 50% of current postings | remotive | pass | 14/14 |
| G7 role families with 30+ postings >= 3 and unclassified < 25% | all | pass | 13 families; 10.6% unclassified |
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

## Rows per source

| Source | Requests | Raw records | Clean rows | Status |
|---|---|---|---|---|
| mit_ocw | 127 | 12639 | 2781 | ok |
| mitx_online | 5 | 478 | 478 | ok |
| ms_learn | 1 | 4637 | 4637 | ok |
| freecodecamp | 103 | 783 | 101 | ok |
| himalayas | 118 | 2360 | 1913 | ok,ok |
| arbeitnow | 30 | 5982 | 5818 | ok |
| jobicy | 10 | 500 | 499 | ok |
| remoteok | 1 | 100 | 99 | ok |
| remotive | 1 | 16 | 16 | ok |
