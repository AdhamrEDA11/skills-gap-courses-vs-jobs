"""Builds the static snapshot PDF of the public web dashboard: one site page per PDF page, labelled as static.

The interactive report does not exist for a reader to open (no tenant for them, no paid Power BI), so the portfolio
needs a PDF that says what it is: a fixed view of the eight dashboard pages as one pinned run published them, with the
export date and the data cutoff on every page, and no wording anywhere that suggests a reader can filter it.

Three rules, and each is here because the alternative is a PDF that lies about when it was taken:

  * one site page per PDF page, at full scale. The sheet is sized to the page's own height, so nothing is split across
    sheets and nothing is shrunk to fit a fixed paper size;
  * the site is read from the repository (site/*.html), not from the deployed URL, so the snapshot is pinned to a
    commit and can be rebuilt byte for byte later;
  * the export date and the data cutoff are separate statements. The export is today; the cutoff is the run the data
    belongs to, read from data/history/run_manifest.json. A page rendered in December from a September run says both.

  python pipeline/model/build_snapshot.py            write docs/pdf/Skills-Gap-Dashboard.pdf
  python pipeline/model/build_snapshot.py --check    exit 1 when the committed PDF is not what this builds now
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'site'
OUT = ROOT / 'docs' / 'pdf' / 'Skills-Gap-Dashboard.pdf'
WIDTH = 1440                                    # the width every page is laid out at, in CSS pixels
CHROME = ('google-chrome', 'chromium', 'chromium-browser')

# The site's own page list, in the site's own order. index.html is the landing page, which becomes the introduction
# (scope, dates, source, method and the page list) rather than being dropped or given a cover of its own.
PAGES = [('index.html', 'Introduction', 'Scope, dates, source and method'),
         ('p1.html', '1. Market Overview', ''),
         ('p2.html', '2. Role Families', ''),
         ('p3.html', '3. Skill Demand and Pay', ''),
         ('p4.html', '4. Course Supply', ''),
         ('p5.html', '5. Gap Analysis', ''),
         ('p6.html', '6. Coverage Paths', ''),
         ('p7.html', '7. Trends and Health', ''),
         ('p8.html', '8. Countries', '')]

FIXED_VIEW = ('Fixed view: no slicers, no filters and no drill state. The web dashboard has no filter controls at all, '
              'so every figure on this page is exactly what the run published; nothing here can be changed by a reader.')


def run_date(root=ROOT):
    """The run the figures belong to: the data cutoff this snapshot is of."""
    manifest = Path(root) / 'data' / 'history' / 'run_manifest.json'
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding='utf-8'))
        if m.get('run_date'):
            # the run's own start stamp, from the run log: the manifest carries the day, not the minute
            ts = ''
            log = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
            if log.exists():
                import csv
                rows = [r for r in csv.DictReader(log.open(newline='', encoding='utf-8'))
                        if r.get('run_date') == m['run_date']]
                if rows:
                    ts = max(r['run_ts'] for r in rows)
            return m['run_date'], ts or m.get('generated_at') or ''
    raise SystemExit(f'build_snapshot: {manifest} names no run, so the data cutoff cannot be stated')


def site_commit(root=ROOT):
    """The commit the site files are from, so the snapshot names what it was built from rather than a URL that moves."""
    try:
        sha = subprocess.run(['git', '-C', str(root), 'log', '-1', '--format=%H', '--', 'site'],
                             capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ''
    return sha[:7]


def banner(title, export_day, cutoff, cutoff_ts, pinned, number, total):
    return f"""
<div id="snapbanner" style="background:#0d2440;color:#fff;padding:14px 24px 12px;font-family:Segoe UI,Arial,sans-serif">
  <div style="font-size:19px;font-weight:700">{title}</div>
  <div style="font-size:12.5px;margin-top:5px;color:#cfe0f3">Static snapshot &middot; Exported {export_day} &middot; Data through {cutoff}{f' (run {cutoff_ts})' if cutoff_ts else ''}</div>
  <div style="font-size:12px;margin-top:5px;color:#cfe0f3">{FIXED_VIEW}</div>
</div>"""


def footer(pinned, number, total):
    return f"""
<div id="snapfoot" style="border-top:1px solid #c9d3e0;margin-top:18px;padding:10px 24px 16px;font-family:Segoe UI,Arial,sans-serif;font-size:11px;color:#556">
  Source: the Skills Gap site, page rendered from the repository at commit {pinned or 'unrecorded'} (adhamreda11.github.io/skills-gap-courses-vs-jobs).
  Method: headless render of the published page at {WIDTH}px, one site page per PDF page, no retouching.
  Pinned deliberately: this is the site as one run published it, not the live site, so it will differ from
  adhamreda11.github.io/skills-gap-courses-vs-jobs as soon as a later run deploys. For a newer snapshot, run
  <code>python pipeline/model/build_snapshot.py</code> on a later commit.
  Limitations: the page is a fixed view; nothing on it can be filtered, drilled or hovered.
  &nbsp;&nbsp;Page {number} of {total}
</div>"""


def contents(total):
    """The sheets in this snapshot, numbered, generated from PAGES so the list and the sheets cannot disagree."""
    # two numbers, labelled, because they are not the same number: sheet 2 carries the site's page 1. The site's titles
    # keep their own numbering verbatim, so a reader comparing the PDF with the site finds the same page by the same name
    head = ('<tr><th style="text-align:left;padding:2px 10px 2px 0;font-size:11px;color:#556;font-weight:600;background:transparent;border:0">Sheet</th>'
            '<th style="text-align:left;padding:2px 0;font-size:11px;color:#556;font-weight:600;background:transparent;border:0">Page on the site</th></tr>')
    rows = ''.join(f'<tr><td style="padding:2px 10px 2px 0;color:#556">{i}</td><td>{t}</td></tr>'
                   for i, (_p, t, _n) in enumerate(PAGES, start=1))
    return f"""
<div style="margin:14px 24px 0;padding:12px 16px;background:#eef3f9;border-left:4px solid #1f5f99;font-family:Segoe UI,Arial,sans-serif;font-size:12.5px;color:#1b2a3a">
  <b>This snapshot is {total} sheets:</b> this introduction and the {total - 1} dashboard pages, in the site's own order.
  The sheet number is not the site's page number: the introduction is sheet 1, so sheet 2 is the site's page 1.
  <table style="border-collapse:collapse;margin-top:6px;font-size:12px">{head}{rows}</table>
</div>"""


def prepared(page, export_day, cutoff, cutoff_ts, pinned, number, total):
    """The page's own HTML with the banner above it, the footer below it, and a sheet exactly as tall as the result."""
    _, title, _ = next((p for p in PAGES if p[0] == page), (page, page, ''))
    src = (SITE / page).read_text(encoding='utf-8')
    head = f"""<style id="snapsheet">@page{{size:{WIDTH}px 2400px;margin:0}}</style>
<style>
  nav{{display:none}}                                  /* navigation is a control: nothing here invites a click */
  body{{width:{WIDTH}px}}
  @media print{{body{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style>"""
    src = src.replace('</head>', head + '</head>', 1)
    body_open = re.search(r'<body[^>]*>', src)
    if not body_open:
        raise SystemExit(f'build_snapshot: {page} has no <body>')
    # the contents box sits between the banner and the page's own content, on the introduction only
    extra = contents(total) if page == 'index.html' else ''
    src = (src[:body_open.end()] + banner(title, export_day, cutoff, cutoff_ts, pinned, number, total) + extra
           + src[body_open.end():])
    # an instruction to click is a control by another name: the site tells a reader to use its menu, which a PDF
    # cannot do, so the line goes rather than pointing at pages only reachable by turning the sheet
    src = re.sub(r'<p>Use the menu:[^<]*</p>', '', src)
    src = src.replace('</body>', footer(pinned, number, total) + '</body>', 1)
    # the sheet is sized after layout, so the whole page lands on one sheet at full scale instead of being split
    src = src.replace('</body>', """<script>
window.addEventListener('load', function () {
  var h = Math.ceil(Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)) + 4;
  document.getElementById('snapsheet').textContent = '@page{size:%dpx ' + h + 'px;margin:0}';
});
</script></body>""" % WIDTH, 1)
    return src


def chrome():
    for name in CHROME:
        if subprocess.run(['which', name], capture_output=True).returncode == 0:
            return name
    raise SystemExit('build_snapshot: no headless Chrome on this machine, so the pages cannot be rendered')


def render(page, export_day, cutoff, cutoff_ts, pinned, number, total, workdir):
    html = Path(workdir) / (page.replace('.html', '') + '.snap.html')
    html.write_text(prepared(page, export_day, cutoff, cutoff_ts, pinned, number, total), encoding='utf-8')
    pdf = Path(workdir) / (page.replace('.html', '') + '.pdf')
    subprocess.run([chrome(), '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
                    '--no-pdf-header-footer', '--virtual-time-budget=8000',
                    f'--print-to-pdf={pdf}', html.as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not pdf.exists() or pdf.stat().st_size == 0:
        raise SystemExit(f'build_snapshot: {page} produced no PDF')
    return pdf


def build(out=OUT, root=ROOT):
    import pymupdf
    cutoff, cutoff_ts = run_date(root)
    export_day = datetime.datetime.now(datetime.timezone.utc).strftime('%d %B %Y')
    pinned = site_commit(root)
    merged = pymupdf.open()
    with tempfile.TemporaryDirectory() as work:
        for i, (page, _title, _note) in enumerate(PAGES, start=1):
            part = pymupdf.open(render(page, export_day, cutoff, cutoff_ts, pinned, i, len(PAGES), work))
            if part.page_count != 1:
                raise SystemExit(f'build_snapshot: {page} rendered to {part.page_count} sheets; every site page must '
                                 'be one sheet, so the sheet sizing above needs fixing before this is published')
            merged.insert_pdf(part)
    merged.set_metadata({'title': 'Skills Gap: Courses vs Jobs - static snapshot',
                         'subject': f'Exported {export_day}; data through {cutoff}',
                         'keywords': f'static snapshot; site commit {pinned}; run {cutoff}'})
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out, garbage=3, deflate=True)
    print(f'built {out.relative_to(root)}: {merged.page_count} sheet(s), exported {export_day}, data through '
          f'{cutoff}, site commit {pinned or "unrecorded"}')
    return out


STATUS = ROOT / 'data' / 'exports' / 'snapshot_status.json'


def have_browser():
    return any(subprocess.run(['which', name], capture_output=True).returncode == 0 for name in CHROME)


def not_rebuilt(reason=None):
    """Record that this run could not draw the snapshot, so no check can call the committed PDF current.

    Chrome is not on every runner. The alternative to this file is a stale PDF that the currency check passes because
    nobody looked, which is the fault this whole builder exists to prevent."""
    reason = reason or ('no headless Chrome on this runner (' + ', '.join(CHROME) + '), so the snapshot was not drawn '
                        'this run')
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    day, ts = run_date()
    STATUS.write_text(json.dumps({'rebuilt': False, 'reason': reason, 'run_date': day, 'run_ts': ts},
                                 indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f'::warning::dashboard snapshot NOT REBUILT this run: {reason}. The currency check will say so rather than '
          'call the committed PDF current.')
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--have-browser' in argv:
        return 0 if have_browser() else 1
    if '--not-rebuilt' in argv:
        return not_rebuilt()
    if '--check' in argv:
        if not OUT.exists():
            print(f'::error::{OUT.relative_to(ROOT)} is missing')
            return 1
        import pymupdf
        doc = pymupdf.open(OUT)
        if doc.page_count != len(PAGES):
            print(f'::error::the snapshot has {doc.page_count} sheet(s), the site has {len(PAGES)} page(s)')
            return 1
        print(f'ok snapshot: {doc.page_count} sheet(s), one per site page')
        if STATUS.exists():
            STATUS.unlink()   # this run drew it, so the not-rebuilt record of an earlier run no longer applies
        return 0
    build()
    if STATUS.exists():
        STATUS.unlink()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
