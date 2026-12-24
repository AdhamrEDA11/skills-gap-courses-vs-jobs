"""Keep guide instructions in Git and fill changing metrics only for release builds."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import re
from pathlib import Path
import doc_numbers as dn

ROOT = Path(__file__).resolve().parents[2]
REPORT = 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/Dashboard/Skills-Gap-Interactive.html'
SOURCES = {'docs/Dashboard-Page-Spec.md','docs/Power-BI-Dashboard.md','docs/Model-Slicers.md',
           dn.DAX_DOC, dn.ROW_DOC}
NUMBERS = 'docs/Page1-Numbers.md'


MEASURES = 'docs/DAX-Measures.md'
QUALITY = 'docs/phases/03_quality_gate_results.md'
COVERAGE = 'docs/project/07_source_mapping.md'
HEALTH = '[Dashboard trends](' + REPORT + '#p7)'
GATE_DETAILS = '[Quality checks](https://adhamreda11.github.io/skills-gap-courses-vs-jobs/p7.html)'


def replace_section(text, start, end, body):
    head, found, rest = text.partition(start)
    _, closed, tail = rest.partition(end)
    if not found or not closed:
        raise ValueError('Missing document markers: ' + start)
    return head + start + '\n' + body + '\n' + end + tail


def stable_purpose(text):
    # Bring forward legacy exports without altering the expressions.
    return re.sub(r'Only Single Country Jobs adds up to a real posting count \([\d,]+ of [\d,]+\)\. '
                  r'Single plus listed \([\d,]+\) is NOT a posting count and no total may add them',
                  "Use Single Country Jobs to count postings assigned to one country. Never add listed mentions to the posting count", text)


def stable_measures(text):
    # Retain the DAX queries, model and field definitions. The PDF carries
    # the worked example that the builder calculates for each publication.
    text = stable_purpose(text)
    rules = """
### 3.1 One day at a time

Select one snapshot date. Adding daily posting counts would count a listing again on every day it appears.

### 3.2 One total

Use `[Total Jobs]` for posting volume. A posting can mention several skills and several countries. Summing the skills or country mentions would count that posting more than once. Count catalog entries by course key.

### 3.3 Denominators

Market demand divides matching postings by all current postings. Supply divides matching catalog entries by all catalog entries. Family hiring shares use unfiltered feeds. Country shares specify whether the denominator covers all jobs or only jobs assigned to one country.

### 3.4 The gap index and its 0.005 floor

`gap_index = demand_share / max(supply_share, 0.005)`. Family and country measures use their own demand denominators. Keep the supply denominator market-wide and compare like populations.

[View the latest figures](""" + REPORT + """) · [Worked DAX examples](https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/releases/download/docs-pdf/DAX-Measures.pdf)
"""
    return replace_section(text, '## 3. Rules that keep totals honest', '### 3.5 Column types in the exports', rules)


def gate_guide(root, text, compact):
    marker = '## 5. Advisory flags in this run\n\n'
    if marker not in text:
        raise ValueError('Quality gate section missing')
    if compact:
        summary = 'See ' + HEALTH + ' for the latest counts.'
        flags = 'See ' + GATE_DETAILS + ' for the checks and affected sources.'
    else:
        if GATE_DETAILS not in text:
            return text  # The daily notebook already wrote the complete guide.
        import csv
        import gate_tally
        manifest = json.loads((root / 'data/history/run_manifest.json').read_text())
        with (root / 'data/history/gate_results.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = [r for r in csv.DictReader(f) if r['run_date'] == manifest['run_date']]
        counts = gate_tally.tally(rows)
        if not rows or any(counts[k] != manifest['gates_' + k] for k in
                           ['passed', 'failed_blocking', 'failed_advisory', 'not_checked']):
            raise ValueError('The quality report and the run manifest disagree')
        summary = ('**' + gate_tally.headline(counts) + '.** The ' + str(counts['failed_advisory']) +
                   ' advisory flags are named in section 5 and on the health page: recorded, not counted as a pass '
                   'and not counted as a failure. A gate the run did not check covers nothing in that run.')
        advisory = [r for r in rows if r['severity'] == 'advisory' and not gate_tally.is_pass(r['passed'])]
        advisory.sort(key=lambda r: (int(re.search(r'\d+', r['gate'])[0]), r['scope']))
        flags = 'No advisory flag this run.'
        if advisory:
            flags = 'These are recorded and shown, and they did not stop the run:\n\n| Gate | Source | What it measured |\n|---|---|---|\n'
            flags += '\n'.join('| {} | {} | {} |'.format(r['gate'], r['scope'], r['detail'].replace('|','/')) for r in advisory)
    text = replace_section(text, '## 1. Summary\n', '\nGates are defined in', summary)
    return text.split(marker)[0] + marker + flags + '\n'


def technical_sources(root, compact):
    """Refresh the Power BI guide's own sources, and leave the project documents alone.

    Until 24 December 2026 this also rewrote the quality report and the coverage paragraph of the source mapping with
    the run's counts. The documents state no figures now and are not rebuilt by a run, so a step that filled figures
    back into them would undo the one rule they follow. The guide still carries the run's figures, because a guide is
    read beside the model it describes.
    """
    guide = root / MEASURES
    guide.write_text(stable_measures(guide.read_text(encoding='utf-8')), encoding='utf-8')


def transform(rel, text, manifest, compact):
    """The known sentences are defined in doc_numbers. Preserve all other guide text."""
    for rule in dn.SPEC:
        # The longer recruiting rule contains the entire shorter sentence.
        if rule['doc'] != rel or rule['name'] == 'recruiting is the top hard skill':
            continue
        template = rule['template']
        if compact:
            # Keep the metric names and the manual instructions around them.
            text, hits = re.subn(rule['pattern'], lambda _: template, text)
            if hits != 1:
                raise ValueError((rule['name'], hits))
        elif template in text:
            values = {k: dn.fmt(manifest, k, v) for k,v in rule['kinds'].items()}
            text = text.replace(template, template.format(**values))
    if rel == dn.DAX_DOC:
        def dax(match):
            metric = dn.DAX.get(match['label'])
            if not metric:
                return match[0]
            return match['prefix'] + ('{' + metric[0] + '}' if compact else dn.fmt(manifest,*metric))
        text = re.sub(dn.DAX_LINE.pattern, dax, text, flags=re.M)
    if rel == dn.ROW_DOC:
        def replace_row(m):
            key = m[1]
            return '`'+key+'` '+('{rows}' if compact else format(manifest['table_rows'][key], ','))
        text = ''.join(re.sub(r'`([a-z_]+)` (?:\d+(?:,\d{3})*|\{rows\})',replace_row,line)
                       if dn.ROW_LINE.search(line) else line for line in text.splitlines(True))
    return text


def render(root=ROOT, compact=False):
    manifest = json.loads((root / 'data/history/run_manifest.json').read_text())
    output = {}
    for name in sorted(SOURCES):
        path = root / name
        raw = path.read_text(encoding='utf-8')
        text = transform(name, raw, manifest, compact)
        if compact:
            # Require the next build to be able to reconstruct the tested prose.
            rebuilt = transform(name, text, manifest, False)
            if transform(name, rebuilt, manifest, True) != text:
                raise ValueError('Non-reversible guide template: '+name)
        output[path] = text
    for path,text in output.items():
        path.write_text(text, encoding='utf-8')
    technical_sources(root, compact)
    if compact:
        index = root / 'docs/README.md'
        text = index.read_text(encoding='utf-8').replace('[md](Page1-Numbers.md)', '[dashboard]('+REPORT+')')
        index.write_text(text, encoding='utf-8')
        (root / NUMBERS).unlink(missing_ok=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--compact', action='store_true')
    render(compact=parser.parse_args().compact)
