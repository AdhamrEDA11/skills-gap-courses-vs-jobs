import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Fill poster/poster.template.html from the published exports and render poster.html, .png and .pdf.

  python pipeline/docs/build_poster.py

Every figure on the poster is read from data/exports of the current run, so the poster cannot disagree with the site."""
import subprocess
from pathlib import Path
import pandas as pd
import gate_tally as GT

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'data' / 'exports'
fs = pd.read_csv(EX / 'mart_family_summary.csv')
ds = pd.read_csv(EX / 'dim_source.csv')
_G = GT.tally(pd.read_csv(EX / 'gate_results.csv').to_dict('records'))
vals = {
    'COURSES': f"{len(pd.read_csv(EX / 'stg_course.csv')):,}",
    'JOBS': f"{int(fs.jobs_all_sources.sum()):,}",
    'NSK': str(len(pd.read_csv(ROOT / 'reference' / 'skill_dictionary.csv'))),
    'FAM': str(len(fs)),
    'GATES': str(_G['total']),
    'GATES_PASSED': str(_G['passed']),
    'NSRC': str(len(ds)),
    'NJOB': str((ds.kind == 'job').sum()),
    'NCAT': str((ds.kind == 'course').sum()),
}
html = (ROOT / 'poster' / 'poster.template.html').read_text(encoding='utf-8')
for k, v in vals.items():
    html = html.replace('{' + k + '}', v)
assert '{' not in html.split('</style>')[1], 'unfilled token'
out = ROOT / 'poster' / 'poster.html'
out.write_text(html, encoding='utf-8')
chrome = 'google-chrome'
base = [chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars']
subprocess.run(base + ['--window-size=1800,1500', f"--screenshot={ROOT / 'poster' / 'poster.png'}", out.as_uri()], check=True, capture_output=True)
subprocess.run(base + ['--no-pdf-header-footer', f"--print-to-pdf={ROOT / 'poster' / 'poster.pdf'}", out.as_uri()], check=True, capture_output=True)
print('poster built', vals)
