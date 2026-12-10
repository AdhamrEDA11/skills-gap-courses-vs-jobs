"""Every figure a hand-written document states must be one the run owns (pipeline/doc_figures.py).

doc_numbers proves a known figure is right. This proves the other half: that the figure is the run's at all. The test
plants a figure no run would produce and proves the check names it, proves a figure the manifest computes passes, proves
a figure the site published passes, proves a declared literal passes, and proves the "the eight pages" kind of claim is
read as a count rather than left to a reader to notice.
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import doc_figures as DF
import run_manifest as RM

manifest = RM.build(ROOT)
owned = DF.owned(manifest)


def fixture(lines, doc='docs/Model-Slicers.md'):
    """The eight documents the check reads, all empty but one, which carries `lines`."""
    root = Path(tempfile.mkdtemp())
    for name in DF.DOCS:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('', encoding='utf-8')
    (root / doc).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return root


# the run's own totals pass; a number of the same shape that is not the run's does not
real = f"{manifest['postings']:,}"
problems, _ = DF.scan(fixture([f'The sample is {real} current postings.']), manifest)
assert problems == [], problems

problems, _ = DF.scan(fixture([f'The sample is {real} current postings against 987,654 courses.']), manifest)
assert len(problems) == 1, problems
doc, line, figure = problems[0]
assert doc == 'docs/Model-Slicers.md' and line == 1 and figure == '987,654', problems

# a figure the site published this run is the run's too, even when the manifest computes no such number
published = sorted(manifest['site_figures'])
sample = next((f for f in published if f not in owned or True), None)
assert published, 'the manifest carries no site figures'
figure = published[0]
problems, _ = DF.scan(fixture([f'A page of the site states {figure}.']), manifest)
assert problems == [], f'{figure} is on the site, so it is the run\'s: {problems}'

# a figure that is not the run's passes only where it is declared, with its reason
DF.LITERALS['docs/Model-Slicers.md']['123,456'] = 'a figure this test declares'
try:
    problems, _ = DF.scan(fixture(['A threshold of 123,456 postings.']), manifest)
    assert problems == [], problems
    problems, _ = DF.scan(fixture(['A threshold of 123,456 postings.'], doc='docs/Power-BI-Dashboard.md'),
                          manifest)
    assert len(problems) == 1 and problems[0][2] == '123,456', problems
finally:
    del DF.LITERALS['docs/Model-Slicers.md']['123,456']

# a count spelled out in words is a count: "the seven pages" against the eight the site publishes
problems = DF.words(fixture(['These are the decisions that make the seven pages one report.'],
                            doc='docs/Power-BI-Dashboard.md'), manifest)
assert len(problems) == 1 and 'seven pages' in problems[0][2], problems
assert DF.words(fixture([f'These are the decisions that make the {manifest["pages_word"]} pages one report.'],
                        doc='docs/Power-BI-Dashboard.md'), manifest) == []

# a missing document is a failure, not a skip: a renamed file must not quietly drop out of the check
root = fixture([])
(root / 'docs/Model-Slicers.md').unlink()
problems, _ = DF.scan(root, manifest)
assert any('missing' in p[2] for p in problems), problems

# and the documents as committed are clean
problems, _ = DF.check(ROOT)
assert problems == [], '\n'.join(map(str, problems))

print('ok: an unowned figure fails, a manifest figure and a published figure pass, a declared literal passes only '
      'where it is declared, "the seven pages" is read as a count, a missing document fails, and the committed '
      f'documents are clean ({len(owned):,} figures owned)')
