<img src="images/readme-hero-v13.png" alt="Skills Gap: Courses vs Jobs — a data project: pipeline, warehouse and dashboard">

<p align="center"><a href="https://adhamreda11.github.io/skills-gap-courses-vs-jobs/Dashboard/Skills-Gap-Interactive.html"><img src="images/readme-dashboard-button.png" alt="Open the live dashboard" width="300"></a></p>

# Skills Gap: Courses vs Jobs

**[System Analysis & Design (PDF)](Analysis-and-Design/Skills-Gap-System-Analysis-and-Design.pdf)** — the full design of the system behind this project: requirements, use cases, data flow and model, interface design, rules, tests and operations.

Which skills do sampled job postings mention, and how often do course listings mention them? [The live dashboard](https://adhamreda11.github.io/skills-gap-courses-vs-jobs/Dashboard/Skills-Gap-Interactive.html) ranks the gaps across the market and by role family. It shows a free-only comparison first and keeps the full catalog comparison, including paid items. Each free supply share counts distinct free listings with the skill over all listings classified as free, including those without a skill match. Microsoft Learn and freeCodeCamp are classified at source level.


[The site](https://adhamreda11.github.io/skills-gap-courses-vs-jobs/) · [The case study (PDF)](docs/case-study.pdf) · [Every document](docs/README.md)

| | | |
|---|---|---|
| **Live dashboard** | **The written record** | **The data** |
| The current run, page by page: market, families, skills, courses, gaps, paths, trends, countries. | The question, the analysis and design, the build record and the reference, as PDFs built from the markdown in this repository. | Public job APIs, employer career boards and public course catalogs, each read through its own interface and its own terms. |

## What it answers

- **For a learner:** which skills a role family actually asks for, and which free courses cover the most of them.
- **For a curriculum designer:** where demand is high and free supply is thin, and which skills nothing in the catalogs teaches.
- **For an analyst:** every figure traced back to the source row, the transformation and the gate that let it through.

## How it works

The pipeline runs in numbered notebooks, one per stage, and every stage writes a store the next one reads.

| Stage | What it does | What it writes |
|---|---|---|
| Collect | Reads each public source through its own interface, at a polite rate, and keeps every raw response | the landing store |
| Clean and load | Turns raw responses into common shapes, assigns role families, resolves countries | staging tables and dimensions |
| Skills | Matches both sides against one skill dictionary | the two skill bridges |
| Gates | Checks the warehouse before anything is published; a failed gate stops the run | the gate results |
| Marts | Builds the marts the pages and the model read | the marts and the daily history |
| Site and documents | Writes the pages, the exports and the documents from the same run | the site, the exports, the PDFs |

Automation is a scheduled workflow: it runs the notebooks, the tests, the model checks and the documents, commits the refreshed site and history, and publishes the pages. Nothing on the published surface is typed by hand; every page and every document is generated from the run that produced it.

The daily summary compares each role family's share of unfiltered postings with the previous stored run. A change of at least two percentage points prompts review without blocking publication. The run notification names collectors and individual employer boards that fail on consecutive attempts. Skipped refreshes do not count.

The skills notebook ranks unmatched phrases by distinct postings after excluding terms already reviewed. Decisions are recorded in [the review log](reference/mined_skill_review.csv).

## What it cannot say

It measures what postings state and what catalogs list. It cannot say whether a course is any good, whether a learner will be hired, or what the market pays in one currency. The sample is a slice of the market, not the market: remote-first and European-weighted boards plus a curated list of employer career boards, mostly technology companies. Salary is stated by a minority of postings and is never converted. Each limit is described, with how to read it, in [the assumptions and limitations](docs/project/09_assumptions_limitations.md).

## Documents

Every document is markdown in the repository and a PDF built from it: the project definition, the build record and the reference in [`docs/`](docs/), and the analysis and design set in [`Analysis-and-Design/`](Analysis-and-Design/) beside its diagrams and the master PDF. The case study is the short version; the project set is the full record.

| Document | What it covers |
|---|---|
| [Case study](docs/case-study.pdf) | The project end to end, written for a reader who wants the whole picture in one sitting |
| [Project definition](docs/project/00_summary.md) | The question, the scope, the requirements, the plan and how a run is operated |
| [Analysis and design](Analysis-and-Design/01_system_concept.md) | What the system answers, where each fact comes from, how it is built and modelled |
| [Build record](docs/phases/01_phase_plan.md) | The phases, what each one produced, and what the quality gates check |
| [Reference](docs/reference/data_dictionary.md) | The warehouse tables and columns, and the meaning of every field |
| [Poster](poster/poster.pdf) | The project on one page, drawn from the same run |

The documents state no figures on purpose: the dashboard and the published JSON carry the current run, and a figure typed into a document is a figure that goes stale.

## Run it

```bash
pip install -r requirements.txt
python pipeline/ops/run.py        # collect, clean, match, gate, marts, site and documents
python tests/test_pipeline.py # the pipeline tests
python pipeline/docs/build_docs.py # the document PDFs, from the markdown
```

The pipeline needs Python and the packages in `requirements.txt`; the document build also needs the pango libraries that WeasyPrint draws with. A full run is rate-limited by the sources and takes a while; the site is rebuilt from the warehouse at the end.

## Repository layout

```
notebooks/            the pipeline, one notebook per stage, with outputs
pipeline/             the entry point, the builders and the checks
sql/                  schema, views and marts
reference/            the dictionaries, rules and lookups the pipeline reads
site/                 the static site GitHub Pages deploys
docs/                 the project definition, the build record and the reference, as markdown
Analysis-and-Design/  the analysis and design documents, their diagrams and the master PDF
images/               the images the README uses
tests/                the tests the daily workflow runs
.github/              the workflows: refresh, deploy, documents
data/                 published aggregates and the daily history (job-level files are never committed)
```

## Sources and terms

Job data comes from public job-board APIs and a curated [employer list](reference/employers.csv). The Lever feeds include construction and aerospace employers with on-site roles. The sample remains skewed toward remote work. Course data comes from public catalogs. Each source is read only through an interface its terms allow, every row keeps its source name and URL, and job-level postings are never republished. What each source allows is recorded in [SOURCES-AND-TERMS.md](SOURCES-AND-TERMS.md) and on [the sources page](https://adhamreda11.github.io/skills-gap-courses-vs-jobs/sources.html).

---

Code in this repository is [MIT licensed](LICENSE). The written documents and images are © 2026 Adham Reda.
