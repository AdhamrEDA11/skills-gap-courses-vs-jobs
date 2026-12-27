#!/usr/bin/env python3
"""The dashboard's pay panel reads one committed feed, and the Pages build cannot make it.

`site/Dashboard/salary_by_family.csv` is written by the daily run from the salary rows the pay page prints, and it is
committed with the pages: the Pages workflow builds the dashboard feed on a fresh clone and never runs the notebook, so
a feed that is not in the tree is a deploy that cannot start. On 27 December 2026 the path was listed in `.gitignore`,
`interactive_dashboard.py` raised "salary_by_family.csv is missing" on both merges that day, and the deploy failed with
the site still serving the previous build - including the pages those merges had retired.

So: the path is not ignored, the file is in the tree with the header the dashboard reads, and the notebook still writes
it. The Pages build's own run of interactive_dashboard.py is the gate on the numbers; this one is about the file being
there at all.
"""
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / 'site' / 'Dashboard' / 'salary_by_family.csv'
HEADER = ['role_family', 'postings', 'median', 'p25', 'p75']


def main():
    ignored = [line.strip() for line in (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()]
    assert '/site/Dashboard/salary_by_family.csv' not in ignored, (
        'the pay feed is in .gitignore again: a fresh clone then has no feed, the Pages build raises '
        '"salary_by_family.csv is missing", and the site keeps serving the previous deploy')
    assert FEED.exists(), f'{FEED} is missing from the tree; the Pages build reads it and cannot build it'
    with FEED.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == HEADER, f'header is {reader.fieldnames}, the dashboard reads {HEADER}'
        rows = list(reader)
    assert len(rows) >= 5, f'only {len(rows)} pay rows: the panel would be empty or near it'
    for row in rows:
        postings, median, p25, p75 = (int(row[key]) for key in ('postings', 'median', 'p25', 'p75'))
        assert postings > 0, f'{row["role_family"]} has {postings} postings behind its pay row'
        assert p25 <= median <= p75, f'{row["role_family"]} states p25 {p25}, median {median}, p75 {p75}'
    notebook = json.loads((ROOT / 'notebooks' / '06_site_and_docs.ipynb').read_text(encoding='utf-8'))
    written = [c for c in notebook['cells'] if 'salary_by_family.csv' in ''.join(c['source'])]
    assert written, 'no cell writes salary_by_family.csv, so the committed feed would never be updated by a run'
    print(f'ok the pay feed is committed ({len(rows)} families) and the notebook writes it')


if __name__ == '__main__':
    main()
