"""Check the published data, DAX reference and page footers as one release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.request

import doc_stamp

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / 'docs/pdf/DAX-Measures.pdf'
STAMP = ROOT / 'docs/run_stamp.json'
SITE = 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_source(run, commit, dates, expected_run):
    check(str(run).isdigit() and str(run) == str(expected_run), 'Source run differs from the publication')
    check(re.fullmatch('[0-9a-f]{40}', commit or ''), 'Missing data commit')
    check(bool(dates[0]) and len(set(dates)) == 1, f'Different data dates: {dates}')


def source():
    pub = json.loads(read('data/published/manifest.json'))
    manifest = json.loads(read('data/history/run_manifest.json'))
    current = doc_stamp.current()
    provenance = doc_stamp.provenance()
    dates = [pub['run_date'], manifest['run_date'], current['run_date'], provenance['data_cutoff']]
    expected = os.environ.get('GITHUB_RUN_ID')
    if (ROOT / 'data/exports/published_run.json').exists():
        publication = json.loads(read('site/last_attempt.json'))['last_publication']
        expected = publication['run']
        dates.append(publication['run_date'])
    check_source(provenance['run_id'], provenance['commit'], dates, expected)
    return provenance, current, manifest


def verify(seal=False):
    import check_guide_rebuild as guide
    import check_pdfs
    stamp = json.loads(STAMP.read_text(encoding='utf-8'))
    run = doc_stamp.current()
    manifest = json.loads(read('data/history/run_manifest.json'))
    published = json.loads(read('data/published/manifest.json'))
    check(stamp['complete'] and stamp['documents'] == doc_stamp.digest(), 'Incomplete or modified guide')
    check(stamp['run_ts'] == run['run_ts'], 'Run timestamp changed')
    check_source(stamp['run_id'], stamp['commit'],
                 [stamp['run_date'], stamp['data_cutoff'], run['run_date'], manifest['run_date'],
                  published['run_date']], os.environ.get('DATA_RUN_ID', stamp['run_id']))
    if seal:
        provenance, _, _ = source()
        for field in ('commit', 'data_cutoff', 'run_id'):
            check(stamp[field] == provenance[field], f'Wrong source {field}')
    check(PDF.is_file(), 'Missing DAX PDF')
    errors = guide.day_problems(stamp, run['run_date'], [guide.printed_by(PDF.name)])
    check(not errors, str(errors))
    md = ROOT / 'docs/DAX-Measures.md'
    check(check_pdfs.has_keyword(PDF, 'dax:' + check_pdfs.doc_hash(md)), 'PDF does not match its Markdown')
    digest = verify_bytes(stamp, seal)
    print(f"Verified {PDF.name} / {stamp['run_date']} / {stamp['run_id']} / {stamp['commit']} / {digest}")


def verify_bytes(stamp, seal):
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    if seal:
        stamp['pdf_sha256'] = digest
        STAMP.write_text(json.dumps(stamp, indent=2) + '\n', encoding='utf-8')
    check(digest == stamp['pdf_sha256'], 'PDF bytes differ from the tested file')
    return digest


def live():
    stamp = json.loads(STAMP.read_text(encoding='utf-8'))
    manifest = json.loads(read('data/history/run_manifest.json'))
    day = stamp['data_cutoff']
    check(day == manifest['run_date'], 'Manifest and guide dates disagree')
    expected = f"Documents built from the {day} data (run {stamp['run_id']})"
    pages = sorted((ROOT / 'site').glob('*.html'))
    check({'index.html', 'p1.html', 'p5.html', 'sources.html'} <= {p.name for p in pages}, 'Missing pages')
    for path in pages:
        check(expected in path.read_text(encoding='utf-8'), f'Wrong footer in {path.name}')
    for attempt in range(10):
        try:
            for path in pages:
                url = SITE + path.name + '?verify=' + str(time.time_ns())
                with urllib.request.urlopen(url, timeout=25) as response:
                    check(response.read() == path.read_bytes(), f'Pages has not served the tested {path.name} yet')
            with urllib.request.urlopen(SITE + 'Dashboard/live.json?verify=' + str(time.time_ns()), timeout=25) as r:
                feed = json.load(r)
            check(feed['latest'] == day, 'Dashboard feed has a different day')
            check(feed['published'] == json.loads(read('data/published/manifest.json'))['generated_at'],
                  'Dashboard feed has a different publication timestamp')
            print(f"Verified {len(pages)} live pages and feed on {day}: "
                  f"{manifest['postings']} postings and {manifest['courses']} courses")
            return
        except (ValueError, OSError) as exc:
            if attempt == 9:
                raise
            print(f'Waiting for Pages ({exc})', flush=True)
            time.sleep(12)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('pin', 'seal', 'verify', 'live'))
    action = parser.parse_args().action
    if action == 'pin':
        record, _, _ = source()
        for path in ('data/history/pipeline_run.csv', 'data/published/manifest.json'):
            original = subprocess.check_output(['git', 'show', record['commit'] + ':' + path], cwd=ROOT)
            check(original == (ROOT / path).read_bytes(), 'Not the data commit for ' + path)
        print(record['commit'])
    elif action == 'live':
        live()
    else:
        verify(seal=action == 'seal')
