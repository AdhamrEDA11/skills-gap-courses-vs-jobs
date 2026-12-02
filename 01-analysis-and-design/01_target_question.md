# 1. Target question (v2)

**Question:** Which data skills do employers ask for, how well do free online courses cover them, and where is the gap?

v1 only answered "what free courses exist". That has no decision attached to it. v2 joins two sides on one shared skill list:

- **Demand side:** job postings from public job APIs. Each posting is scanned for skills.
- **Supply side:** free course catalogs. Each course is scanned for the same skills.
- **Gap:** demand share minus supply share, per skill, per role family, per course level.

## Who uses the answer
A learner choosing what to study next (Adham is the first user), and anyone judging whether free courses prepare people for the current market.

## Sub-questions the dashboard must answer
1. Which skills appear most in data job postings, and does that change by role (analyst, scientist, engineer, BI, ML) and seniority?
2. Which of those skills have many free courses, and which have few or none?
3. Where is the biggest gap (high demand, low supply)? Where is there an oversupply (low demand, many courses)?
4. For one role, which course path covers the most required skills with the fewest courses?
5. How do demand and supply move over the days the pipeline runs?

## Definitions
- **Data job:** a posting whose title or category matches a data role list (analyst, scientist, engineer, BI, ML, analytics) after cleaning.
- **Skill:** an entry in `dim_skill` (67 skills, each with aliases, a family such as language, database, BI tool, cloud, ML, statistics, and a canonical name).
- **Demand share:** postings mentioning skill / data postings.
- **Supply share:** data-related courses mentioning skill / data-related courses.
- **Gap index:** demand share / max(supply share, 0.5%). Above 1 means under-served. Also shown as a rank difference so it is robust to scale.

## Known biases (stated on the dashboard, not hidden)
- The free job APIs are remote-first. Arbeitnow is Germany/Europe. Results describe remote and European postings, not the whole world.
- Skill matching is dictionary based, so it counts mentions, not depth.
- Catalog coverage is limited to sources that allow collection (see the source register).
