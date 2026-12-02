# 1. Target question

**Question:** What do jobs across the whole market ask for, how well do free online courses cover it, and where is the gap, per role family?

The data is one slice of the market, not the whole of it. Role families put every posting into one of 15 groups (software, data and AI, sales, marketing, finance, operations, design, HR, support, healthcare, education, legal, hardware and engineering, product, other), so pages compare families instead of describing one field.

Two sides are joined on one skill dictionary:

- **Demand side:** job postings from public job APIs. Each posting is classified into a role family and scanned for skills.
- **Supply side:** free course catalogs. Each course is scanned for the same skills.
- **Gap:** demand share against supply share, per skill and per role family.

## Who uses the answer
A learner choosing what to study next (Adham is the first user), and anyone judging whether free courses prepare people for the current market.

## Sub-questions the dashboard answers
1. Which role families hire the most (read only from unfiltered feeds, so query choice cannot inflate a family)?
2. Which skills does each family ask for, and what do they pay where a salary is stated (with n; cells under 10 postings are suppressed)?
3. Which skills have many free courses, and which have few or none (thin coverage)?
4. Where is the biggest gap overall and inside each family?
5. For each family, which courses cover the most required skills with the fewest courses (learning path)?
6. How do volumes and shares move by posting date, and is the pipeline healthy?

## Definitions
- **Role family:** assigned by rules in `reference/role_families.csv` (source category label first, then title patterns, English and German). No match = "Other / unclassified" (7.6% in the last run, shown on the pages).
- **Skill:** an entry in `reference/skill_dictionary.csv` (181 skills). Built from a curated base (the 67 data skills of v1 plus market skills for every family) and terms mined from posting text; each mined term was reviewed and the decision is in `reference/mined_skill_review.csv`. Soft skills are flagged (`is_soft_skill`) and can be hidden.
- **Demand share:** postings mentioning the skill / current postings (duplicates removed).
- **Supply share:** courses mentioning the skill / courses.
- **Gap index:** demand share / max(supply share, 0.5%). Above 1 = under-served.
- **Trend dates** come from the posting date, not the collection date.

## Honest limits (also on the pages)
- Job APIs are remote-first. Arbeitnow is Germany/Europe heavy. Results describe remote and European postings, not every job in the world.
- Himalayas' own totals are about 119.6k jobs; the unfiltered feed is a sample of it.
- Remotive's free API returns 16 jobs and allows at most 4 calls a day.
- The course catalogs that allow collection are technical-heavy; sales, HR or legal courses are rare there, so "thin coverage" in those families partly reflects the catalogs.
- Skill matching is dictionary based: it counts mentions, not depth.
- Blocked catalogs are listed in the source register and not worked around. Coursera is not used.
