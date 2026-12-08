# History schema changes

One row per column a stored history file gained after some of its day-blocks were written. Written by pipeline/history_tables.py when it appends a day or runs --migrate; nothing here is edited by hand. Null means the column did not exist when that day was stored and no value was ever recorded for it: nothing computes or infers one.

| date (UTC) | table | column added | day-blocks that carry null | why |
|---|---|---|---|---|
| 2026-12-06 | pipeline_run | run_ts | 5: 2026-12-02, 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06 | the column did not exist when these days were stored, so no value was ever recorded for them; null rather than computed |
| 2026-12-08 | gate_results | severity | 3: 2026-12-05, 2026-12-06, 2026-12-07 | the column did not exist when these days were stored, so no value was ever recorded for them; null rather than computed |
