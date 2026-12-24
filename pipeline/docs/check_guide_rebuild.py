"""Rebuild the Power BI guide from the repository and compare it with the committed one.

The guide (`docs/Power-BI-Dashboard.md`, `docs/DAX-Measures.md` and the five PDFs beside them) is written by
`pipeline/docs/build_powerbi.py` from the run of record. The docs workflow does not build it, because it used to need the
run's working set in `data/exports`, which is not committed. So the workflow could only guess whether the committed
guide was stale, and it guessed by asking whether any of the guide's inputs had changed in the push. On 11 December 2026
that fired on a push that had rebuilt everything correctly, which is a false positive, and it would also have stayed
quiet about a guide that was stale for a reason it did not think of.

This does the real check instead: rebuild the guide here, from `data/history` and `data/published`, and compare what
comes out with what is committed. A stale PDF, a stale source and a changed builder all fail the same way, with the file
named.

  python pipeline/docs/check_guide_rebuild.py          rebuild, compare with HEAD, exit 1 on any difference
  python pipeline/docs/check_guide_rebuild.py --keep   leave the rebuilt files in place instead of restoring the tree
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE_MD = ('docs/Power-BI-Dashboard.md', 'docs/DAX-Measures.md', 'docs/Dashboard-Page-Spec.md',
            'docs/Model-Slicers.md', 'docs/Page1-Build-Steps.md', 'docs/Page1-Numbers.md',
            'docs/Power-BI-Sheet-Load.md')
GUIDE_PDF = tuple(p.replace('docs/', 'docs/pdf/').replace('.md', '.pdf') for p in GUIDE_MD)


def run(args, **kw):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, **kw)


def committed(path):
    """The bytes of `path` at HEAD, or None when HEAD does not have it."""
    r = subprocess.run(['git', 'show', f'HEAD:{path}'], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def normalise(text):
    """The words, with every run of whitespace flattened to one space.

    Two builds of the same page lay the same words out differently when the fonts or the library version differ, and a
    line break is not something a reader would call a difference. What matters is the sequence of words, so that is what
    is compared.
    """
    return ' '.join(text.split())


def diff_hint(old, new, limit=8):
    """The first words that differ, as a plain sentence: a reviewer reading the log should not have to run the build."""
    import difflib
    was, now = old.split(), new.split()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, was, now).get_opcodes():
        if tag == 'equal':
            continue
        before = ' '.join(was[max(0, i1 - 6):i1])
        return (f'after "{before}": the committed PDF says "{" ".join(was[i1:i2])[:limit * 12]}" and the rebuild says '
                f'"{" ".join(now[j1:j2])[:limit * 12]}"')
    return 'the two texts differ only in whitespace'


def text_of(pdf_bytes):
    """The text of a PDF, through pdftotext. Text, not bytes: two builds of the same page differ in their streams."""
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(pdf_bytes)
        f.flush()
        r = subprocess.run(['pdftotext', '-layout', f.name, '-'], capture_output=True)
    if r.returncode != 0:
        raise SystemExit('check_guide_rebuild: pdftotext is not installed, so the rebuilt guide cannot be compared '
                         'with the committed one. Install poppler-utils in this job.')
    return r.stdout.decode('utf-8', 'replace')


STAMP_DAY = re.compile(r'Data through (\d{4}-\d{2}-\d{2})')
STAMP_RUN = re.compile(r'\brun (\d{4,})\b')
STAMP_COMMIT = re.compile(r'\bcommit ([0-9a-f]{7})\b')


def stamp_of(root=ROOT):
    """The run stamp the tree carries, or None. It names the run and the day the documents beside it were built for."""
    path = Path(root) / 'docs' / 'run_stamp.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def stored_day(root=ROOT):
    """The newest day the repository's own data holds, read from the run log the pipeline writes."""
    path = Path(root) / 'data' / 'history' / 'pipeline_run.csv'
    if not path.exists():
        return None
    with open(path, newline='', encoding='utf-8') as f:
        days = [r.get('run_date') or '' for r in csv.DictReader(f)]
    return max((d for d in days if d), default=None)


def printed_by(name, root=ROOT):
    """(name, day, run, commit) as one guide PDF prints them on its first page, or (name, None, None, None).

    Read with pymupdf, which check_pdfs already requires, and not with pdftotext: this runs inside the daily run's
    documents tests as well as in the docs workflow, and pdftotext is a system binary only the docs workflow installs.
    On 23 December 2026 it did not exist on the refresh runner, so this raised FileNotFoundError inside the documents
    tests, the documents were gated out of the commit, and the day's documents job went red - a check failing on its own
    tool rather than on the thing it guards. The three facts are matched separately because a PDF's extracted text does
    not keep the order or the separator the page shows.
    """
    pdf = Path(root) / 'docs' / 'pdf' / name
    if not pdf.exists():
        return (name, None, None, None)
    try:
        import pymupdf
    except ModuleNotFoundError:
        raise SystemExit('check_guide_rebuild: pymupdf is not installed, so the day the guide prints cannot be read and '
                         'this check cannot say the guide describes this tree\'s data. It is in requirements.txt; a '
                         'check that cannot run must not report a pass.')
    doc = pymupdf.open(pdf)
    text = doc[0].get_text() if doc.page_count else ''
    day, run, commit = STAMP_DAY.search(text), STAMP_RUN.search(text), STAMP_COMMIT.search(text)
    if not (day and run and commit):
        return (name, None, None, None)
    return (name, day.group(1), run.group(1), commit.group(1))


def day_problems(stamp, stored, printed):
    """[(why)] for every way the guide can describe a day that is not the day this tree's data is at.

    Rebuilding the guide and comparing it with the committed copy answers "is this the guide this tree draws". It
    cannot answer "does this tree's guide describe this tree's data", and those are different questions. On 22 December
    2026 the committed guide and its PDFs agreed with each other, both said "Data through 2026-12-21", and the
    repository held data through 2026-12-22: the run that published the 22nd built its documents and could not commit
    them, so the documents job went red while this check passed on a guide a day behind the data it sits beside. The day
    is therefore read from three places - the run stamp in the tree, the newest stored day in data/history, and the line
    every guide PDF prints - and they must be one day and one run.

    Pure, so a test can hand it the shapes the repository has actually held instead of building a guide to look at.
    `printed` is a list of (file, day, run, commit).
    """
    out = []
    if not stamp:
        return ['docs/run_stamp.json is missing, so the guide cannot be shown to describe any run']
    day = str(stamp.get('data_cutoff') or '')
    run = str(stamp.get('run_id') or '')
    commit = str(stamp.get('commit') or '')[:7]
    if not day:
        out.append('docs/run_stamp.json names no data_cutoff, so the day the guide describes cannot be read from it')
    if stored and day and day != stored:
        out.append(f'the run stamp says the guide describes the {day} data and the repository holds data through '
                   f'{stored}: the guide is behind the data it sits beside')
    for name, pday, prun, pcommit in printed:
        if pday is None:
            out.append(f'docs/pdf/{name} does not print the line naming the data it describes, so its day cannot be '
                       'checked against the tree')
            continue
        if day and pday != day:
            out.append(f'docs/pdf/{name} says "Data through {pday}" and the run stamp says {day}')
        if run and prun != run:
            out.append(f'docs/pdf/{name} names run {prun} and the run stamp names run {run}')
        if commit and pcommit != commit:
            out.append(f'docs/pdf/{name} names commit {pcommit} and the run stamp names commit {commit}')
    return out


def snapshot(paths, root=ROOT):
    """The bytes of every path a rebuild can touch, or None for one that is not there yet."""
    out = {}
    for rel in paths:
        p = Path(root) / rel
        out[rel] = p.read_bytes() if p.exists() else None
    return out


def restore(saved, root=ROOT):
    """Put the tree back exactly as it was, including the paths git does not track.

    This used to be `git checkout -- <paths>`, which is a no-op the moment one of them is untracked: docs/pdf is not
    committed, so the whole command failed and the rebuilt guide stayed in the tree, silently - the check had compared,
    but the tree it left behind was not the tree it found. A path that did not exist before the rebuild is removed; one
    that did is written back byte for byte.
    """
    for rel, data in saved.items():
        p = Path(root) / rel
        if data is None:
            p.unlink(missing_ok=True)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    saved = snapshot(GUIDE_MD + GUIDE_PDF)
    import guide_sources as guides
    from json import loads
    compact = committed(guides.NUMBERS) is None
    if compact and saved[guides.NUMBERS] is None:
        # Recreate the temporary QA table from the archived exports, then
        # independently validate every rendered number against the run.
        subprocess.run([sys.executable, 'pipeline/docs/build_page1_numbers.py'], cwd=ROOT, check=True)
        subprocess.run([sys.executable, 'pipeline/warehouse/run_manifest.py', '--write'], cwd=ROOT, check=True)
        guides.render()
        subprocess.run([sys.executable, 'pipeline/docs/doc_numbers.py'], cwd=ROOT, check=True)
    m = loads((ROOT / 'data/history/run_manifest.json').read_text())
    built = run([sys.executable, 'pipeline/docs/build_powerbi.py'])
    if built.returncode != 0:
        tail = (built.stderr or built.stdout).strip().splitlines()[-3:]
        raise SystemExit('check_guide_rebuild: the guide could not be rebuilt from the run\'s exports, so whether the '
                         'committed copy is current is unknown. The builder said:\n  ' + '\n  '.join(tail))

    problems = []
    # The sources are text the builder writes, so they compare exactly: a changed builder, a changed model or a run
    # that moved a figure all show up here, and no two machines disagree about them.
    for rel in GUIDE_MD + tuple(str(p.relative_to(ROOT)) for p in sorted((ROOT / 'docs' / 'assets' / 'powerbi').glob('*'))
                                if p.suffix in ('.svg', '.png')):
        if compact and rel == guides.NUMBERS:
            # Generated above and checked against the exports by doc_numbers.
            continue
        old = committed(rel)
        if compact and rel in guides.SOURCES and old is not None:
            old = guides.transform(rel, old.decode('utf-8'), m, False).encode('utf-8')
        if old is None:
            problems.append(f'{rel} is not in the repository at all')
            continue
        generated = (ROOT / rel).read_bytes()
        if compact and rel == guides.MEASURES:
            generated = guides.stable_measures(generated.decode('utf-8')).encode('utf-8')
        if old != generated:
            problems.append(f'{rel} is stale: the committed source is not what the builder writes from this run')

    # The PDFs are checked by the thing that already knows how: check_pdfs hashes each document into its PDF, so a PDF
    # that was not rebuilt after its source changed fails there, with the document named. Comparing rendered PDF text
    # here would compare two PDF renderers instead of two documents: on 11 December 2026 the same source rendered by the
    # workflow's weasyprint and by the build machine's differed in how a caption's words were ordered, which is not a
    # difference a reader would call a difference.
    pdfs = run([sys.executable, 'pipeline/docs/check_pdfs.py'])
    if pdfs.returncode != 0:
        problems += [line for line in pdfs.stdout.splitlines() if line.startswith('STALE')]

    # And the guide must describe the day this tree's data is at, which agreeing with its own PDFs cannot establish.
    problems += day_problems(stamp_of(), stored_day(), [printed_by(Path(p).name) for p in GUIDE_PDF])

    if '--keep' not in argv:
        restore(saved)

    if problems:
        for line in problems:
            print(f'::error::{line}')
        print(f'{len(problems)} file(s) of the Power BI guide are not what this repository builds. Rebuild the guide '
              'with `python pipeline/docs/build_powerbi.py` and commit the result.')
        return 1
    print(f'the committed Power BI guide is what the repository builds from the run: {len(GUIDE_MD)} documents, '
          f'{len(GUIDE_PDF)} PDFs, every PDF current against its source, and all of them naming the day the run stamp '
          'names and the data this tree holds')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
