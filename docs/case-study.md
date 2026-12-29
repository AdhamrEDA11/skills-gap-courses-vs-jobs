# Case study

> A pipeline that reads public job postings and free course catalogs, matches both sides against one skill dictionary, and publishes the gap between what the market asks for and what free learning teaches.

## The question

Someone deciding what to learn, and someone deciding what to teach, face the same missing answer. Job postings state what a role needs. Free course catalogs state what a course teaches. Neither states the difference, and the difference is the decision.

The project measures one question, for every role family: which skills do postings ask for, how much of that demand does free course supply cover, and which courses close the most of it. Both sides are measured from public sources rather than asserted, joined through one dictionary, and published with the posting count beside every share.

## Why the gap is the decision

The gap is not uniform, and a learner who assumes it is spends months in the wrong place. Three results show why the measurement is worth doing.

| Finding | What it shows | What it means for a decision |
|---|---|---|
| Demand is concentrated in a few families | Software, sales, marketing and data carry most of the postings in this sample | A catalog built for "tech" misses most of the market |
| Supply is thinner than demand for the same skill | Communication is named in a large share of postings and taught by a very small share of courses | The most asked-for skills are the least taught |
| Some families are nearly unserved | In healthcare, clinical and patient care is named in most of that family's postings and in almost no course | A gap index far above the one for the top skill overall |

The third row also shows the limit. A large gap can mean the market wants it and the free catalogs do not teach it, or that the family is thinly sampled. The project keeps both readings available instead of collapsing them, which is why every table carries its posting count beside its share.

## What the pipeline does

Every run starts from public interfaces and ends at a published page, and no step in between is done by hand.

| Stage | What it does |
|---|---|
| Collect | Reads each public source through its own interface, at a polite rate, and keeps every raw response with the URL it came from |
| Clean and load | Turns raw responses into common shapes, assigns a role family to every posting, resolves a country from the location text |
| Skills | Matches both sides against one dictionary of alias patterns, so a skill is the same object on the demand side and the supply side |
| Gates | Checks the warehouse before anything is published: row counts, duplicates, dates, salary bounds, family coverage, provenance, country fields |
| Marts | Builds the marts the pages and the Power BI model read, plus the daily history block |
| Site and documents | Writes the pages, the exports and the documents from the same run |

A failed gate stops the run before anything is published, and a model check runs after the marts so a key, a reference or a total that disagrees stops the run too. The published surface is never edited by hand: every page and every document is generated from the run that produced it.

## What the dashboard shows

The dashboard is the project's front door: one interactive page, opened from the site's own front page. Each view answers one question, and each is built from a mart rather than from a spreadsheet.

| View | Question it answers |
|---|---|
| Overview | How big are the two sides, and what are the limits? |
| Role families | Which families hire the most? |
| Skills & pay | Which skills are asked for most, and what is paid where a salary is stated? |
| Course supply | What do free courses teach? |
| Skill gaps | Which skills are under-served, and which are oversupplied? |
| Paths | For each family, which courses cover the most required skills with the fewest courses? |
| Trends | How does the picture move by posting date, and can the data be trusted? |
| Geography | Where are postings placed, how much of the total is not placed, and which skills lead in the larger countries? |

A reader can move between the views and the written record: the dashboard carries the current figures, the documents carry the definitions, the rules and the limits behind them.

## How a figure can be traced

Every published figure is dated by its run and can be re-derived. A row in a staging table carries its source name and source URL. A skill match carries the dictionary entry it matched. A share in a mart is a ratio of two counted integers, and the posting count behind it is in the same table. A gate records the check that let the row through, and the run's own log records what each source returned.

That chain is the reason the project can be reviewed rather than believed: a reader can open any number on any page and follow it back to the source row, the transformation that produced it, and the gate that let it through.

## What it cannot say

It measures what postings state and what catalogs list. It cannot say whether a course is any good, whether a learner will be hired, or what the market pays in one currency.

The sample is a slice of the market, not the market: remote-first and European-weighted job boards plus a curated list of employer career boards, mostly technology companies. Salary is stated by a minority of postings and is never converted. A skill named in a course description is treated as taught by that course, which overstates supply for courses that only mention it. Every one of these limits is written down, with how to read it, in the assumptions and limitations document.

## How it runs

The whole pipeline reruns from one command, and a scheduled workflow runs it every day with no one at the keyboard: the notebooks in order, the tests, the model checks, the documents, the commit and the deploy. A watchdog covers a dropped schedule, and a notification reports the result of every run.

The documents are built from the same markdown by the run that publishes the data, so they stay stable while the dashboard moves with the numbers. That split is deliberate: a figure typed into a document goes stale the next morning, and a document that talks about the project in general terms stays true.
