"""Check live prose and the generated DAX reference without recreating obsolete guides."""
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import doc_figures as DF
import guide_sources as guides
import run_manifest as RM
import star_files


def exercise_prose(root):
    # Keep the required files explicit. A missing live document must still fail.
    readme, index = 'README.md', 'docs/README.md'
    expected = {readme, index, 'poster/poster.template.html'}
    assert set(DF.DOCS) == expected, DF.DOCS
    for name in expected:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('', encoding='utf-8')

    site = root / 'site'
    site.mkdir()
    (site / 'p8.html').write_text(
        '<svg><path d="M535.7,319.1L535.4,318.9 4,317"/></svg><p>Share 11.3% (2,144).</p>',
        encoding='utf-8')
    published = RM._site_figures(root)
    assert '4,317' not in published and {'11.3%', '2,144'} <= set(published), published
    manifest = dict(postings=1234, pages=8, pages_word='eight', model_tables=23,
                    model_relationships_total=33, table_rows={'dim_course': 8031},
                    site_figures=published)
    owners = DF.owned(manifest)
    assert owners['1,234'] == 'postings'
    assert owners['8,031'] == 'table_rows[dim_course]'
    assert owners['2,144'] == 'the site'

    def scan(text, doc=readme):
        (root / doc).write_text(text, encoding='utf-8')
        try:
            return DF.scan(root, manifest)[0]
        finally:
            (root / doc).write_text('', encoding='utf-8')

    assert scan('Current postings 1,234. Share 11.3% (2,144).') == []
    assert scan('Current postings 1,234.\nCourses 987,654.') == [(readme, 2, '987,654')]
    with patch.dict(DF.LITERALS[readme], {'123,456': 'fixture threshold'}):
        assert scan('Threshold 123,456.') == []
        assert scan('Threshold 123,456.', index) == [(index, 1, '123,456')]
    assert scan('Threshold 123,456.') == [(readme, 1, '123,456')]

    # A value owned by another key must fail even if both numbers exist.
    sentence = "checked against the {} relationships and the last run's exports"
    problems = scan(sentence.format(manifest['model_tables']), index)
    assert len(problems) == 1 and problems[0][:2] == (index, 1), problems
    assert '23 relationships' in problems[0][2] and '33 relationships' in problems[0][2], problems
    assert scan(sentence.format(manifest['model_relationships_total']), index) == []

    (root / index).write_text('See the seven-page report.', encoding='utf-8')
    errors = DF.words(root, manifest)
    assert len(errors) == 1 and 'seven-page report' in errors[0][2], errors
    (root / index).write_text('See the eight-page report.', encoding='utf-8')
    assert DF.words(root, manifest) == []
    (root / index).unlink()
    assert DF.scan(root, manifest)[0] == [(index, 0, 'the document is missing')]

    # Keep generated-count diagnostics covered with an isolated synthetic builder.
    assert DF.GENERATED == {}
    sample = 'docs/sample.md'
    with patch.dict(DF.GENERATED, {sample: 'fixture_builder'}):
        (root / sample).write_text('`dim_course` 8,029', encoding='utf-8')
        errors = DF.generated_counts(root, manifest)
        assert len(errors) == 1 and errors[0][:2] == (sample, 1), errors
        assert all(s in errors[0][2] for s in ('8,029', '8,031', 'fixture_builder', 'table_rows[dim_course]'))
        (root / sample).write_text('`dim_course` 8,031', encoding='utf-8')
        assert DF.generated_counts(root, manifest) == []

    # The poster is the one document scanned the other way round: it must state no figure at all, so a figure the
    # manifest owns is still a failure there, and the styling it is drawn with is not a figure.
    poster = root / 'poster/poster.template.html'
    style = '<style>.chev{clip-path:polygon(0 0,calc(100% - 22px) 0,100% 50%,0 100%)}</style>'
    poster.write_text(style + '<p>Skills Gap: Courses vs Jobs</p>', encoding='utf-8')
    assert [p for p in DF.scan(root, manifest)[0] if p[0] == 'poster/poster.template.html'] == []
    poster.write_text(style + '<p>Skills Gap</p><p>1,234 postings</p>', encoding='utf-8')
    found = [p for p in DF.scan(root, manifest)[0] if p[0] == 'poster/poster.template.html']
    assert len(found) == 1 and '1,234' in found[0][2], found
    poster.write_text('', encoding='utf-8')


def exercise_guide(root):
    # Release and compact modes must work with just the DAX reference.
    assert guides.SOURCES == {'docs/DAX-Measures.md'}
    source = (ROOT / guides.MEASURES).read_text(encoding='utf-8')
    assert source == star_files.reference_text(), 'regenerate the DAX reference from the model'
    prose = re.sub(r'```dax\n.*?\n```', '', source, flags=re.S)
    assert not DF.FIGURE.search(prose), 'keep daily observations out of the DAX reference'
    path = root / guides.MEASURES
    path.parent.mkdir()
    path.write_text(source, encoding='utf-8')
    manifest = root / 'data/history/run_manifest.json'
    manifest.parent.mkdir(parents=True)
    for compact, count in ((False, 1234), (True, 5678)):
        manifest.write_text(json.dumps({'postings': count}), encoding='utf-8')
        guides.render(root, compact)
        assert path.read_text(encoding='utf-8') == source
        assert list(path.parent.iterdir()) == [path]


with TemporaryDirectory() as tmp:
    exercise_prose(Path(tmp))
with TemporaryDirectory() as tmp:
    exercise_guide(Path(tmp))
# Fresh checkouts have no private course rows. Verify the committed record
# against the release there. A refresh independently rebuilds it from exports.
if (ROOT / 'data/exports/stg_course.csv').is_file():
    problems, manifest = DF.check(ROOT)
else:
    record = json.loads((ROOT / 'data/history/run_manifest.json').read_text(encoding='utf-8'))
    release = json.loads((ROOT / 'data/published/manifest.json').read_text(encoding='utf-8'))
    assert record['run_date'] == release['run_date'], 'the committed records describe different days'
    problems, manifest = DF.check(ROOT, record)
assert problems == [], '\n'.join(map(str, problems))
for key in ('hardware_sample_share', 'hardware_himalayas_share'):
    assert f'{manifest[key]:.1f}%' in DF.owned(manifest)
print('ok: figure ownership, bound claims, missing prose, generated counts and the DAX-only guide')
