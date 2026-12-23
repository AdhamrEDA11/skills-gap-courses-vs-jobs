[![The cover of the Skills Gap case study](images/00-cover.png)](docs/case-study.pdf)

**[Read the case study (PDF)](docs/case-study.pdf)** · 7 pages, written for the 9 December 2026 run, with the pipeline, the numbers and the limits. The site is the current run; this PDF is a dated edition.

# Skills Gap: Courses vs Jobs

Which skills appear in sampled job postings, and how often do collected course items mention them? Page 5 compares skills across the sample and within role families.

**Free-course comparison.** The first section of [page 5](site/p5.html#free-gap) counts distinct items mentioning a skill with `stg_course.is_free = 1` and divides by all items with that flag. That includes free items with no matched skill. Microsoft Learn and freeCodeCamp are classified at source level. A mention does not establish teaching depth or guarantee free certification. For each skill with at least 30 postings in scope, the index divides demand share by the larger of the free supply share and 0.5%. Soft skills are excluded from these rankings.

**Power BI dates.** Use a single-select list of `Date[Date]` filtered to `Date[Is Available] = True`. Show `[Snapshot Status]` next to it. Clear the selection to use the latest common run. The calendar stays continuous for time intelligence. The selectable dates are the intersection of the stored tables and the course archives, so the detail retention window limits the history. A missing date is never replaced with a different run.

**Free gap measures.** Use `dim_skill[skill]` and optionally `dim_role_family[role_family]` with Free Gap Items, Free Gap Base, Free Gap Supply and Free Gap Index. The model subtracts the selected day's paid keys from that day's distinct matched keys and reconciles the free count with the archived provider totals. The original Gap Index retains the full catalog, including paid items.

**The dashboard:** [`dashboard/`](dashboard/) holds this project's report as a PDF you can open without Power BI (`Skills-Gap-Dashboard.pdf`), and the model source the Power BI files are built from.

**All figures below are from the run of 23 December 2026** (published data generated 2026-12-23T03:18Z). The project is live, so the next run will move them; that date is how to tell whether what you are reading is the current run or an earlier one.

- Live site: https://adhamreda11.github.io/skills-gap-courses-vs-jobs/
- Repo: https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs

The data is one slice of the market (remote-first and European job APIs plus a curated list of employer career boards, catalogs weighted toward technical subjects). Limits are stated on every page and in `docs/analysis-design/02_target_question.md`. Every fact keeps its source name and URL. Nothing is invented, estimated or currency-converted.

## Folder map
```
README.md
requirements.txt            8 packages: pandas, nbformat, nbclient, ipykernel, markdown, weasyprint, cairosvg, pyodbc
SOURCES-AND-TERMS.md        the terms of every source read, and what may be republished
images/                     00-cover.png, the cover of the case study
notebooks/                  the pipeline logic, numbered, with outputs
  01_collect  02_clean_load  03_skills  04_quality_gates  05_marts  06_site_and_docs
sql/
  schema/                   tables (raw, dimensions, staging, facts, operations)
  views/                    v_job_current, v_job_skill, v_course_skill
  marts/                    twelve marts (skill, family and country gaps and summaries, country reach and coverage, job mix,
                            source mixes) plus the role-family, region and catalog dimension loads
reference/                  skill_dictionary.csv, role_families.csv, mined_skill_review.csv, column_descriptions.csv (dictionary and rules);
                            country_lookup.csv, place_lookup.csv, location_phrases.csv, country_continent.csv, world_countries.json (countries);
                            employment_type_dim.csv, employment_type_rules.csv, work_mode_dim.csv (employment fields); employers.csv (curated employer list);
                            model_contract.json (the model the exports must match)
data/
  exports/                  CSVs the publisher reads, rebuilt by every run and not committed; Power BI reads the
                            committed data/published and data/history files over the Web connector, not the Sheet,
                            which is a mirror kept for reading; job-level files are never published
  history/                  skill_daily.csv, one set of rows per run
site/                       the one static site (GitHub Pages deploys this folder)
dashboard/                  measures.dax, build-guide.md (Power BI, not run in Desktop)
pipeline/                   run.py (runs the notebooks in order), wh.py (the SQL Server warehouse), geo.py, normalise.py and
                            dedupe.py (country, field and duplicate rules), export_types.py and model_rels.py (the export contract
                            and the model's relationships), verify_model.py and model_guard.py (the two model checks), notices.py
                            and notify.py (the pull notice and the run alert), watchdog.py (the scheduler backstop), build_docs.py, build_master.py, build_load_docs.py,
                            build_page1_numbers.py, build_diagrams.py, build_drawio.py, build_model_diagram.py,
                            build_pipeline_canvas.py, build_poster.py, build_powerbi.py, render_model1.py, render_model_full.py,
                            measures_lib.py, measure_values.py, powerbi_kit.py (documents, diagrams and Power BI)
docs/
  README.md                 index of the documents, one line each
  case-study.pdf            the written case study, 7 pages, written for the 9 December 2026 run and not rebuilt by the pipeline
  project/                   00 summary to 11 operations (definition, requirements, KPIs, glossary)
  analysis-design/          01 system concept, 02 target question, 03 source register, 04 dashboard pages,
                            05 architecture, 06 data model
  phases/                   01 phase plan, 02 phase write-ups, 03 quality gate results (generated)
  audit/                    the full audit of 3 December 2026 and the evidence behind it
  *.md                      the Power BI and SQL Server documents, and the page 1 numbers (generated)
  reference/                data_dictionary.md, generated from the real columns
  assets/                   docs.css (the design shared by every PDF), flow.svg, the figures, and the pipeline canvas
  pdf/                      every document as a PDF, plus the combined bundle (generated)
poster/                     poster.html, .png, .pdf (rebuilt by the daily run with pipeline/build_poster.py)
scheduling/                 automation notes, optional n8n trigger
tests/ 102 distinct plain-script tests named by the daily workflow.
                            Each file runs on its own, and the workflow names every one: test_pipeline on its own
                            line, the rest in one loop. A test that is not named there never runs, which is how two
                            of them went unrun until 10 December 2026.
.github/workflows/          daily.yml (refresh), pages.yml (deploy), docs.yml (PDF build check)
```
`data/raw.db` is rebuilt by every run and git-ignored, and the SQL Server warehouse lives only inside the run, because the job APIs do not allow republishing postings.

## Notebooks and automation
The logic lives in the notebooks, one per stage, with markdown before each step and real outputs saved. `pipeline/run.py` executes them in order with nbclient (`python pipeline/run.py` for all, `python pipeline/run.py 3 5` for a range). The GitHub Actions workflow `daily.yml` runs that entry point every day from 00:17 UTC with no one at the keyboard, then the tests, then a first commit with the day's history, then the document PDFs and the poster on Monday or on a manual run, then a second commit with the refreshed site, notebooks and dashboard, then `pages.yml` publishes `site/`. A failed quality gate raises inside notebook 04, and a failed model check raises inside notebook 05: `pipeline/verify_model.py` checks the warehouse, then `pipeline/model_guard.py` checks the exported files as the last step, so the run stops before anything is published.

### How a run starts, and what covers it

`daily.yml` asks for six runs, at 00:17, 01:17, 02:17, 03:47, 05:47 and 13:07 UTC. A second workflow, `watchdog.yml`, fires every second hour and dispatches `daily.yml` itself when the day has no run that succeeded or is still going, then posts one note to the same ntfy topic; it exists because GitHub's scheduler drops and delays cron fires. Each attempt exits early when
the day is already in the history, so an extra start costs seconds and changes nothing. A run can also be started by
hand from the Actions tab, with `force` set to refresh even when today is already loaded, or by any service that posts a
`daily-refresh` repository dispatch with a token; that is the path an outside scheduler would use, and it is proven.
After every run, whatever its result, the `notify` job posts the outcome straight to the ntfy topic held in the
`NTFY_TOPIC` secret, and ntfy sends one message to the phone. Until 4 December this went through an n8n webhook; it was
removed because the n8n Cloud trial expires about 16 December and would have taken the alerts with it.

One case is left, and it is not the watchdog's: if GitHub drops every daily slot and every watchdog fire too, nothing on
GitHub runs and nothing on GitHub can report it. That case is covered from outside. An external reader, not on GitHub and
not depending on its scheduler, reads the published run once a day and asks whether the day fired at all, so a total
silence is noticed by something the scheduler cannot silence. The two belong together: the watchdog covers a dropped
slot, the external reader covers a dropped day.

Every push to main also runs the daily run's data tests on the commit itself (`commit-tests.yml`, through
`pipeline/commit_tests.py`). The list is read out of `daily.yml`, so the two cannot drift. A test that needs this run's
exports or the warehouse cannot answer on a fresh clone: it is reported as not run, with its reason, and is never counted
as a pass. A test that runs and fails turns the job red, which is how a commit that broke the next morning's run is
named in minutes rather than at 01:17 UTC.

Honest status: GitHub's scheduler does fire this workflow, but late and not at the minute asked for. On 4 December the
01:17 and 05:47 UTC slots produced three scheduled runs, at 02:00, 06:23 and 08:17 UTC, and no scheduled run arrived at
all before that day. A cron fire therefore cannot be relied on for a particular minute, which is why the slots are a
backstop and not the only trigger. The audit record in
[`docs/audit/2026-12-03-full-audit.md`](docs/audit/2026-12-03-full-audit.md) holds the evidence and the options for a
fallback scheduler.

## Recomputing a run from its raw snapshot

The landing store, `data/raw.db`, is git-ignored and rebuilt by every run, so a clone has none. Since 10 December 2026
every run archives it: `pipeline/raw_snapshot.py` copies the store with SQLite's backup API, gzips it, encrypts it with
the `JOB_RAW_KEY` secret, and writes it beside a manifest holding the plaintext sha256, the byte sizes, the rows per
source and the pull log's statuses for the day. Each snapshot is a release asset tagged `raw-<run_date>-<run_id>`, so it
outlives the 90-day workflow artifact window and costs the repository nothing; the same file is also an artifact named
`raw-snapshot-<run_id>`.

Get one, check it, and recompute from it:

```
gh release download raw-2026-12-11-<run_id> --pattern '*.enc' --pattern '*.json'
export JOB_RAW_KEY=...                      # the repository secret; without it the archive cannot be read
python pipeline/raw_snapshot.py --verify 2026-12-11.db.gz.enc --out /tmp/restore
cp /tmp/restore/2026-12-11.db.gz.enc-restored.db data/raw.db   # the verify step prints the restored path
python pipeline/job_store_load.py           # replay the store from the raw day
```

`--verify` decrypts, recomputes the plaintext sha256 and refuses a file that does not match the manifest, so a restore
proves it got the store that was archived rather than hoping.

**What is not recoverable, plainly.** Every run up to and including 10 December 2026 has no landing-layer snapshot: the
raw payloads were deleted with the runner. The 5 December collect-retry folders do not help, because the raw table in
them is empty and their pull log records a blocked source and a 429 stop. What survives for those runs is the model
layer (`data/history`, `data/published`) and, where `JOB_RAW_KEY` was set, the encrypted parsed job day; neither can
show an ingestion error, because both are downstream of it. From the first run that carries a snapshot onward the raw
day is recoverable, and that is the run a recompute check has to start from. Until a snapshot has been restored and its
recompute matched the published figures, treat the pipeline as internally consistent and not yet independently
verifiable.

## Run it
```
pip install -r requirements.txt
python pipeline/run.py       # about 15 to 30 min: collection is rate-limited; ends with the model checks
python tests/test_pipeline.py
python tests/test_model_guard.py   # the exports against reference/model_contract.json
python pipeline/build_docs.py   # PDFs for every document (needs markdown and weasyprint)
```

## Check the numbers without running anything
The model's measures are recomputed independently from the committed data, so a clone can check them with no collector,
no database and no network:
```
python pipeline/measure_audit.py   # every batch, each with its count, then the total
python pipeline/model_guard.py     # the model's structure, relationships and keys
```
The audit reads `data/history`, `data/published`, `dashboard/measures.dax` and `dashboard/model.bim`, all committed. It
prints one line per batch and a total, and it names any batch it could not run instead of skipping it quietly: from a
clean clone, batch 7 (Published Courses Teaching Nothing) reports NOT RUN because that one measure needs the run's own
course export, which is not committed. With a run's exports in place it runs, and the total is one higher. A
disagreement exits non-zero.
Job data comes from Himalayas, Arbeitnow, Jobicy, Remote OK and Remotive, and from the Greenhouse, Lever and Ashby career boards of a curated employer list; follow each one's attribution terms (see site/sources.html).

---

Code in this repository is [MIT licensed](LICENSE). The written documents and images are © 2026 Adham Reda.
