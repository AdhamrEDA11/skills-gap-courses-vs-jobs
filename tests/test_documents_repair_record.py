"""The record's documents answer is corrected from the published run itself, and a later build is named as the repair.

On 16 December 2026 the record said documents_conclusion "skipped" for run 49735334800 - a run that refreshed nothing -
while the day it describes was published by run 49709566989, whose documents job failed and whose PDFs were rebuilt by
docs-pdf run 49734365067. A record that looks like an answer and is not one is worse than silence, so the answer comes
from the run itself. These tests use a fake GitHub, so they test the reading and the decision, not the network.

Run: python tests/test_documents_repair_record.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import record_documents_repair  # noqa: E402


def fake(conclusion='failure', created='2026-12-16T03:58:00Z', docs_pdf='2026-12-16T06:20:00Z'):
    """An opener that answers like GitHub: one run, its documents job, and the docs-pdf builds."""
    def opener(req, timeout=None):
        url = req.full_url
        if '/jobs' in url:
            body = {'jobs': [{'name': 'refresh', 'conclusion': 'success'},
                             {'name': 'documents', 'conclusion': conclusion}]}
        elif '/actions/workflows/docs.yml/runs' in url:
            body = {'workflow_runs': [{'id': 49734365067, 'created_at': docs_pdf,
                                       'html_url': 'https://github.com/x/actions/runs/49734365067'}]}
        else:
            body = {'id': 49709566989, 'created_at': created}
        payload = json.dumps(body).encode('utf-8')

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return payload
        return Response()
    return opener


def record():
    return {'run': '49735334800', 'outcome': 'no refresh needed', 'refresh': 'skipped',
            'documents_conclusion': 'skipped', 'attempted_at_display': '16 December 2026, 06:30 UTC',
            'last_publication': {'run': '49709566989', 'run_date': '2026-12-16'}}


def a_skipped_answer_is_corrected_and_the_repair_named():
    out = record_documents_repair.reconcile(record(), opener=fake())
    assert out['documents_conclusion'] == 'failure', out
    assert out['documents_conclusion_run'] == '49709566989', out
    assert 'read from GitHub' in (out.get('documents_conclusion_from') or ''), out
    assert out['documents_repair']['run'] == '49734365067', out
    assert out['documents_repair']['after_run'] == '49709566989', out
    assert out['documents_repair']['at_display'] == '16 December 2026, 06:20 UTC', out


def a_passing_documents_job_records_no_repair():
    out = record_documents_repair.reconcile(record(), opener=fake(conclusion='success'))
    assert out['documents_conclusion'] == 'success', out
    assert out.get('documents_repair') is None, f'a repair was recorded for a day whose documents job passed: {out}'


def a_build_older_than_the_publication_is_not_a_repair():
    out = record_documents_repair.reconcile(record(), opener=fake(docs_pdf='2026-12-15T06:20:00Z'))
    assert out['documents_conclusion'] == 'failure', out
    assert out.get('documents_repair') is None, f'a build from before the publication was called its repair: {out}'


def an_unreadable_api_leaves_the_record_alone():
    def broken(req, timeout=None):
        raise OSError('network down')
    before = record()
    out = record_documents_repair.reconcile(before, opener=broken)
    assert out == before, f'the record was changed on a guess: {out}'


def main():
    for test in (a_skipped_answer_is_corrected_and_the_repair_named, a_passing_documents_job_records_no_repair,
                 a_build_older_than_the_publication_is_not_a_repair, an_unreadable_api_leaves_the_record_alone):
        test()
        print(f'ok  {test.__name__}')
    print('4 passed')


if __name__ == '__main__':
    main()
