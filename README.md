# Skills Gap: Courses vs Jobs

What jobs across the market ask for, against what free online courses teach, per role family.

- Live site: https://adhamreda11.github.io/skills-gap-courses-vs-jobs/
- Repo: https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs

The data is one slice of the market (remote-first and European job APIs plus a curated list of employer career boards, technical-heavy free catalogs). Limits are stated on every page and in `docs/analysis-design/01_target_question.md`. Every fact keeps its source name and URL. Nothing is invented, estimated or currency-converted.

## Folder map
```
README.md
requirements.txt            pandas, nbformat, nbclient, ipykernel, markdown, weasyprint
pipeline/run.py             thin entry point: runs the notebooks in order (what automation calls)
notebooks/                  the pipeline logic, numbered, with outputs
  01_collect  02_clean_load  03_skills  04_quality_gates  05_marts  06_site_and_docs
sql/
  schema/                   tables (raw, dimensions, staging, facts, operations)
  views/                    v_job_current, v_job_skill, v_course_skill
  marts/                    mart_skill_gap, mart_family_summary, mart_family_skill_gap
reference/                  skill_dictionary.csv, role_families.csv, country_lookup.csv, place_lookup.csv, location_phrases.csv, mined_skill_review.csv, column_descriptions.csv
data/
  exports/                  CSVs for Power BI (job-level files are not published)
  history/                  skill_daily.csv, one set of rows per run
site/                       the one static site (GitHub Pages deploys this folder)
dashboard/                  measures.dax, build-guide.md (Power BI, not run in Desktop)
docs/
  README.md                 index of the documents, one line each
  analysis-design/          01 system concept, 02 target question, 03 source register, 04 dashboard pages,
                            05 architecture, 06 data model
  phases/                   01 phase plan, 02 phase write-ups, 03 quality gate results (generated)
  reference/                data_dictionary.md, generated from the real columns
  assets/                   docs.css (the design shared by every PDF), flow.svg (the system diagram)
  pdf/                      every document as a PDF, plus the combined bundle (generated)
pipeline/build_docs.py      builds the PDFs from the markdown
poster/                     poster.html, .png, .pdf
scheduling/                 automation notes, optional n8n trigger
tests/                      test_pipeline.py
.github/workflows/          daily.yml (refresh), pages.yml (deploy)
```
`data/raw.db` and `data/warehouse.db` are rebuilt by every run and git-ignored, because the job APIs do not allow republishing postings.

## Notebooks and automation
The logic lives in the notebooks, one per stage, with markdown before each step and real outputs saved. `pipeline/run.py` executes them in order with nbclient (`python pipeline/run.py` for all, `python pipeline/run.py 3 5` for a range). The GitHub Actions workflow `daily.yml` runs that entry point every day at 01:17 UTC with no one at the keyboard, then the tests, then the document PDFs, then commits the refreshed notebooks, site, docs, exports and history, then `pages.yml` publishes `site/`. A failed quality gate raises inside notebook 04, so the run stops before anything is published.

## Run it
```
pip install -r requirements.txt
python pipeline/run.py       # about 15 to 30 min: collection is rate-limited
python tests/test_pipeline.py
python pipeline/build_docs.py   # PDFs for every document (needs markdown and weasyprint)
```
Job data comes from Himalayas, Arbeitnow, Jobicy, Remote OK and Remotive, and from the Greenhouse, Lever and Ashby career boards of a curated employer list; follow each one's attribution terms (see site/sources.html).
