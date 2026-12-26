"""Course identity: every key a fact names resolves, no off-switch row carries attributes, no course count can go negative.

Before this test existed, on 2026-12-08, 5,230 of 7,641 course-skill links (68.4%) named a course_key the published
dim_course did not hold, on every retained day, and Published Courses Teaching Nothing computed 3,262 - 4,623 = -1,361
because it subtracted a market-wide course count from a published-row count. A measure that can go negative is a broken
relationship, not an odd number.
Run: python tests/test_course_identity.py
"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUB, HIST = ROOT / 'data' / 'published', ROOT / 'data' / 'history'
CONTRACT = json.loads((ROOT / 'reference' / 'model_contract.json').read_text())
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import publish                                 # the publish switch, and the folder this run would publish
from publish import PROVIDER_PUBLISH           # the per-course publish switch: one place, no second copy here

# Labels, not attributes: the source and provider names are already published in dim_catalog and mart_course_provider,
# so a keys-only row keeps them. Everything else the contract lists is an attribute and must be blank.
KEY_COLS = ('course_key', 'source', 'source_id', 'provider', 'source_name', 'first_seen_run', 'last_seen_run',
            'in_current_run', 'metadata_published')


def read(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


_FOLDER = None


def published_folder():
    """The folder this run publishes, built from this run's exports.

    data/published is written by the publish step, which runs after this gate passes, so reading it here compared the last
    green run's folder against history files this run had already rewritten: on 2026-12-08 every run from 11:53 on failed on
    exactly that while the day's data was fine. Outside the pipeline there are no exports to build, and the committed folder
    is the only one there is."""
    global _FOLDER
    if _FOLDER is None:
        out, problems = publish.built_now(root=ROOT)
        assert not problems, problems
        _FOLDER = out or PUB
    return _FOLDER


def dim():
    return read(published_folder() / 'dim_course.csv')


def stg():
    return read(published_folder() / 'stg_course.csv')


def latest_links():
    rows = read(HIST / 'fact_course_skill.csv')
    asof = max(r['run_date'] for r in rows)
    return asof, [r for r in rows if r['run_date'] == asof]


def test_no_key_a_fact_names_is_missing_from_the_dimension():
    """The test that would have caught 2026-12-08. Every day, not only the newest: a Date filter can land on any of them."""
    have = {r['course_key'] for r in dim()}
    for table in ('fact_course_skill', 'fact_family_path'):
        rows = read(HIST / f'{table}.csv')
        missing = sorted({r['course_key'] for r in rows if r.get('course_key')} - have)
        assert not missing, (f'{table} names {len(missing)} course keys dim_course does not hold, '
                             f'e.g. {missing[:3]}')


def test_an_off_switch_row_carries_no_attributes():
    """A row for a provider that may not have per-course rows published exists for the relationship only: keys, no text.
    The column list comes from the contract, so a column added later is covered without anyone remembering this test."""
    cols = CONTRACT['tables']['dim_course']['columns']
    descriptive = [c for c in cols if c not in KEY_COLS]
    assert descriptive, 'the contract lists no descriptive column for dim_course, so this test checks nothing'
    off = {s for s, on in PROVIDER_PUBLISH.items() if not on}
    for r in dim():
        if r['source'] in off:
            assert r.get('metadata_published') == '0', (r['course_key'], r.get('metadata_published'))
            leaked = {c: r[c] for c in descriptive if r.get(c, '') != ''}
            assert not leaked, f'{r["course_key"]} publishes attributes for an off-switch source: {leaked}'
        else:
            assert r.get('metadata_published') == '1', (r['course_key'], r.get('metadata_published'))


def test_the_dimension_covers_every_published_per_course_row():
    """stg_course holds the rows whose attributes are published, so each must have a dimension row that says so."""
    published = {r['course_key'] for r in stg()}
    with_attrs = {r['course_key'] for r in dim() if r.get('metadata_published') == '1'}
    missing = sorted(published - with_attrs)
    assert not missing, f'{len(missing)} published per-course rows have no dimension row with metadata_published=1'


def test_no_course_count_measure_can_go_negative():
    """Recompute the two measures from the published files, the way the DAX does, and require both to be countable.
    The DAX text is pinned: an edit to either measure fails here instead of drifting away from the number it checks."""
    dax = (ROOT / 'dashboard' / 'measures-model.dax').read_text()
    pin_skill = ("Published Courses Teaching a Skill = VAR _asof = [Run Date] RETURN CALCULATE("
                 "DISTINCTCOUNT(bridge_course_skill[course_key]), dim_date[Date] = _asof, dim_course[metadata_published] = 1)")
    pin_nothing = "Published Courses Teaching Nothing = SUM(dim_catalog[published_courses]) - [Published Courses Teaching a Skill]"
    assert pin_skill in dax, 'Published Courses Teaching a Skill is not scoped to the published rows any more'
    assert pin_nothing in dax, 'Published Courses Teaching Nothing is not the published rows minus that measure'
    asof, links = latest_links()
    published = {r['course_key'] for r in stg()}
    teaching = {r['course_key'] for r in links} & published      # the same intersection the metadata_published filter makes
    nothing = len(published) - len(teaching)
    assert nothing >= 0, f'{asof}: {len(published)} published rows minus {len(teaching)} teaching a skill is {nothing}'
    flagged = {r['course_key'] for r in dim() if r.get('metadata_published') == '1'}
    assert published <= flagged, f'{len(published - flagged)} published per-course rows carry no attributes in the dimension'
    gone = sum(1 for r in dim() if r.get('metadata_published') == '1' and r.get('in_current_run') == '0')
    assert len(flagged) - len(published) == gone, \
        'the flagged rows and the published rows differ by something other than the courses this run no longer lists'


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
