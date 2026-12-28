"""Retain daily distinct course counts when the detailed course-to-skill bridge rolls off."""
import csv
import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path('data/history/portfolio/catalog_usage.csv')
FIELDS = ('run_date', 'source', 'matched_courses')


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def counts(root):
    """Apply the portfolio's ranking rule and count each listing once per day and catalog."""
    history = root / 'data/history'
    sources = {r['course_key']: r['source'] for r in read(root / 'data/published/dim_course.csv')}
    ranked = {(r['run_date'], r['skill_id']) for r in read(history / 'mart_skill_gap.csv')
              if r['is_soft_skill'] == '0' and int(r['jobs']) >= 30}
    listings = defaultdict(set)
    for row in read(history / 'fact_course_skill.csv'):
        day, key = row['run_date'], row['course_key']
        if (day, row['skill_id']) in ranked:
            listings[day, sources[key]].add(key)
    return {pair: len(keys) for pair, keys in listings.items()}


def update(root=ROOT):
    """Replace days still in the bridge, preserve earlier counts and respect the run history window."""
    path = root / OUTPUT
    cutoff = json.loads((root / 'data/published/manifest.json').read_text(encoding='utf-8'))['run_date']
    runs = {(r['run_date'], r['source']) for r in read(root / 'data/history/pipeline_run.csv')
            if r['run_date'] <= cutoff}
    covered = {r['run_date'] for r in read(root / 'data/history/fact_course_skill.csv')}
    if cutoff not in covered:
        raise ValueError('The course bridge has no rows for the published day')
    result = {}
    if path.exists():
        for row in read(path):
            pair = row['run_date'], row['source']
            if pair in runs and pair[0] not in covered:
                if pair in result:
                    raise ValueError(f'Duplicate catalog history key {pair}')
                result[pair] = int(row['matched_courses'])
    for pair, count in counts(root).items():
        if pair in runs:
            result[pair] = count
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(FIELDS)
        writer.writerows((*pair, result[pair]) for pair in sorted(result))
    os.replace(tmp, path)
    print(f'Catalog usage through {cutoff} covers {len(result)} day and source pairs')
    return result


if __name__ == '__main__':
    update()
