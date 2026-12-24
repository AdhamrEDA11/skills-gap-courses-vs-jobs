"""A path step's course must evidence the skill in its own words (pipeline/site/path_evidence.py).

On 11 December 2026 the Paths page recommended "Revitalizing Urban Main Streets" to add Account Management, "Writing
About Race" for Jira / Confluence and "7.03x Genetics" for Financial Reporting: 79 of its 109 steps failed to name their
skill in the course's own title. The builder was innocent; what counted as evidence was not. This holds the named pairs
that must never be recommended together, and the rule that makes them impossible.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import path_evidence as PE

A, O = PE.aliases(), PE.ordinary()

# the pairs the outside reader found on the live page, with the words that carried them
FORBIDDEN = [
    ('Account Management', 'Revitalizing Urban Main Streets: Mission Hill & Egleston Square, Boston',
     'urban renewal, accounting for the past'),
    ('Jira / Confluence', 'Writing About Race', 'issues involving the construction of race'),
    ('Financial Reporting', '7.03x Genetics', 'reported findings from the study'),
    ('Content Marketing', 'Climate Change Seminar', 'the content of the seminar'),
    ('Social Media', 'Emerging Technology and International Security', 'media coverage of security'),
    ('Excel', 'Precision Machine Design', 'excels at precision'),
    ('CRM', 'Entrepreneurial Sales', 'entrepreneurial selling'),
]
for skill, title, body in FORBIDDEN:
    assert not PE.evidences(skill, title, f'{title}. {body}', A, O), \
        f'{title!r} must not be evidence for {skill}'

# and the rule keeps the courses that really do teach the skill
KEPT = [
    ('Generative AI', 'Foundation Models and Generative AI', 'large language models'),
    ('Python', 'Machine Learning with Python: from Linear Models to Deep Learning', 'numpy and pandas'),
    ('SQL', 'Database Systems', 'relational databases and query planning'),
    ('Financial Reporting', 'Financial Reporting and Analysis', 'annual report preparation'),
]
for skill, title, body in KEPT:
    assert PE.evidences(skill, title, f'{title}. {body}', A, O), \
        f'{title!r} does teach {skill}'

# a skill's own name is evidence wherever it appears, but only as a word: "excels at" is not Excel
assert PE.evidences('Python', 'Programming for Data', 'we use Python throughout', A, O)
assert not PE.evidences('Excel', 'Office Tools', 'excels at everything', A, O)
# an ordinary word this repository has ruled out for a skill never evidences it, however it is written
assert not PE.evidences('Jira / Confluence', 'Writing About Race', 'the very notion of race', A, O)

print(f'ok: {len(FORBIDDEN)} named pairs can never be recommended together, {len(KEPT)} real ones are kept, a skill\'s '
      'own name counts as a word and a ruled-out ordinary word never counts')

PATH_BAD = [
    ('Therapy / Counseling', 'Making a Cell Therapy: Principles and Practice of Manufacturing'),
    ('Excel', 'Engineering Economy Module'),
    ('Financial Reporting', 'Financing Economic Development'),
    ('Pharma / Biotech', 'Weather and Climate Laboratory'),
    ('Risk / Investment', 'Probability and Its Applications to Reliability, Quality Control, and Risk Assessment'),
    ('Branding', 'Digital Typography'),
    ('Wireframing / Prototyping', 'Prototyping Avionics'),
]
for skill, title in PATH_BAD:
    assert not PE.path_supports(skill, title, 'Business & Management', '', A, O), (skill, title)
for skill, title in [('Therapy / Counseling', 'Introduction to Clinical Psychology'),
                     ('Pharma / Biotech', 'Bioinformatics and Proteomics'),
                     ('Excel', 'Advanced Excel'), ('SQL', 'Introduction to SQL'),
                     ('Risk / Investment', 'Practice of Finance: Advanced Corporate Risk Management'),
                     ('Wireframing / Prototyping', 'Interactive Prototyping')]:
    assert PE.path_supports(skill, title, '', '', A, O), (skill, title)
mit_title = 'Machine Learning with Python: from Linear Models to Deep Learning'
assert PE.path_supports('Data Science', mit_title, 'Data Science; Mathematics', 'mit_ocw:113387', A, O)
assert not PE.path_supports('Data Science', mit_title, 'Data Science and Analytics', 'mit_ocw:113387', A, O)
assert not PE.path_supports('Data Science', mit_title, 'Data Science', 'mit_ocw:unrelated', A, O)
print('ok: path evidence rejects broad aliases in titles and only accepts the named exact-topic exception')
