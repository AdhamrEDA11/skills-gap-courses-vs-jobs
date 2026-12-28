"""A workflow's steps, found by id rather than by the words in their name.

Several tests judge the order of daily.yml's steps and what each one runs. Until 28 December 2026 each of them found its
step by matching a literal `- name: <prose>` string and, in places, by counting how many steps mentioned a phrase. That
made the prose load-bearing: on 28 December 2026 a new step whose comment quoted another step's name ("Tests (the data)")
made test_pins count two data-test steps and red the run, and a rewording anywhere could do the same. A step's id is its
identity, written once; its name is a sentence for a reader and may be rewritten freely.

Every step in .github/workflows/ carries an `id:`. A step without one is a failure here rather than a fallback to its
name, because a fallback is the brittleness this module exists to remove.

    from workflow_steps import load, by_id, before
    steps = load('.github/workflows/daily.yml')
    by_id(steps, 'publish')['body']
    before(steps, 'publish', 'dashboard_day')
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / '.github' / 'workflows'

_STEP = re.compile(r'^( +)- name: (.+)$', re.M)
_ID = re.compile(r'^ +id: (\S+)\s*$', re.M)
_JOB = re.compile(r'^  ([A-Za-z0-9_-]+):\s*$', re.M)


class Step(dict):
    """One step: id, name, job, body and where it starts."""

    @property
    def id(self):
        return self['id']

    @property
    def name(self):
        return self['name']

    @property
    def body(self):
        return self['body']


def load(path=None):
    """Every step in a workflow file, in file order, each with its id."""
    path = Path(path) if path else WORKFLOWS / 'daily.yml'
    if not path.is_absolute():
        # a bare file name is a workflow in .github/workflows/, anything else is from the repository root
        path = (WORKFLOWS / path) if path.parent == Path('.') else (ROOT / path)
    text = path.read_text(encoding='utf-8')
    jobs = [(m.start(), m.group(1)) for m in _JOB.finditer(text)]
    steps = []
    found = list(_STEP.finditer(text))
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        job_end = next((s for s, _ in jobs if s > m.start()), len(text))
        end = min(end, job_end)
        body = text[m.end():end]
        sid = _ID.search(body)
        job = max((j for j in jobs if j[0] < m.start()), default=(0, '?'))[1]
        steps.append(Step(id=sid.group(1) if sid else None, name=m.group(2).strip(), job=job,
                          body=body, start=m.start(), end=end, text=text[m.start():end]))
    missing = [s['name'] for s in steps if not s['id']]
    if missing:
        raise AssertionError(f'{path.name}: these steps carry no id, so a test cannot name them: {missing}')
    return steps


def by_id(steps, sid):
    for s in steps:
        if s['id'] == sid:
            return s
    raise AssertionError(f'no step with id {sid!r}; the workflow has {sorted(s["id"] for s in steps)}')


def index_of(steps, sid):
    return [s['id'] for s in steps].index(by_id(steps, sid)['id'])


def before(steps, first, second, why=''):
    """`first` runs before `second`, and says so when it does not."""
    a, b = index_of(steps, first), index_of(steps, second)
    assert a < b, f'{first} must run before {second}, and it runs after it{": " + why if why else ""}'
    return True


def order(steps, *ids):
    """The given ids appear in this order."""
    seen = [index_of(steps, i) for i in ids]
    assert seen == sorted(seen), f'expected the order {ids}, and the workflow has {[s["id"] for s in steps]}'
    return True
