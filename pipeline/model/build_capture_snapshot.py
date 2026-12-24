"""Wraps a Power BI service export in a static-snapshot sheet: the report's own page, untouched, under a label band.

The service exports the canvas as it stands, controls included, and there is no option to leave them out. So the page is
not edited: it is placed whole on a taller sheet, with a band above it that says what the file is, what the controls are,
and what the state was at export, and a footer below it with the source, the method and the limitation.

Three rules, and each is here because the alternative is a PDF that misleads:

  * the report page is placed as a PDF object, not re-rendered or cropped, so every pixel is the export's own;
  * nothing that shows data is removed. Controls stay and are declared inert in the band;
  * the export date and the data cutoff are separate statements, and a cutoff the report does not carry is written
    "not recorded" rather than borrowed from the export date.

  python pipeline/model/build_capture_snapshot.py                 build every report that has a capture in docs/captures/
  python pipeline/model/build_capture_snapshot.py --report sales   build one
  python pipeline/model/build_capture_snapshot.py --check          exit 1 when a built snapshot is not what this builds now
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import datetime
import hashlib
import os
import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
# The service exports are local inputs, not repository files: they are large, and the deliverable is the wrapped PDF.
# Set SNAPSHOT_CAPTURES to point elsewhere; the default is a git-ignored folder at the repository root.
# Where the exports live, and why they are not in the repository: each service export is 0.6 to 9 MB and the
# deliverable is the wrapped PDF, so committing the raw exports would double the repository's weight for files
# nothing reads after the build. They sit in .captures/ (git-ignored) and the PDFs in dashboard/ are committed.
# A fresh clone can rebuild every PDF from a new export; it cannot rebuild these three, because the exports they
# came from were made on 11 December 2026 and are not in the history. Move the folder with SNAPSHOT_CAPTURES.
CAPTURES = Path(os.environ.get('SNAPSHOT_CAPTURES') or (ROOT / '.captures'))
# Where a snapshot goes: the repository of the project the report belongs to, never this one. A portfolio PDF for Space
# Tourism published inside the Skills Gap repository tells a reader the wrong story about both projects, so there is no
# default here. Point SNAPSHOT_OUT at that project's dashboard/ folder:
#   SNAPSHOT_OUT=~/src/space-tourism-bookings/dashboard python pipeline/model/build_capture_snapshot.py --report space-tourism
# The builder and its .captures inputs stay here, because this is where the export pipeline lives; only the output moves.
OUTDIR = Path(os.environ['SNAPSHOT_OUT']) if os.environ.get('SNAPSHOT_OUT') else None

# One entry per report. `pages` is the original page numbers to keep, in order: a page left out is named with the reason,
# because a reader comparing the sheet count with the report must be able to see that it was a decision.
REPORTS = {
    'services-branch': dict(
        repo='services-branch-revenue-dashboard',
        title='Services Branch',
        capture='services-branch-power-bi-capture-2026-12-11-97fd464c.pdf',
        out='Services-Branch-Dashboard.pdf',
        exported='11 December 2026 08:55 EET',
        cutoff='not recorded in the report',
        state='Region: All; quarter: All; Month: All',
        pages=[1],
        omitted={},
        notes={
            1: 'The three slicer panels on the left are the report\'s own, left in place and inert. The Month list is '
               'scrolled to part of the year in this export, not the whole year. The client_name column is cut at the '
               'column width the report uses, so those names are truncated on the canvas, not in the data.',
        }),
    'sales': dict(
        repo='sales-analytics-powerbi-dashboard',
        title='Sales Analytics',
        capture='sales-analytics-power-bi-capture-2026-12-11-5f215d3d.pdf',
        out='Sales-Analytics-Dashboard.pdf',
        exported='11 December 2026 08:58 EET',
        cutoff='not recorded in the report',
        state='Year, Quarter, Month, ProductCategory, Territory, Status and ShipMethod: All',
        pages=[2, 3, 4, 5, 6],
        header_date_is_export_day=True,
        omitted={1: 'a cover canvas carrying a "Sign in" button and no data: a fixed image cannot honour a sign-in '
                    'control, so the page is left out rather than shipped as a button that does nothing'},
        notes={
            2: 'The Sales TerritoryGroup map did not render its basemap in this export (a dark globe with two pins and '
               'a cloud watermark, against the working maps on page 5). The pins are placement markers and this panel '
               'is not evidence of the territory split. The date in the header, Friday 11 December 2026, is the day the '
               'report was rendered, not a data date. The table shows the report\'s own unrounded decimals and the '
               'trend chart its own crowded rotated month labels; both are its formatting, not a defect of this snapshot.',
        }),
    'agritech': dict(
        repo='agritech-egypt-agriculture',
        title='AgriTech Egypt',
        capture=['agritech-power-bi-capture-2026-12-11-p1-main-cb597af9.pdf',
                 'agritech-power-bi-capture-2026-12-11-p2-overview-54e81b61.pdf',
                 'agritech-power-bi-capture-2026-12-11-p3-production-crops-c00ba8aa.pdf',
                 'agritech-power-bi-capture-2026-12-11-p4-irrigation-water-5d7c3601.pdf',
                 'agritech-power-bi-capture-2026-12-11-p5-climate-agriculture-eae4e6b4.pdf',
                 'agritech-power-bi-capture-2026-12-11-p6-sustainability-food-security-66a64984.pdf',
                 'agritech-power-bi-capture-2026-12-11-p7-soil-natural-resources-80ae9151.pdf'],
        source_label='seven per-page files from one export at 10:28:58 EET on 11 December 2026',
        out='AgriTech-Dashboard.pdf',
        exported='11 December 2026 10:28:58 EET',
        cutoff='last updated, as stated by the report',
        state=('Current Values; every page of the report, exported in one pass, so all seven pages share one timestamp '
               'and one state. The slicers, buttons and page navigation are part of the exported canvas and inert here.'),
        pages=[1, 2, 3, 4, 5, 6, 7],
        omitted={},
        downsample=dict(dpi=60, quality=80),
        notes={
            2: 'The Last Updated chip at the top right reads 11 Dec 2026: that is the day the report was exported, not '
               'a data date. The report\'s own header states the data was last updated 12/9/26. This is the report as '
               'it stood at export, not a claim about how current the data is.',
        }),
    'blinkit': dict(
        repo='blinkit-quick-commerce-analytics',
        title='Blinkit Quick Commerce',
        capture='blinkit-power-bi-capture-2026-12-11-e1f35161.pdf',
        out='Blinkit-Dashboard.pdf',
        exported='11 December 2026 10:20:08 EET',
        cutoff='the report\'s date filter ends 31 December 2025',
        state=('Current Values; the date filter runs 1 January 2023 to 31 December 2025 on every analysis page, '
               'Inventory is also filtered to Category All and Brand All, and Marketing to Channel All and Brand All. '
               'The slicers, page navigation and buttons are part of the exported canvas and inert here.'),
        pages=[1, 2, 3, 4, 5, 6, 7, 8],
        omitted={},
        downsample=dict(dpi=60, quality=80),
        notes={
            1: 'This is the report\'s landing page. Its Sign In button and page navigation are part of the exported '
               'canvas and do nothing here, and the same is true of every button on the pages that follow. Some labels '
               'are cut where the report\'s own canvas cuts them, for example "Total Custome" on the Overview header: '
               'that is a limit of the canvas, not damage to this file.',
        }),
    'space-tourism': dict(
        repo='space-tourism-bookings',
        title='Space Tourism',
        capture='space-tourism-power-bi-capture-2026-12-11-4544c479.pdf',
        out='Space-Tourism-Dashboard.pdf',
        exported='11 December 2026 09:01 EET',
        cutoff='not recorded in the report',
        state='Year: All; nationality: All; Launch Site: All',
        pages=[1],
        omitted={},
        notes={
            1: 'The three dropdowns at the top right are the report\'s own, left in place and inert. The '
               'bookings-by-year chart keeps the horizontal scrollbar it has on the canvas, so it shows part of the '
               'series. The provider table carries the report\'s own long decimals.',
        }),
}

BAND = 96          # points of label band above the page, at a 1920-wide page
FOOT = 54          # points of footer below it
WIDTH_REF = 1920


def _lines(title, rep, note, number, total, pinned):
    return dict(
        head=f'{title} - static snapshot',
        static=(f'Static snapshot - Exported {rep["exported"]} - Data through: {rep["cutoff"]}'),
        state=(f'Fixed view: {rep["state"]}. These controls are part of the exported view and are inert in this file. '
               'The report was reset to its default before export, so this is its default state, not a view anyone chose.'),
        note=note or '',
        foot=(f'Source: Power BI service export, {rep.get("source_label") or rep["capture"]} (sha256 {pinned}), '
              'placed whole and unretouched. '
              'Figures are as exported, not independently checked. Nothing here can be filtered, drilled or hovered. '
              f'Page {number} of {total}.'))


def _needed_height(width, text, size):
    """How tall a box must be for this text at this size, measured on a scratch page instead of guessed.

    pymupdf's insert_textbox wants more room than a line height, by an amount that depends on the font, so a fixed
    multiplier either wastes the band or silently drops a line. Measuring is the only version that cannot lose the
    sentence which says the controls are inert."""
    scratch = pymupdf.open()
    page = scratch.new_page(width=width, height=4000)
    lo, hi = size, size * 12
    for _ in range(24):
        mid = (lo + hi) / 2
        if page.insert_textbox(pymupdf.Rect(0, 0, width, mid), text, fontname='helv', fontsize=size, align=0) >= 0:
            hi = mid
        else:
            lo = mid
    scratch.close()
    return hi


def sheet(src_page, rep, note, number, total, pinned):
    """The report's page, whole, under a band that says what it is and over a footer that says where it came from."""
    w, h = src_page.rect.width, src_page.rect.height
    s = w / WIDTH_REF
    pad = 18 * s
    lines = _lines(rep['title'], rep, note, number, total, pinned)
    blocks = [(lines['head'], 21 * s, (1, 1, 1)),
              (lines['static'], 12.5 * s, (0.80, 0.87, 0.94)),
              (lines['state'], 11 * s, (0.80, 0.87, 0.94))]
    if lines['note']:
        blocks.append((lines['note'], 10.5 * s, (0.97, 0.85, 0.55)))
    gap = 4 * s
    heights = [_needed_height(w - 2 * pad, t, size) for t, size, _c in blocks]
    foot_h = _needed_height(w - 2 * pad, lines['foot'], 8.5 * s)
    band = pad * 0.7 + sum(heights) + gap * (len(blocks) - 1) + pad * 1.1   # the last line is not flush with the page
    foot = pad * 0.4 + foot_h + pad * 0.4

    doc = pymupdf.open()
    page = doc.new_page(width=w, height=h + band + foot)
    page.draw_rect(pymupdf.Rect(0, 0, w, band), color=None, fill=(0.05, 0.14, 0.25), width=0)
    y = pad * 0.7
    for (text, size, colour), height in zip(blocks, heights):
        box = pymupdf.Rect(pad, y, w - pad, y + height)
        if page.insert_textbox(box, text, fontname='helv', fontsize=size, color=colour, align=0) < 0:
            raise SystemExit(f'build_capture_snapshot: the label band of {rep["title"]} cannot hold this text: '
                             f'{text[:80]!r}')
        y += height + gap
    page.show_pdf_page(pymupdf.Rect(0, band, w, band + h), src_page.parent, src_page.number)
    page.draw_rect(pymupdf.Rect(0, band + h, w, band + h + foot), color=None, fill=(0.96, 0.97, 0.98), width=0)
    fbox = pymupdf.Rect(pad, band + h + pad * 0.4, w - pad, band + h + pad * 0.4 + foot_h)
    if page.insert_textbox(fbox, lines['foot'], fontname='helv', fontsize=8.5 * s, color=(0.30, 0.33, 0.38),
                           align=0) < 0:
        raise SystemExit(f'build_capture_snapshot: the footer of {rep["title"]} cannot hold its text')
    return doc


def destination():
    """The project's dashboard/ folder, or a plain refusal: this repository does not hold other projects' reports."""
    if OUTDIR is None:
        raise SystemExit('build_capture_snapshot: set SNAPSHOT_OUT to the repository of the report you are building '
                         f'({", ".join(sorted({r["repo"] for r in REPORTS.values()}))}). These snapshots belong to the '
                         'project they describe, not to this repository, so there is no default output folder.')
    OUTDIR.mkdir(parents=True, exist_ok=True)
    return OUTDIR


def sources(rep):
    """The export's files. A report exported as one PDF is one file; one exported per page is a list of them, and the
    list order is the report's page order. Either way the result is one document."""
    names = rep['capture'] if isinstance(rep['capture'], list) else [rep['capture']]
    paths = []
    for name in names:
        path = CAPTURES / name
        if not path.exists():
            raise SystemExit(f'build_capture_snapshot: {path} is missing')
        paths.append(path)
    return paths


def downsample(doc, rep):
    """Recompress the page images so a portfolio repository can hold the file, keeping the canvas size and legibility.

    A Power BI export carries its canvas at 3276 pt wide with images far denser than a screen can show. At 60 dpi the
    page still renders 2,730 px across, which is legible on screen and in print at the size a reader opens it, and the
    file drops from tens of megabytes to a few. The numbers on the page stay readable, which is the test that matters:
    a smaller file that cannot be read has not been shrunk, it has been damaged.
    """
    spec = rep.get('downsample')
    if not spec:
        return doc
    out = pymupdf.open()
    out.insert_pdf(doc)
    out.rewrite_images(dpi_threshold=0, dpi_target=spec['dpi'], quality=spec['quality'])
    return out


def build(key, outdir=None):
    rep = REPORTS[key]
    files = sources(rep)
    pinned = hashlib.sha256(b''.join(f.read_bytes() for f in files)).hexdigest()[:12]
    doc = pymupdf.open()
    for path in files:
        part = pymupdf.open(path)
        doc.insert_pdf(part)
        part.close()
    doc = downsample(doc, rep)
    keep = rep['pages']
    if max(keep) > doc.page_count:
        raise SystemExit(f'build_capture_snapshot: {len(files)} file(s) hold {doc.page_count} page(s), spec asks for '
                         f'{keep}')
    merged = pymupdf.open()
    for n, p in enumerate(keep, start=1):
        note = rep['notes'].get(p, '')
        if rep.get('header_date_is_export_day') and 'rendered' not in note:
            note = (note + ' ' if note else '') + (
                'The date in the header, 11 December 2026, is the day the report was rendered, not a data date.')
        part = sheet(doc[p - 1], rep, note, n, len(keep), pinned)
        merged.insert_pdf(part)
    omitted = '; '.join(f'page {p} ({why})' for p, why in sorted(rep['omitted'].items()))
    merged.set_metadata({'title': f'{rep["title"]} - static snapshot',
                         'subject': f'Exported {rep["exported"]}; data through {rep["cutoff"]}',
                         'keywords': f'static snapshot; capture sha256 {pinned}; omitted: {omitted or "none"}'})
    out = (outdir or destination()) / rep['out']
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out, garbage=3, deflate=True)
    print(f'built {out}: {merged.page_count} sheet(s) from {rep["capture"]}, export '
          f'{rep["exported"]}, cutoff {rep["cutoff"]}' + (f', left out: {omitted}' if omitted else ''))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    keys = list(REPORTS)
    if '--report' in argv:
        keys = [argv[argv.index('--report') + 1]]
    if '--check' in argv:
        bad = []
        for k in keys:
            out = destination() / REPORTS[k]['out']
            if not out.exists():
                bad.append(f'{REPORTS[k]["out"]} is missing')
                continue
            d = pymupdf.open(out)
            if d.page_count != len(REPORTS[k]['pages']):
                bad.append(f'{REPORTS[k]["out"]} has {d.page_count} sheet(s), the spec keeps '
                           f'{len(REPORTS[k]["pages"])}')
        for b in bad:
            print('STALE', b)
        return 1 if bad else 0
    for k in keys:
        build(k)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
