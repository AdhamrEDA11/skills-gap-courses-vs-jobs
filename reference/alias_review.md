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

## Narrowed in this change

The word is the skill in one sense and something else in another, so the alias now asks for the sense that is the
skill.

| skill | was | now | the ordinary sense it was catching |
| --- | --- | --- | --- |
| Financial Reporting | `audit(ing)?` | `(?:internal\|external\|statutory\|financial)\s+audit(?:s\|ing)?` and `audit(?:ing\|ed)?\s+(?:of\s+)?(?:the\s+)?(?:financial\|statements?\|accounts?\|standards?\|practices?)` | "audit the course" |
| Therapy / Counseling | `therap(y\|ist)` | `\btherapist\b`, `(?:group\|family\|couples\|individual\|cognitive\|behaviou?ral\|play\|art\|music\|psycho)therap(?:y\|ist)` | "therapy selection", "drug therapy" |
| Content Marketing | `blog(ging)?` | `blog(?:ging)?\s+(?:strategy\|content\|calendar\|posts?\|writing\|management)` | "a paper, a blog, software" |
| Excel | `spreadsheets?` | `spreadsheets?\s+(?:model(?:ing\|ling)?\|analysis\|skills\|design)` | "applied via spreadsheets" |
| Brand Strategy | `positioning` | dropped | the positioning of equipment |

## Dropped from Jira / Confluence

`notion`, `confluence` and `asana` are gone from the skill, which now matches `jira`, `trello`, `clickup` and
`monday.com` only. Twelve course links went with them, all of them a lowercase "notion" in a description.

The cost, written down because it is real: a posting that names Confluence or Asana and nothing else no longer
credits Jira / Confluence, because that word cannot be separated from its ordinary sense without assuming
capitalisation. It makes this skill's count sit slightly low, which is the direction to be wrong in.

## Held, then restored: the case-sensitive product names

Eighteen product names that are also ordinary words were first made case-sensitive: `slack`, `workday`, `stripe`,
`blender`, `hive`, `intercom`, `premiere`, `illustrator`, `solidity`, `synapse`, `ruby`, `rails`, `flutter`,
`.net`, `PR`, and `notion`, `confluence`, `asana` before the decision above.

Fifteen of them are case-insensitive again, and the reason is measured: on the 2,981 courses with a description they
moved **no link at all**. A change with a measured effect of zero, whose unmeasured effect can only remove real
posting links, is not a precision fix. Case-sensitivity is a bet that postings capitalise the product, and
"experience with notion", "we use slack" and "comfortable in excel" are all real and all still the product. The
posting side cannot be measured in this repository, so that bet does not get taken on faith.

The fault was never that `ruby` is case-insensitive. It was that a description-only match through an ordinary word
could reach a page with nobody looking. The guard in notebook 03 makes somebody look, every run, with the string
attached, and its list is where the next round of these edits comes from: one skill at a time, on evidence.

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
| Jira / Confluence | 12 | 0 | 12 (the three dropped aliases) |
| Financial Reporting | 6 | 2 | 4 |
| Therapy / Counseling | 4 | 0 | 4 |
| Content Marketing | 2 | 1 | 1 |
| Excel | 4 | 2 | 2 |
| Brand Strategy | 6 | 1 | 5 |
| all skills, same courses | 2,244 | 2,216 | 28 |

Fintech / Payments is back to its eight links: its three came from a lowercase "stripe", and with the alias
case-insensitive again they are kept rather than lost on an unmeasured bet.

The five courses now carry: Writing About Race none, 7.03x Genetics none, Medical Artificial Intelligence
Artificial Intelligence only, Climate Change Seminar none, Precision Machine Design Project Management only. The
Project Management link stays on purpose: that course states project management among its topics, so it teaches
it.

## What is not measured here

The posting side of every tightened alias is not measured in this note: the job store is not in the repository.
The case-sensitive product aliases change job links too, and the next run's own counts are where that shows. The
course counts above cover the 2,981 courses with a description, not all 8,025 published courses, so they are a
floor on the effect rather than the whole of it.

## 11 December 2026: therap(y|ist) goes back

The narrowing of `therap(y|ist)` to `\btherapist\b` plus a prefixed form is reverted. It was measured on the course side
only, where it removed four wrong links (Therapy / Counseling 4 to 0), and never on the job side, which is the side that
decides whether a posting is credited to the skill. On 11 December the run proved the cost: a posting that says "deliver
therapy" stopped matching, which is real work lost to an edit justified by four course links. The entry is back to
`therap(y|ist)`, `counsel(l)?ing`, `clinical psychologist`, `licensed psychologist`, and the four course links come back
with it. The other four narrowing edits (audit, blog, spreadsheets, positioning) stay: each was measured on both sides of
the text it matches.
