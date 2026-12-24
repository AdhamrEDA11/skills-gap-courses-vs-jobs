# Project documentation

> Index of every document: what it covers, the markdown that owns it, and its PDF.

The terms of every source read, and what may be republished, are in [SOURCES-AND-TERMS.md](../SOURCES-AND-TERMS.md).

The markdown is the source of truth. `pipeline/build_docs.py` reads it and writes `pdf/<document>.pdf` for each one, plus the combined `pdf/Skills-Gap-Project-Docs.pdf`. `pipeline/build_master.py` assembles the same text into the one document to hand to a reader: **`pdf/Analysis-and-Design.pdf`**, cover, one dashboard page with the headline figures and the data flow diagram, the project summary in prose, one contents page, then the four parts with a divider page each. Its page count follows the content: the build neither pads nor trims to reach a fixed number, and page 2 stays the single project summary page. The cover and the dashboard page are drawn by `build_master.py` from the warehouse when it is present, else from `data/exports`, so the master always describes the same run as the site; a committed snapshot is used only when neither exists. The hand-written numbers in the markdown stay a dated narrative. The UML and data-flow diagrams live in `analysis-design/diagrams/` as `.drawio`, `.svg` and `.png`, built by `pipeline/build_drawio.py`; the documents embed the PNGs. Every document uses the same structure and the same design (`assets/docs.css`): a thin accent rule, the group and document number, the title, one line of purpose, numbered sections, and one thin running header line on the pages after the first.

## 1. Project definition

| # | Document | What it covers | Markdown | PDF |
|---|---|---|---|---|
| 0 | Project summary | One page: the question, the key numbers of the last run, what it found, how it is produced, and what it cannot say. | [md](project/00_summary.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/00_summary.pdf) |
| 1 | Introduction | The problem, why it matters, the objective, the reader, and the evidence base of the last run. | [md](project/01_introduction.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/01_introduction.pdf) |
| 2 | Scope | What is in, what is out with the reason for each, the four boundary rules, and the scope decisions that could go the other way. | [md](project/02_scope.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/02_scope.pdf) |
| 3 | Stakeholders | Who the project serves, the question each arrives with, where each is answered, and what each must not expect. | [md](project/03_stakeholders.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/03_stakeholders.pdf) |
| 4 | Requirements | 23 functional and 11 non-functional requirements, each with the gate or test that checks it, and the traceability chain. | [md](project/04_requirements.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/04_requirements.pdf) |
| 5 | Methodology | The six stages, what each guarantees, the definition of every measure, and why each design choice was made. | [md](project/05_methodology.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/05_methodology.pdf) |
| 6 | Planning | Work breakdown, milestones with their evidence, effort as delivered artifacts, the schedule as it runs, and an 11-risk register. | [md](project/06_planning.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/06_planning.pdf) |
| 7 | Source mapping | Every source field, the staging column it lands in and the rule applied, per source, plus derived columns and every dropped record. | [md](project/07_source_mapping.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/07_source_mapping.pdf) |
| 8 | KPIs and success measures | 19 measures with their last-run values, twelve success criteria, and what is deliberately not a measure. | [md](project/08_kpis.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/08_kpis.pdf) |
| 9 | Assumptions and limitations | Ten assumptions, fourteen limitations each with its measured size, and the claims the data cannot support. | [md](project/09_assumptions_limitations.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/09_assumptions_limitations.pdf) |
| 10 | Glossary | The 45 terms a reader needs, in four groups. | [md](project/10_glossary.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/10_glossary.pdf) |
| 11 | Operations | Commands, run order, post-run checks, failures and recovery, how to change a rule, and the automation. | [md](project/11_operations.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/11_operations.pdf) |

## 2. Analysis and design

| # | Document | What it covers | Markdown | PDF |
|---|---|---|---|---|
| 1 | System concept | The whole system on one page: a diagram of the sources, the stages, the warehouse, the marts, the outputs and the automation, with a legend and a short explanation. | [md](analysis-design/01_system_concept.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/01_system_concept.pdf) |
| 2 | Target question | The question, who uses the answer, the sub-questions and where each is answered, definitions, honest limits. | [md](analysis-design/02_target_question.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/02_target_question.pdf) |
| 3 | Source register | Every job source and course catalog that was probed, what was found, the terms that apply, the decision, the rules the collectors follow. | [md](analysis-design/03_source_register.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/03_source_register.pdf) |
| 4 | Dashboard pages | The eight pages: the question each answers, its visuals, the data behind it and the measures. | [md](analysis-design/04_dashboard_pages.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/04_dashboard_pages.pdf) |
| 5 | Architecture | How data moves from the public sources to the site: stages, notebooks, quality gates, design decisions and risks. | [md](analysis-design/05_architecture.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/05_architecture.pdf) |
| 6 | Data model | Tables, relationships, grain, keys, definitions and naming rules of the SQL Server warehouse. | [md](analysis-design/06_data_model.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/06_data_model.pdf) |

## 3. Build phases

| # | Document | What it covers | Markdown | PDF |
|---|---|---|---|---|
| 1 | Phase plan | The build phases in order, what each produces, which notebook or file owns it and how it is checked. | [md](phases/01_phase_plan.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/01_phase_plan.pdf) |
| 2 | Phase write-ups | What each phase did, how it works and how it was checked. | [md](phases/02_phase_writeups.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/02_phase_writeups.pdf) |
| 3 | Quality gate results | The result of every gate in the last pipeline run; a failed gate stops the run before anything is published. Generated by notebook 06. | [md](phases/03_quality_gate_results.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/03_quality_gate_results.pdf) |

## 4. Reference

| Document | What it covers | Markdown | PDF |
|---|---|---|---|
| Data dictionary | Every table and view of the warehouse with its columns, types and meaning, generated from the live database. | [md](reference/data_dictionary.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/data_dictionary.pdf) |

## 5. Rebuilding

```
pip install -r requirements.txt     # markdown and weasyprint are needed for the PDFs
python pipeline/build_docs.py       # rebuild the PDFs whose markdown or style changed, refresh each contents block
python pipeline/build_docs.py --force   # rebuild every PDF
python pipeline/build_master.py         # rebuild the one-document master, docs/pdf/Analysis-and-Design.pdf
python pipeline/build_drawio.py         # rebuild the diagrams in analysis-design/diagrams/
python pipeline/build_powerbi.py        # rebuild both Power BI PDFs, the seven page designs and dashboard/measures.dax
```

Two Power BI documents, both standalone and deliberately not in the bundle or the master. The build guide, [pdf/Power-BI-Dashboard.pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Power-BI-Dashboard.pdf), is the instruction set for rebuilding the eight-page report in Power BI Desktop: the design system, the model, every visual with the field in each well, the filters and the build order, with a full-page design of each page. Its source is [Power-BI-Dashboard.md](Power-BI-Dashboard.md) and the page designs are in `assets/powerbi/`. The measure library, [pdf/DAX-Measures.pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/DAX-Measures.pdf), holds every measure as DAX in one query that can be run once in DAX query view and saved to a table named `Measures`; it is generated from `pipeline/measures_lib.py`, which also writes `dashboard/measures.dax`.

Five further Power BI documents sit alongside those two, each with its PDF:

| Document | What it covers | Markdown | PDF |
|---|---|---|---|
| Dashboard page spec | The eight pages as dashboard pages: the question each answers, the visuals with the field or measure in each well, and three insights each, with numbers from the 10 December 2026 run. | [md](Dashboard-Page-Spec.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Dashboard-Page-Spec.pdf) |
| Load the model into Power BI | Loading all 33 tables from the public repository over the Web connector, one CSV link per table, and setting the 51 relationships. | [md](Power-BI-Sheet-Load.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Power-BI-Sheet-Load.pdf) |
| Page 1 build steps | Building the Overview page in Power BI Desktop to match `overview.png`, with the EVALUATE check query and the values of the last run's exports. | [md](Page1-Build-Steps.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Page1-Build-Steps.pdf) |
| Page 1 numbers | Every figure on the Overview page with the measure behind it and the value, generated by `pipeline/build_page1_numbers.py` from the exports of the last run. | [dashboard](https://adhamreda11.github.io/skills-gap-courses-vs-jobs/Dashboard/Skills-Gap-Interactive.html) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Page1-Numbers.pdf) |
| Slicer map | Which slicer reaches which number, checked against the 51 relationships and the last run's exports. | [md](Model-Slicers.md) | [pdf](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/Model-Slicers.pdf) |

`build_docs.py` refreshes the contents list between `<!-- toc -->` markers in each markdown file, then builds the PDFs from the same text, so the two cannot disagree. Every document opens with the same slim header and carries no contents box of its own; the only contents page is in the bundle and in the master. Figures are the draw.io set in `analysis-design/diagrams/` plus the SVGs in `assets/` (including the pipeline canvas, built by `pipeline/build_pipeline_canvas.py`) for the figures the set does not cover. The two generated documents (`phases/03_quality_gate_results.md`, `reference/data_dictionary.md`) are written by notebook 06 from the live warehouse; edit the notebook, not those files. `daily.yml` builds the PDFs after the tests on every refresh, so the committed PDFs match the committed markdown.

## 6. Records

Two documents record how the system was built and how it was checked. They are kept as markdown in the repository and are deliberately not in the bundle or the master: they are dated records, not parts of the reader's document, and adding them would change the page structure the master is built around.

| Document | What it covers | Markdown |
|---|---|---|
| SQL Server warehouse, automation and notifications | What changed on 3 December and why, how the warehouse, the run and the notification chain work, the proof, the known limits and the housekeeping still open. | [md](sql-server-and-automation.md) |
| Full audit, 3 December 2026 | Every check run against the repository, the data, the site, the documents and the automation, with the evidence for each and what was done about anything that failed. | [md](audit/2026-12-03-full-audit.md) |
