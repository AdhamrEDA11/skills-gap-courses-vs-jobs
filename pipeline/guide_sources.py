"""Keep guide instructions in Git and fill changing metrics only for release builds."""
import json
import re
from pathlib import Path
import doc_numbers as dn

ROOT = Path(__file__).resolve().parents[1]
REPORT = 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/Dashboard/Skills-Gap-Interactive.html'
SOURCES = {'docs/Dashboard-Page-Spec.md','docs/Power-BI-Dashboard.md','docs/Model-Slicers.md',
           dn.DAX_DOC, dn.ROW_DOC}
NUMBERS = 'docs/Page1-Numbers.md'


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
