"""Protect the single data identity used by both guide release paths."""
import sys
import tempfile
import json
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/docs'))
import guide_release as release


def rejects(fn, detail):
    try:
        fn()
    except ValueError as exc:
        assert detail in str(exc), exc
    else:
        raise AssertionError(f'Missing rejection for {detail}')


day = '2025-01-31'
commit = 'a' * 40
release.check_source('7', commit, [day] * 4, '7')
rejects(lambda: release.check_source('8', commit, [day] * 4, '7'), 'Source run')
rejects(lambda: release.check_source('7', commit, [day, '2025-02-01'], '7'), 'dates')
rejects(lambda: release.check_source('7', '', [day] * 4, '7'), 'data commit')

# The release asset must be the exact file tested before upload, even if the
# document text and first-page provenance survived a change to the PDF bytes.
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / 'guide.pdf'
    pdf.write_bytes(b'tested bytes')
    stamp = Path(tmp) / 'stamp.json'
    stamp.write_text('{}')
    with patch.object(release, 'STAMP', stamp), patch.object(release, 'PDF', pdf):
        release.verify_bytes({}, seal=True)
        record = json.loads(stamp.read_text())
        release.verify_bytes(record, seal=False)
        pdf.write_bytes(b'edited bytes')
        rejects(lambda: release.verify_bytes(record, seal=False), 'PDF bytes')

daily = (ROOT / '.github/workflows/daily.yml').read_text()
manual = (ROOT / '.github/workflows/docs.yml').read_text()
assert 'vars.BUILD_DOCUMENTS' not in daily
for workflow in (daily, manual):
    build = workflow.index('build_powerbi.py --guide-only')
    seal = workflow.index('guide_release.py seal')
    upload = workflow.index('gh release upload')
    assert build < seal < upload
    assert 'doc_stamp.py --write' in workflow[build:seal]
    assert 'test_guide_names_the_data' in workflow[upload:]
    assert 'gh release download' in workflow[upload:]
    assert 'guide_release.py verify' in workflow[upload:]
    assert 'pipeline/ops/pdf_release.py --verify' in workflow[upload:]
assert 'git add docs/run_stamp.json' in manual
# The site commit stages the stamp, and beside it only the two documents the run writes from its own export set: the
# staging test removes those two by name and then requires the stamp to be the only name left, so a third document the
# build touched still fails the commit. (The gate that reads the figures is doc_numbers.py --write, above it.)
assert ('git diff --cached --name-only -- docs Analysis-and-Design | grep -vxF -e docs/phases/03_quality_gate_results.md '
        '-e docs/reference/data_dictionary.md') in daily, 'the site commit no longer stages the stamp beside the two run-written documents'
assert '= docs/run_stamp.json' in daily, 'the site commit no longer requires the stamp to be the only other document'
print('Guide release rejects stale data dates, wrong runs, missing commits and changed PDF bytes.')
