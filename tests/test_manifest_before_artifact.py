"""The artifact a rebuild consumes must carry the manifest of the run it came from.

The daily-data-<run_id> artifact holds data/history and data/exports, and docs-pdf fetches it over data/ before it
rebuilds the Power BI guide. The run's own manifest used to be written inside the data-commit step, which runs after the
upload, so the artifact carried the previous day's data/history/run_manifest.json: on 21 December 2026 the artifact of
run 50746942704 named 2026-12-20 while that run's data was the 21st. The guide rebuilt from it named the 20th beside a
committed guide naming the 21st, and the stale-guide check called a correct guide stale.

The property: the manifest is written before the artifact is uploaded, and the artifact carries data/history, so what a
rebuild reads is the manifest of the run the exports belong to. One writer, in one place, ahead of the upload.

On ef612f2 this fails: the write lives in the data commit, after the upload.

Run: python tests/test_manifest_before_artifact.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_manifest as RM  # noqa: E402
sys.path.insert(0, str(ROOT / 'pipeline' / 'ops'))
import workflow_steps as WF  # noqa: E402

TEXT = (ROOT / '.github' / 'workflows' / 'daily.yml').read_text(encoding='utf-8')
UPLOAD = 'name: daily-data-${{ github.run_id }}'


def main():
    up = TEXT.find(UPLOAD)
    assert up > 0, 'the workflow no longer uploads a daily-data artifact, so this test cannot judge the ordering'
    write = TEXT.rfind('run_manifest.py --write', 0, up)
    assert write > 0, (
        'nothing writes the run manifest before the daily-data artifact is uploaded, so the artifact carries the '
        'previous day\'s manifest and a rebuild names the wrong day')
    audit = TEXT.index('run: python pipeline/model/measure_audit.py')
    assert write < audit < up, 'the measure audit must read this run’s manifest before the upload'
    after = TEXT.find('run_manifest.py --write', up)
    if after > 0:
        # a second writer after the upload is allowed only as the documents step's own full write, which is not what
        # the artifact carries; the one that decides the artifact must be the one above
        between = TEXT[up:after]
        docs_start = WF.by_id(WF.load('daily.yml'), 'docs')['start']
        assert docs_start > up and after > docs_start, (
            'the manifest is written again after the artifact is uploaded outside the documents step, so which writer '
            'the artifact reflects is ambiguous')

    # the artifact step, found by id: its sentence is prose and this test only needs the step itself
    upload_body = WF.by_id(WF.load('daily.yml'), 'data_artifact')['text']
    assert 'data/history' in upload_body, (
        'the artifact does not carry data/history, so the manifest cannot travel with the exports it describes')

    # The data half runs last: a clone with no data/exports/ still answers the workflow questions above, and a fault in
    # them is not hidden behind a tree that cannot build a manifest.
    rows = list(csv.DictReader(open(ROOT / 'data' / 'history' / 'skill_daily.csv', newline='', encoding='utf-8')))
    newest = max(r['run_date'] for r in rows if r.get('run_date'))
    manifest = RM.build(root=ROOT, cross_check=False)
    assert str(manifest.get('run_date')) == newest, (
        f'the manifest names {manifest.get("run_date")} while the history carries {newest}: a rebuild reading it would '
        'state the wrong day')
    print(f'the run manifest is written before the artifact is uploaded, and it names {newest}')


if __name__ == '__main__':
    main()
