"""Current-run comparison only. The historical marts keep their all-catalog basis."""
from html import escape
from collections import defaultdict

COUNTS = """select f.skill_id, count(distinct f.course_key)
from fact_course_skill f join stg_course c on c.course_key=f.course_key
where c.is_free=1 group by f.skill_id"""
MARKET = """select skill_id,skill,jobs,denominator_jobs,courses from mart_skill_gap
where is_soft_skill=0 and jobs>=30"""
FAMILIES = """select skill_id,skill,jobs,family_jobs,courses,role_family from mart_family_skill_gap
where is_soft_skill=0 and jobs>=30 and role_family <> 'Other / unclassified'"""


def ranking(rows, counts, total):
    if total <= 0:
        raise ValueError('No free items. A supply share cannot be computed.')
    result = []
    for sid, skill, jobs, base, all_items in rows:
        n = counts.get(sid, 0)
        if not (0 <= n <= min(total, all_items) and 30 <= jobs <= base):
            raise ValueError(f'Inconsistent counts for {skill}')
        demand, supply = jobs / base, n / total
        result.append((skill, jobs, base, demand, n, supply, demand / max(supply, .005)))
    return sorted(result, key=lambda r: (-r[6], -r[1], r[0]))


def render(q, run, total):
    counts = dict(q(COUNTS))
    market = ranking(q(MARKET), counts, total)
    groups = defaultdict(list)
    for *row, family in q(FAMILIES):
        groups[family].append(row)
    if not market:
        raise ValueError('No ranked market skills for the free comparison')

    def table(rows):
        body = ''.join(
            f'<tr><td>{escape(skill)}</td><td>{jobs:,} / {base:,}</td><td>{d:.2%}</td>'
            f'<td>{n:,}</td><td>{s:.2%}</td><td>{gap:.2f}</td></tr>'
            for skill, jobs, base, d, n, s, gap in rows[:10])
        return ('<table><tr><th>Skill</th><th>Postings / base</th><th>Demand</th>'
                '<th>Free items</th><th>Free supply</th><th>Gap index</th></tr>' + body + '</table>')

    details = ''.join(f'<details><summary>{escape(name)}</summary>{table(ranking(rows, counts, total))}</details>'
                      for name, rows in sorted(groups.items()))
    return (f'<section class="box" id="free-gap" data-free-items="{total}" data-run="{escape(str(run))}">'
            '<h2>Which skills have the largest free-course gaps?</h2>'
            f'<p>Each share uses the same {total:,} items classified as free, including items without any skill match. '
            'Microsoft Learn and freeCodeCamp count as free by source. Individual prices were not verified. '
            'A mention does not establish teaching depth.</p>'
            '<p>Up to ten non-soft skills per group with at least 30 postings mentioning the skill. '
            'Gap index = demand share / max(free supply share, 0.5%). Rankings use unrounded shares.</p>'
            '<h3>Market</h3>' + table(market) +
            f'<p class="note">FIG 5.1 — Free-course gaps · mart_skill_gap, postings per skill / current postings, '
            f'fact_course_skill distinct keys / all stg_course items with is_free=1, run of {run} · p5</p>'
            '<h3>By role family</h3>' + details +
            f'<p class="note">FIG 5.2 — Free-course gaps by role · mart_family_skill_gap, postings per skill / family postings, '
            f'fact_course_skill distinct keys / all stg_course items with is_free=1, run of {run} · p5</p>'
            '</section><h2>Full catalog comparison, including paid items</h2>')
