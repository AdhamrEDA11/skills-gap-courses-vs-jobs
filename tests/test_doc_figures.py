"""Every figure a hand-written document states must be one the run owns (pipeline/docs/doc_figures.py).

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
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import doc_figures as DF
import run_manifest as RM

# A number inside markup is not a figure the site published. Page 8 draws its maps as inline SVG, and until 12 December
# 2026 the scrape read the whole HTML, so 3,760 of the 4,201 numbers it collected were path coordinates: the guide could
# quote 6 December's pair count, 2,331, and the check called it the run's because a curve passed through those digits.
site = Path(tempfile.mkdtemp())
(site / 'site').mkdir()
(site / 'site' / 'p8.html').write_text(
    '<svg><path d="M535.7,319.1L535.4,318.9 4,317"/></svg><p>Hardware is 11.3% of the feed (2,144).</p>',
    encoding='utf-8')
published = RM._site_figures(site)
assert '4,317' not in published, f'a path coordinate is not a published figure: {published}'
assert '11.3%' in published and '2,144' in published, f'the text the page prints is: {published}'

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

# every owned figure names its owner, so a failure can say which entry should have carried it
labels = DF.owned({'postings': 24, 'table_rows': {'dim_course': 8031}, 'site_figures': ['4,321']})
assert labels['24'] == 'postings', labels.get('24')
assert labels['8,031'] == 'table_rows[dim_course]', labels.get('8,031')
assert labels['4,321'] == 'the site', labels.get('4,321')

# a generated document's row count must be the manifest's: a second builder counting its own file is a named conflict,
# not an unowned figure. This is 10 December 2026 in one assertion: the load guide printed 8,029 for dim_course while the
# manifest owned 8,031, and nothing said which script wrote which number.
#
# The map that says which document a builder writes is empty in the run since 24 December 2026, when the one generated
# document (docs/Power-BI-Sheet-Load.md, written by build_load_docs) was retired. The check still has to work the day a
# generated document comes back, so the logic is exercised against the map the run used to carry, put back afterwards:
# what is asserted here is generated_counts, not that document.
assert DF.GENERATED == {}, f'the run now carries a generated document, so this fixture has to name it: {DF.GENERATED}'
rows = {'table_rows': {'dim_course': 8031, 'stg_course': 3261}}
DF.GENERATED = {'docs/Power-BI-Sheet-Load.md': 'pipeline/docs/build_load_docs.py'}
try:
    root = fixture(['**7.** Check the row counts: `stg_course` 3,261, `dim_course` 8,029.'],
                   doc='docs/Power-BI-Sheet-Load.md')
    problems = DF.generated_counts(root, rows)
    assert len(problems) == 1, problems
    doc, line, message = problems[0]
    assert doc == 'docs/Power-BI-Sheet-Load.md' and line == 1, problems
    assert '8,029' in message and '8,031' in message and 'table_rows[dim_course]' in message, message
    assert 'pipeline/docs/build_load_docs.py' in message, message
    assert DF.generated_counts(fixture(['**7.** `stg_course` 3,261, `dim_course` 8,031.'],
                                       doc='docs/Power-BI-Sheet-Load.md'), rows) == []
finally:
    DF.GENERATED = {}

# A sentence doc_numbers binds to a named key is checked against that key, not against the set of digits the run prints
# somewhere. This is 10 December 2026: the unclassified sentence said 11.3% of the feed while the run put 11.1% in that
# row, and it passed because an unrelated value in the same run printed 11.3. The collision is still in the manifest
# below, and the stale sentence must fail anyway.
bound_manifest = {'de_share': 11.3,
                  'family_feed': {'Other / unclassified': {'feed_jobs': 2153, 'feed_share_pct': 11.1}}}
assert '11.3%' in DF.owned(bound_manifest), 'the digit set has to own 11.3% for this test to mean anything'
sentence = '3. {}% of the feed (2,153 postings) fits no family, so the unclassified group is shown, not hidden.'
root = fixture([sentence.format('11.3')], doc='docs/Dashboard-Page-Spec.md')
problems, _ = DF.scan(root, bound_manifest)
assert len(problems) == 1, problems
doc, line, text = problems[0]
assert doc == 'docs/Dashboard-Page-Spec.md' and line == 1, problems
assert '11.3%' in text and '11.1' in text, text
assert DF.scan(fixture([sentence.format('11.1')], doc='docs/Dashboard-Page-Spec.md'), bound_manifest)[0] == []

# Hardware's share of all postings and of the Himalayas feed. Page 2 draws both from mart_family_summary and the guide
# repeats them; until 11 December 2026 the manifest computed neither, so doc_figures reported the guide's figures as
# nobody's. They are the manifest's now, and this is the sentence that carried them.
assert 'hardware_sample_share' in manifest and 'hardware_himalayas_share' in manifest, sorted(manifest)
labels = DF.owned(manifest)
for key in ('hardware_sample_share', 'hardware_himalayas_share'):
    assert f'{manifest[key]:.1f}%' in labels, (key, labels.get(f'{manifest[key]:.1f}%'))
import doc_numbers as DN
swing_word = DN.WORDS[int(round(manifest['hardware_sample_share'] - manifest['hardware_himalayas_share']))]
swing = ('- The ranking is partly a board effect: hardware and research is {}% of the sample and {}% of one board, '
         'a {} point swing.')
root = fixture([swing.format(f"{manifest['hardware_sample_share']:.1f}",
                             f"{manifest['hardware_himalayas_share']:.1f}", swing_word)],
               doc='docs/Power-BI-Dashboard.md')
assert DF.scan(root, manifest)[0] == [], DF.scan(root, manifest)[0]
# and the swing in words is bound too: change the word alone and the sentence is no longer the run's
wrong = swing_word == 'seven' and 'eight' or 'seven'
root = fixture([swing.format(f"{manifest['hardware_sample_share']:.1f}",
                             f"{manifest['hardware_himalayas_share']:.1f}", wrong)],
               doc='docs/Power-BI-Dashboard.md')
assert len(DF.scan(root, manifest)[0]) == 1, DF.scan(root, manifest)[0]

# and the documents as committed are clean
problems, _ = DF.check(ROOT)
assert problems == [], '\n'.join(map(str, problems))

print('ok: an unowned figure fails, a manifest figure and a published figure pass, a declared literal passes only '
      'where it is declared, "the seven pages" is read as a count, a missing document fails, and the committed '
      f'documents are clean ({len(owned):,} figures owned)')
