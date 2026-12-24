"""A document that quotes the run's figures must quote this run's (pipeline/docs/doc_numbers.py).

The check exists because nothing compared them: on 9 Dec 2026 the documents still carried the 4 December run's
postings, courses and coverage while every generated figure was current. These tests prove the comparison bites, that
--write makes a stale document current, and that a figure the check cannot find is a failure rather than a pass.

This test used to build its fixture from the four documents that described the run - Page1-Build-Steps, Power-BI-
Dashboard, Model-Slicers and Dashboard-Page-Spec - and from docs/Page1-Numbers.md, the page-one numbers table. All five
were retired on 24 December 2026 (6058b86..14ac09f), so the test died on its first copy of a file that is no longer
there: commit_tests read that FileNotFoundError as a missing input and reported the test as NOT RUN, which is coverage
disappearing quietly rather than a failure. Three rules still have a document - the two model counts in docs/README.md
and the test count in README.md - and every figure they state is one run_manifest computes. That is what this holds.
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import doc_numbers as DN
import run_manifest as RM

# Every figure line the check still knows, written with values no run would produce, in the sentence the check looks for.
STALE = {
    'docs/README.md': [
        '| Load the model into Power BI | Loading all 1 tables from the public repository over the Web connector, one '
        'CSV link per table, and setting the 2 relationships. |',
        "checked against the 3 relationships and the last run's exports",
    ],
    'README.md': [
        'tests/ 2 distinct plain-script tests named by the daily workflow.',
    ],
}
EXPECTED = sum(len(v) for v in STALE.values())


def fixture(tmp, docs=True):
    """A copy of the run's data files, with the two documents carrying the figures above.

    `docs=False` writes the same documents without their figure sentences, which is the shape both files have had since
    24 December 2026: a document that states no figures has nothing for its rule to find, and that is not a problem.
    """
    root = Path(tmp)
    for sub in ('docs', 'data/history', 'data/published', 'data/exports', 'reference', 'dashboard'):
        (root / sub).mkdir(parents=True, exist_ok=True)
    for src in sorted((ROOT / 'data' / 'history').glob('*.csv')):      # every history file the manifest reads
        shutil.copy(src, root / 'data' / 'history' / src.name)
    for src in sorted((ROOT / 'data' / 'published').glob('*.csv')):     # the files the model loads, for the checklist
        shutil.copy(src, root / 'data' / 'published' / src.name)
    shutil.copy(ROOT / 'reference' / 'role_families.csv', root / 'reference' / 'role_families.csv')
    # the contract: the manifest takes the tables a document may quote from it, not from whatever is on disk, so a
    # fixture without it has no declared key set and every count fails to resolve
    shutil.copy(ROOT / 'reference' / 'model_contract.json', root / 'reference' / 'model_contract.json')
    shutil.copy(ROOT / 'dashboard' / 'model.bim', root / 'dashboard' / 'model.bim')
    # the declared set needs a file for every table the model loads, counted from the exports: the ten dimensions the
    # run publishes are the same files, so the fixture gives them an export copy instead of leaving them missing
    for src in sorted((root / 'data' / 'published').glob('dim_*.csv')):
        shutil.copy(src, root / 'data' / 'exports' / src.name)
    (root / 'data' / 'exports' / 'stg_course.csv').write_text(
        'course_key,source,provider,certificate\n'
        'a:1,mit_ocw,MIT OpenCourseWare,No Certificate\n'
        'a:2,mit_ocw,MIT OpenCourseWare,Certificate of Completion\n'
        'b:1,mitx_online,MITx Online,Certificate of Completion\n'
        'c:1,ms_learn,Microsoft Learn,Certificate of Completion\n', encoding='utf-8')
    for doc, lines in STALE.items():
        (root / doc).write_text('\n'.join(lines if docs else ['A document that states no figures.']) + '\n',
                                encoding='utf-8')
    return root


root = fixture(tempfile.mkdtemp())
manifest = RM.build(root)
assert manifest['postings'] > 0 and manifest['courses'] > 0, manifest

problems, changes = DN.check(root=root)
assert len(problems) == EXPECTED, f'{len(problems)} problems, expected {EXPECTED}:\n' + '\n'.join(problems)
assert not changes, 'a check must not rewrite anything'
assert any('docs/README.md' in p and 'model counts in the index' in p for p in problems), problems
assert any('docs/README.md' in p and 'slicer map model counts' in p for p in problems), problems
assert any('README.md' in p and 'test count' in p for p in problems), problems

problems, changes = DN.check(root=root, write=True)
assert len(changes) == EXPECTED, f'{len(changes)} lines rewritten, expected {EXPECTED}'
problems, _ = DN.check(root=root)
assert problems == [], '\n'.join(problems)

# the figures are the run's, and a second --write has nothing left to do
index = (root / 'docs' / 'README.md').read_text(encoding='utf-8')
assert (f'Loading all {manifest["model_tables"]:,} tables from the public repository over the Web connector, one CSV '
        f'link per table, and setting the {manifest["model_relationships_total"]:,} relationships.') in index, index
readme = (root / 'README.md').read_text(encoding='utf-8')
assert f'tests/ {manifest["tests_in_workflow"]:,} distinct plain-script tests named by the daily workflow.' in readme, readme
assert not DN.check(root=root, write=True)[1], 'a document that is current must not be rewritten'

# a sentence the check cannot find is a failure: it cannot vouch for a figure it cannot read. The rule stays in SPEC for
# a document that states no figures, so a figure typed back into either file is caught and rewritten from the manifest.
bare = fixture(tempfile.mkdtemp(), docs=False)
problems, _ = DN.check(root=bare)
assert not [p for p in problems if 'docs/README.md' in p or 'README.md' in p], (
    'a document that states no figures is reported as a missing sentence, which is what the page-one rules did before '
    'they were retired: ' + '\n'.join(problems))

print(f'ok: {EXPECTED} stale figures are reported, --write makes them current, a current document is left alone, and a '
      'document that states no figures is not mistaken for a broken one')

# Every rule still points at a document that is in the repository. A rule left behind on a retired path is a
# FileNotFoundError in the daily documents step, which is exactly how the page-one retirement surfaced here.
for entry in DN.SPEC:
    assert (ROOT / entry['doc']).exists(), f"{entry['name']} reads {entry['doc']}, which is not in the repository"
print('ok rules: every document a rule reads is in the repository')
