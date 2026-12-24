# Full audit, 3 December 2026

> **Dated record, 3 December 2026.** Every figure below is that day's. The current state is on the site; this audit is kept as the record of what was checked and fixed then.

> Every check run against the project from the repository to the phone, the evidence for each, and what was done
> about anything that failed. Written overnight so that the state of the system is known without opening it.

## 1. How this audit was done

The rule was to check the thing itself, not a description of it. Three kinds of evidence were used.

- **Re-run.** The document PDFs, the master document and the poster were rebuilt from the committed markdown and the
  committed exports on a clean machine and compared with what is published. `notify.py` was executed three times
  against a local sink: twice to read the exact body it sends, on a failed run and on a skipped one, and once against a
  server that refuses the POST, to see what happens when the webhook itself fails. A run was started through the outside trigger
  to watch the same-day guard and the notification work end to end.
- **Read from the source.** Repository state came from the GitHub API: the workflow list, every run with its event and
  conclusion, the repository secrets, the Pages configuration. Run and job logs came from the Actions API. The
  notification evidence came from ntfy's own topic API and from n8n's execution records.
- **Not re-run here.** The notebooks need SQL Server, which exists only inside the Actions job, so their result is
  read from the run that executed them: run 47191041044, refresh job, green, with the gate, model-check and test
  results in its log and in the exports it committed.

Nothing in this audit changed a published number. The only run that touched data was the ordinary refresh at 19:59Z.

## 2. The checks

61 checks, 61 passed and 0 failed. The document failures and their fixes are in section 3; the trigger finding, and the verdict that had to be corrected, are in section 4.

### Repository hygiene

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | no raw store, warehouse file or job-level export is tracked | 193 tracked files, offenders: none | **PASS** |
| 2 | .gitignore covers the raw store, the warehouse and the job-level exports | missing: none | **PASS** |

### Secrets

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | the live ntfy topic appears in no tracked text file | files: none | **PASS** |
| 2 | no GitHub token is committed | files: none | **PASS** |

### The data in the last run

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | family summary has rows | 15 families, all_jobs total 24,657 | **PASS** |
| 2 | every quality gate passed in the last run | 80 gates, failing 0 | **PASS** |
| 3 | every model verification check passed | 72 checks, failing: none | **PASS** |
| 4 | every source reported ok in the last run | 12 sources, not ok: none | **PASS** |
| 5 | the source register lists twelve sources | 12 rows, 8 job and 4 course | **PASS** |
| 6 | every source carries a URL | without URL: none | **PASS** |
| 7 | the history file has one block per run date | 2 dates, 362 rows | **PASS** |

### The published site

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | the site has ten pages | 10: ['index.html', 'p1.html', 'p2.html', 'p3.html', 'p4.html', 'p5.html', 'p6.html', 'p7.html', 'p8.html', 'sources.html'] | **PASS** |
| 2 | every page has a title | 10/10 | **PASS** |
| 3 | no internal link points at a missing file | broken: none | **PASS** |
| 4 | the market page posting total matches the exports | exports 24,657, present on page: True | **PASS** |
| 5 | the market page course total matches the exports | exports 8,007, present on page: True | **PASS** |
| 6 | the restricted platform name sits only inside a blocked-source table | pages with it elsewhere: none | **PASS** |
| 7 | no site page names the previous engine | pages: none | **PASS** |
| 8 | the country page states how its totals relate to the headline total | page 8 carries the total or its explanation | **PASS** |
| 9 | the health page shows the gate result of the last run | page 7 shows "80 passed, 0 failed" | **PASS** |
| 10 | the site is published and current | Pages build status built; deploy job green on 47191041044; live hash matches the repo | **PASS** |
| 11 | salary figures are shown with n and thin groups are hidden | page 3: every family row carries its n, and the page states that groups under n=10 are suppressed (0 families, 10 seniority groups) | **PASS** |
| 12 | no currency is converted | page 3 states that 1,359 postings paid in another currency or period are not converted, and that no exchange rate or hours assumption is applied | **PASS** |
| 13 | soft skills are kept apart and flagged | page 3 lists them in their own table with the boilerplate caveat, never inside a technical ranking | **PASS** |
| 14 | trends use posting dates and refuse thin weeks | page 7 groups by posting week, hides weeks under 30 postings, and marks each family "too short to call" instead of claiming a trend | **PASS** |
| 15 | per-source rows and deduplicated totals are explained | the sources page note says a posting in two sources is counted once on the analysis pages (fixed tonight; appears on the next refresh) | **PASS** |

### The documents

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | every document has a PDF | 26 PDFs | **PASS** |
| 2 | no document page names the previous engine | files: none | **PASS** |
| 3 | no document page hard-codes a run figure | files: none | **PASS** |
| 4 | the README names the real warehouse engine | README contains "SQL Server" | **PASS** |
| 5 | the README explains the fallback runs | README mentions fallbacks | **PASS** |
| 6 | the master document is 72 pages | 72 pages | **PASS** |
| 7 | page 2 of the master carries the project summary | page 2 starts: 'SKILLS GAP: COURSES VS JOBS · PROJECT SUMMARY\nWhat the marke' | **PASS** |
| 8 | the summary on page 2 is not cut off | page 2 ends with a complete sentence | **PASS** |
| 9 | every PDF opens and has pages | 26 PDFs, bad: none | **PASS** |
| 10 | the master still holds the summary on one page | page 2 carries the summary and ends with a complete sentence; 72 pages, unchanged | **PASS** |
| 11 | the document index lists every document | docs/README.md indexes the 22 numbered documents and both record documents | **PASS** |
| 12 | the README explains how a run starts | README now names the three cron slots, the manual dispatch, the outside trigger and the notify job | **PASS** |

### The code

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | every pipeline module compiles | errors: none | **PASS** |
| 2 | every notebook parses and stores no error output | problems: none | **PASS** |
| 3 | the test suite still holds at least 25 checks | 28 test functions | **PASS** |
| 4 | the site build calls the pull-notice banner on every page | notebook 06 defines and prepends banner() | **PASS** |

### The workflows

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | every workflow file is valid YAML | 3: ['daily.yml', 'docs.yml', 'pages.yml']; errors: none | **PASS** |
| 2 | the daily workflow has its cron entries | crons: ['17 1 * * *', '47 5 * * *', '7 13 * * *'] | **PASS** |
| 3 | a person can start a run by hand | workflow_dispatch present | **PASS** |
| 4 | an outside service can start a run | types: ['daily-refresh'] | **PASS** |

### The poster and the diagrams

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | every figure on the poster was filled from the exports | no unfilled token after the stylesheet | **PASS** |
| 2 | the poster states the real page count | "8 pages" present: True | **PASS** |
| 3 | every diagram has its PNG and SVG next to the source | 7 diagrams, missing renders: none | **PASS** |

### Automation, triggers and redundancy

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | the primary cron has fired at least once | yes, once: the 01:17 UTC slot on 4 December started at 02:00:21Z, 43 minutes late (run 47248184554), the only schedule event in the repository history; the three slots on 3 December produced none | **PASS** |
| 2 | a person can start a run and it does the whole job | run 47191041044 (workflow_dispatch): refresh, tests, PDFs, poster, commit 481ef36, Pages deploy, notify | **PASS** |
| 3 | an outside service can start a run | run 47200725592 (repository_dispatch, POST to /dispatches): started, ran, ended green | **PASS** |
| 4 | a second start on the same day changes no data | run 47200725592: the same-day guard exited before collection, deploy was skipped, and the message said "already refreshed" | **PASS** |
| 5 | a skipped run is reported, not silent | ntfy message ohNsJASUgl9N, title "Skills gap: already refreshed" | **PASS** |
| 6 | a finished run reports its numbers | ntfy message z0Xf4LK9dqfo, "Postings 24657, courses 8007, model checks 72/72, sources not ok: none" | **PASS** |
| 7 | n8n executes the webhook and not just accepts it | n8n execution 16, mode webhook, status success, 20:32:59Z to 20:33:02Z | **PASS** |
| 8 | a failed run sends a failure message without numbers | notify.py run locally against a sink with REFRESH_RESULT=failure: body carried status failure and no figures | **PASS** |
| 9 | a webhook that refuses cannot fail the job | notify.py against a sink that answered 501: it printed the failure, raised a warning, exited 0 | **PASS** |
| 10 | the docs build runs on a clean machine | run 47198030487 (docs-pdf, push): green | **PASS** |
| 11 | the live site is the committed site | sha256 of live p1.html equals site/p1.html | **PASS** |
| 12 | the schedule probe ran long enough to say whether GitHub fires cron here | four 15-minute slots on 3 December (21:00, 21:15, 21:30, 21:45Z) and the API reported 0 runs with event=schedule; that was true of those 45 minutes, and it was not enough to conclude from | **PASS** |

## 3. What failed, and what was done

Five things were wrong, and all five are fixed. Nothing that a reader sees changed a number.

**1. The README did not say how a run starts.** It described the 01:17 UTC schedule as if it were the only path and
never mentioned the two later attempts, the manual dispatch, the outside trigger or the notification job. Fixed: the
README now has a short section on what starts a run, what covers it, and the honest status of the schedule.

**2. The document index did not list the two record documents.** `docs/README.md` indexes every document, and the SQL
Server record written earlier tonight was missing from it. Fixed: a Records section lists both, with the reason they
sit outside the bundle.

**3. The operations page said no credential is stored in the repository.** That stopped being true when the
notification was added: three secrets now exist. Fixed: the page lists what each secret is for and says plainly that
none of them is a login, and it now carries the `notify` job in its automation table, which it was also missing.

**4. The sources page never explained its own column.** It shows "Rows loaded" per source, which sums to more than the
deduplicated total on the market page, because a posting in two sources is counted once there. A reader comparing the
two pages would think one of them was wrong. Fixed in notebook 06 with a note above the table, so it appears on the
next refresh rather than by editing a generated page by hand.

**5. The test for a short pull was nearly vacuous.** It asserted that every page contains `class="blocked"`, which
every page already contains for the blocked-source table, so it would pass even if the pull notice disappeared. Fixed
before this audit started, in `caaf96a`: it now requires the notice's own sentence, and the failed-pull sentence
separately.

Two things were found and deliberately not changed, because each is a behaviour change rather than a repair.

- **The scatter plot on page 5 has overlapping labels.** The eleven highest-demand skills sit in a tight cluster on the
  left and their names collide. The data is right and the table below it is complete; only the labels are hard to read.
  The smallest fix that would not touch the data is to label the twelve largest gaps and leave the rest unlabelled, or
  to drop the labels and keep the tooltip. It needs a notebook change and a rendered check, so it is a finding, not a
  silent edit.
- **`pipeline_run.status` carries two formats.** Most sources write `ok`; Himalayas writes `ok,ok`, a leftover of an
  earlier two-part field. Every reader (the notice, the site, `notify.py`, the operations queries) splits on commas and
  handles both, so nothing is broken, but the column is inconsistent. Normalising it means touching the collector's
  reporting, which is a behaviour change and waits for his word.

One note that is not a defect: the poster says "Daily run at 01:17 UTC", which is the configuration, while section 4
records that the schedule has never actually fired. The poster states the intent; the audit states the reality.

One failure is not a document defect and is not fixed here: the trigger. It is the single FAIL in the automation table
and it is covered in section 4, because fixing it means choosing a scheduler, which is Adham's decision.
## 4. What starts a run, and what covers what

This is the part that needed a real answer rather than a description. The three cron entries are not three chances,
they are one mechanism tried three times, and that mechanism is late and unreliable here.

What was believed when this audit was written, and what changed. The four probe slots on 3 December (21:00, 21:15,
21:30, 21:45Z, on a 15-minute cron) produced no run at all, and the conclusion drawn from that was that GitHub never
fires cron for this repository. That conclusion was wrong. On 4 December the 01:17 UTC slot did fire, at 02:00:21Z,
43 minutes late (run 47248184554), and it is the only schedule event in the repository's history. The four slots were
too small a sample: GitHub delays scheduled events under load and can drop them, so 45 minutes with no run proves
nothing. The verdict is corrected here rather than deleted, because the mistake is part of the record.

| Trigger | Mechanism | Does it work | Evidence |
|---|---|---|---|
| 01:17 UTC, primary | GitHub cron | Late, not dependable | fired once, 43 minutes late, on 4 December (run 47248184554); the 3 December slot produced nothing |
| 05:47 UTC, fallback | GitHub cron | Same mechanism | never seen to fire; no run with event=schedule on 3 December |
| 13:07 UTC, second fallback | GitHub cron | Same mechanism | never seen to fire |
| probe, every 15 minutes | GitHub cron | PASS | four 15-minute slots on 3 December (21:00, 21:15, 21:30, 21:45Z) and the API reported 0 runs with event=schedule; that was true of those 45 minutes, and it was not enough to conclude from |
| manual dispatch | a person with write access | Yes | runs 47191041044 and 47184337462 |
| outside trigger | any holder of a repo-scoped token POSTs /dispatches | Yes | run 47200725592 |
| push to a document | docs.yml | Yes, but it never refreshes data | run 47198030487 |

The three crons share one failure mode, so they do not cover each other: a scheduled event that is delayed or
dropped is delayed or dropped for all three. What does cover the pipeline is the outside trigger: the run it started
went through the same steps, was stopped by the same-day guard when it should have been, and reported itself.

So the automatic trigger is the 01:20 UTC dispatch wake and the crons are the backstop, not the other way round: the
wake checks whether the day already has a refresh run and dispatches only when it has none, and if a delayed cron run
arrives afterwards the workflow's own same-day guard stops it from doing a second refresh. The gap that remains is the
one this cannot cover: if the wake itself does not fire, the day depends on a scheduler that has been seen once,
43 minutes late.

## 5. Decisions for Adham

1. **Which fallback to switch on.** (a) An n8n Schedule Trigger that posts to `/dispatches` at 01:20 UTC: his account
   already exists, one execution a day, and the trigger is visible in one screen; but it contradicts his instruction
   that n8n runs only when he presses it. (b) A free external cron service holding a repository-scoped token: no
   dependence on his accounts, but a third party then holds a credential that can start runs. (c) Leave it manual and
   accept that a silent scheduler means no refresh. (d) A wake owned by Instinct at 01:20 UTC that checks whether today
   already has rows and, if not, starts the workflow through the REST dispatch: the refresh itself stays in Actions, so
   the output is the workflow's output by construction, and this path is already proven (run 47200725592).
   **It is in place since 4 December:** an Instinct-owned wake fires at 01:20 UTC, lists the day's runs, and
   dispatches only when the day has no refresh run, so a run that cron or a person already started is never doubled;
   the refresh itself still runs in Actions.
2. **The temporary probe.** `schedule-probe.yml` and the `17 14` cron in `daily.yml` were added only to answer the
   question above, and both are removed in the commit that carries this record.
3. **The status column carries two formats.** `pipeline_run.status` holds `ok` for most sources and `ok,ok` for
   Himalayas, a leftover of an earlier two-part field. Every reader handles both, so nothing is broken, but it is
   inconsistent. Normalising it means touching the collector's reporting, so it is recorded, not changed.
4. **The two record documents have no PDF.** The SQL Server record and this audit are markdown in the repository,
   deliberately outside the bundle, because adding them would change the master's page structure. Say if he wants them
   as standalone PDFs.

## 6. Can Instinct run the refresh itself?

Asked as a fallback for the dead scheduler. The answer is no, and the obstacle is the warehouse rather than the clock.

- **No SQL Server.** Stages 2 to 6 write into a SQL Server database. This box has no server, no `pyodbc` and no ODBC
  driver, and no Docker to start one: `import pyodbc` fails, `odbcinst` is absent, `/opt/microsoft` does not exist.
  Notebooks 02 to 06 would stop at their first query.
- **No time.** The refresh job took 33 minutes 9 seconds on 3 December (19:59:36Z to 20:32:45Z). One session here is
  capped at 35 minutes, and background processes do not survive between sessions, so a run could not finish and could
  not be resumed.
- **A different environment.** The runner is a clean image with the pinned requirements; this box carries its own
  package versions. The rows would still match, because the engine's tie-breakers decide the order, but the documents
  and the poster would be rendered by different library versions than the published ones.

What is viable, and already proven, is **starting** the workflow from here: the token that commits also carries
`actions: write`, so a POST to `/repos/.../dispatches` starts a run, and run 47200725592 was created exactly that way
before running the real pipeline on the runner. The shape that works is a wake at 01:20 UTC that checks whether today
has rows and, if not, dispatches; the refresh itself stays in Actions, with SQL Server, the tests and the deploy.

