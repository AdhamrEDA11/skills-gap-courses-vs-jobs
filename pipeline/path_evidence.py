"""What a course's own text has to say before a path may recommend it for a skill.

On 11 December 2026 an outside reader opened the Paths page and found it recommending "Revitalizing Urban Main Streets"
to add Account Management (the alias "renewal" had matched "urban renewal"), "Writing About Race" for Jira / Confluence
(the alias "issue" had matched "issues involving the construction of race"), and "7.03x Genetics" for Financial
Reporting. 79 of the 109 steps on that page failed to name their skill in the course's own title.

The path builder never chose those courses: it only picks courses the matcher says teach a required skill. The fault was
in what counted as evidence. A single ordinary English word somewhere in a description is not evidence that a course
teaches a skill, and a phrase is stronger than a word.

So a (course, skill) link is evidence for a path when the course's own text carries one of:

  * the skill's own name, or
  * an alias with a space in it, anywhere in the title, description or topics (a phrase is specific enough), or
  * any alias at all in the course's TITLE, which is what a reader sees and what a recruiter would judge.

and never when the matching alias is one of the ordinary words this repository has already ruled out for that skill
(reference/ordinary_words.csv, decision dropped or tightened): "renewal" is not Account Management however the sentence
is written.
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def aliases(path=None):
    """{skill: [pattern, ...]} from the one dictionary, read the way the matcher reads it."""
    out = {}
    for row in csv.DictReader(open(path or ROOT / 'reference' / 'skill_dictionary.csv', encoding='utf-8')):
        try:
            pats = json.loads(row['alias_patterns_json'] or '[]')
        except ValueError:
            pats = []
        out[row['skill']] = [p for p in pats if isinstance(p, str)]
    return out


def ordinary(path=None):
    """{skill: {word, ...}}: the aliases this repository has ruled out for that skill."""
    out = {}
    path = path or ROOT / 'reference' / 'ordinary_words.csv'
    if not Path(path).exists():
        return out
    for row in csv.DictReader(open(path, encoding='utf-8')):
        if row['decision'] in ('dropped', 'tightened'):
            out.setdefault(row['skill'], set()).add(row['word'].lower())
    return out


def _search(pattern, text):
    try:
        return re.search(pattern, text, re.I) is not None
    except re.error:
        return False


def evidences(skill, title, body, alias_map=None, ordinary_map=None):
    """Does the course's own text carry the skill? `title` and `body` are that course's own words."""
    alias_map = aliases() if alias_map is None else alias_map
    ordinary_map = ordinary() if ordinary_map is None else ordinary_map
    title = title or ''
    body = body or title
    banned = ordinary_map.get(skill, set())
    # the skill's own name, as a word: "Excel" must not be evidenced by "excels at"
    if re.search(r'\b' + re.escape(skill) + r'\b', body, re.I):
        return True
    for pattern in alias_map.get(skill, ()):
        word = pattern.strip().lower()
        if word in banned:
            continue
        if ' ' in word:
            if _search(pattern, body):
                return True
        elif _search(pattern, title):
            return True
    return False

def title_supports(skill, title, alias_map=None, ordinary_map=None):
    """Does the course's TITLE carry the skill on its own? The same rules as evidences(), title only.

    The exported evidence map carries pairs whose evidence sits in a description the export does not ship
    (export_types.drop_course_description), so the replay cannot re-derive those. It can still check the title, and this
    is that check: the skill's own name, or any alias this repository has not ruled out, in the title."""
    alias_map = aliases() if alias_map is None else alias_map
    ordinary_map = ordinary() if ordinary_map is None else ordinary_map
    title = title or ''
    banned = ordinary_map.get(skill, set())
    if re.search(r'\b' + re.escape(skill) + r'\b', title, re.I):
        return True
    for pattern in alias_map.get(skill, ()):
        if pattern.strip().lower() in banned:
            continue
        if _search(pattern, title):
            return True
    return False


def contradicted_by_title(skill, title, alias_map=None, ordinary_map=None):
    """The words in the title that are the only link to the skill, when every one of them is ruled out.

    Empty when the title supports the skill or says nothing about it either way: a silent title is not a contradiction,
    because the evidence may be in the description the export does not carry."""
    alias_map = aliases() if alias_map is None else alias_map
    ordinary_map = ordinary() if ordinary_map is None else ordinary_map
    if title_supports(skill, title, alias_map, ordinary_map):
        return []
    banned = ordinary_map.get(skill, set())
    return sorted(w for w in banned if _search(r'\b' + re.escape(w) + r'\b', title or ''))
