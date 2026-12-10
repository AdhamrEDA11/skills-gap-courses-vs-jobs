# Aliases that are ordinary English words

On 10 December 2026 the live coverage page (p6) credited five MIT courses with skills they do not teach:
Writing About Race added Jira / Confluence, 7.03x Genetics added Financial Reporting, Medical Artificial
Intelligence added Therapy / Counseling, Climate Change Seminar added Content Marketing, and Precision Machine
Design added Excel. The matcher was reading the course description, which the notebook does by design
(`title + description + topics`), and the alias that fired was an ordinary English word in an ordinary English
sense. Each one is reproduced below with the exact string that matched and the sentence it came from.

| course | skill credited | alias | the string that matched | the sentence |
| --- | --- | --- | --- | --- |
| Writing About Race | Jira / Confluence | `notion` | "notion" | "The very notion of what constitutes race remains a complex and evolving question" |
| 7.03x Genetics | Financial Reporting | `audit(ing)?` | "Audit" | "free as long as you enroll in the Audit Track option" |
| Medical Artificial Intelligence | Therapy / Counseling | `therap(y\|ist)` | "therapy" | "applications to problems of medical diagnosis, therapy selection" |
| Climate Change Seminar | Content Marketing | `blog(ging)?` | "blog" | "a research project which might include a paper, a blog, software etc." |
| Precision Machine Design | Excel | `spreadsheets?` | "spreadsheets" | "optimized by analytical techniques applied via spreadsheets" |

## The rule applied to every alias

An alias is tightened when its ordinary English sense is common enough that the false matches would outnumber the
true ones, or when a false match credits a course or a posting with a tool it does not use. An alias is left alone
when the ordinary sense is the skill itself (accounting, teaching, deadlines) or when the word is a proper noun
with no ordinary sense (jira, trello, kubernetes).

## Tightened in this change

Product names that are also ordinary words are now matched case-sensitively, which is how a job ad or a course
description writes the product. Three aliases were narrowed rather than cased, because the word is the skill in one
sense and something else in another.

| skill | was | now | the ordinary sense it was catching |
| --- | --- | --- | --- |
| Jira / Confluence | `notion` | `CS:\bNotion\b` | "the very notion of" |
| Jira / Confluence | `confluence` | `CS:\bConfluence\b` | "a confluence of factors" |
| Jira / Confluence | `asana` | `CS:\bAsana\b` | a yoga pose |
| Financial Reporting | `audit(ing)?` | `(?:internal\|external\|statutory\|financial)\s+audit(?:s\|ing)?` and `audit(?:ing\|ed)?\s+(?:of\s+)?(?:the\s+)?(?:financial\|statements?\|accounts?\|standards?\|practices?)` | "audit the course" |
| Therapy / Counseling | `therap(y\|ist)` | `\btherapist\b`, `(?:group\|family\|couples\|individual\|cognitive\|behaviou?ral\|play\|art\|music\|psycho)therap(?:y\|ist)` | "therapy selection", "drug therapy" |
| Content Marketing | `blog(ging)?` | `blog(?:ging)?\s+(?:strategy\|content\|calendar\|posts?\|writing\|management)` | "a paper, a blog, software" |
| Excel | `spreadsheets?` | `spreadsheets?\s+(?:model(?:ing\|ling)?\|analysis\|skills\|design)` | "applied via spreadsheets" |
| Google Workspace | `slack` | `CS:\bSlack\b` | "pick up the slack" |
| ERP / Finance Systems | `workday` | `CS:\bWorkday\b` | "a typical workday" |
| Fintech / Payments | `stripe` | `CS:\bStripe\b` | "a stripe of colour" |
| 3D / CAD | `blender` | `CS:\bBlender\b` | a kitchen blender |
| Hadoop | `hive` | `CS:\bHive\b` | "a hive of activity" |
| Customer Support | `intercom` | `CS:\bIntercom\b` | a door intercom |
| Adobe Creative Suite | `premiere` | `CS:\bPremiere\b` | a premiere |
| Adobe Creative Suite | `illustrator` | `adobe illustrator` | a person whose job is illustrating |
| Blockchain | `solidity` | `CS:\bSolidity\b` | solidity as firmness |
| Data Warehousing | `synapse` | `CS:\bSynapse\b` | a nerve synapse |
| Ruby | `ruby` | `CS:\bRuby\b` | the gemstone |
| Ruby | `rails` | `CS:\bRails\b` | "off the rails" |
| React Native / Flutter | `flutter` | `CS:\bFlutter\b` | "a flutter of excitement" |
| C# | `\.net` | `CS:(?:ASP\.NET\|(?<![\w.])\.NET\b)` | a `.net` domain suffix |
| Public Relations | `\bpr\b` | `CS:\bPR\b` | a pull request |
| Brand Strategy | `positioning` | dropped | the positioning of equipment |

## Left alone, and why

| alias | skill | why it stays |
| --- | --- | --- |
| `accounting`, `bookkeeping`, `reconciliations`, `month-end close`, `general ledger` | Accounting | the word is the skill |
| `teaching`, `tutoring`, `curriculum`, `lesson plans`, `classroom` | Teaching, Learning & Development | the word is the skill, and a course mentioning a classroom is a course about teaching |
| `leadership`, `coaching`, `mentoring`, `managing a team`, `team leader` | Leadership | the word is the skill |
| `deadlines`, `time management`, `prioritisation` | Time Management | the word is the skill |
| `churn`, `customer retention`, `customer success` | Customer Success | the word is the skill |
| `funnel`, `outbound`, `quota`, `prospecting`, `cold calling` | Growth Marketing, Lead Generation, Negotiation / Closing | the word is the skill in that context |
| `scheduling`, `data entry`, `travel arrangements`, `calendar management` | Administrative / Office | the word is the skill |
| `logistics`, `procurement`, `inventory management`, `warehouse operations` | Supply Chain / Logistics | the word is the skill |
| `litigation`, `patents`, `trademarks`, `sanctions`, `underwriting`, `valuation`, `trading` | Contract Law, Intellectual Property, Regulatory Compliance, Risk / Investment | the word is the skill |
| `editing`, `proofreading`, `transcription`, `translation`, `localisation` | Editing / Proofreading, Translation / Localization | the word is the skill |
| `troubleshooting`, `ticketing`, `help desk`, `phone support`, `live chat` | Technical Support, Customer Support | the word is the skill |
| `nursing`, `patient care`, `clinical trials`, `laboratory`, `bilingual`, `interpersonal` | Clinical / Patient Care, Pharma / Biotech, Languages, Communication | the word is the skill |
| `newsletters`, `email marketing`, `lifecycle marketing` | Email Marketing | the word is the skill |
| `regression`, `probability`, `hypothesis testing` | Statistics | the word is the skill; `regression` also appears as "regression testing", which is QA, and that is the one case here I would watch |
| `accessibility`, `typography`, `storytelling`, `observability`, `dashboards`, `wireframes` | Accessibility, Branding, Communication, Monitoring, Reporting, Wireframing | the word is the skill |
| `collaborat(e\|ion\|ive)`, `teamwork`, `cross-functional`, `team player` | Collaboration | the word is the skill. It is also why Collaboration is named in most postings: every ad says "collaborate". It is a soft skill and the pages hide soft skills by default, so it does not reach a coverage table |
| `attention to detail`, `fast-paced environment`, `self-starter`, `excellent communication`, `organisational skills`, `problem-solving`, `critical thinking` | Time Management, Adaptability, Communication, Problem Solving | soft-skill boilerplate in every ad, hidden by default, and each is a real claim about the posting |
| `jira`, `trello`, `clickup`, `kubernetes`, `docker`, `snowflake`, `dbt`, `salesforce`, `tableau`, `figma`, `hubspot` and the rest of the product names | their skills | proper nouns with no ordinary English sense |

## What this changes, measured

Measured on the 2,981 published courses whose description the catalogue API serves (the daily export carries no
description column, so the matcher's own input has to be rebuilt from the API the notebook collects from). The
counts below are links on those courses, before and after this change:

| skill | links before | links after | removed |
| --- | --- | --- | --- |
| Jira / Confluence | 12 | 0 | 12 |
| Financial Reporting | 6 | 2 | 4 |
| Therapy / Counseling | 4 | 0 | 4 |
| Content Marketing | 2 | 1 | 1 |
| Excel | 4 | 2 | 2 |
| all skills, same courses | 2,244 | 2,213 | 31 |

The five courses now carry: Writing About Race none, 7.03x Genetics none, Medical Artificial Intelligence
Artificial Intelligence only, Climate Change Seminar none, Precision Machine Design Project Management only. The
Project Management link stays on purpose: that course states project management among its topics, so it teaches
it.

## What is not measured here

The posting side of every tightened alias is not measured in this note: the job store is not in the repository.
The case-sensitive product aliases change job links too, and the next run's own counts are where that shows. The
course counts above cover the 2,981 courses with a description, not all 8,025 published courses, so they are a
floor on the effect rather than the whole of it.
