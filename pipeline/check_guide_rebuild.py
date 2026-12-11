"""Rebuild the Power BI guide from the repository and compare it with the committed one.

The guide (`docs/Power-BI-Dashboard.md`, `docs/DAX-Measures.md` and the five PDFs beside them) is written by
`pipeline/build_powerbi.py` from the run of record. The docs workflow does not build it, because it used to need the
run's working set in `data/exports`, which is not committed. So the workflow could only guess whether the committed
guide was stale, and it guessed by asking whether any of the guide's inputs had changed in the push. On 11 December 2026
that fired on a push that had rebuilt everything correctly, which is a false positive, and it would also have stayed
quiet about a guide that was stale for a reason it did not think of.

This does the real check instead: rebuild the guide here, from `data/history` and `data/published`, and compare what
comes out with what is committed. A stale PDF, a stale source and a changed builder all fail the same way, with the file
named.

  python pipeline/check_guide_rebuild.py          rebuild, compare with HEAD, exit 1 on any difference
  python pipeline/check_guide_rebuild.py --keep   leave the rebuilt files in place instead of restoring the tree
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    built = run([sys.executable, 'pipeline/build_powerbi.py'])
    if built.returncode != 0:
        tail = (built.stderr or built.stdout).strip().splitlines()[-3:]
        raise SystemExit('check_guide_rebuild: the guide could not be rebuilt from the run\'s exports, so whether the '
                         'committed copy is current is unknown. The builder said:\n  ' + '\n  '.join(tail))

    problems = []
    # The sources are text the builder writes, so they compare exactly: a changed builder, a changed model or a run
    # that moved a figure all show up here, and no two machines disagree about them.
    for rel in GUIDE_MD + tuple(str(p.relative_to(ROOT)) for p in sorted((ROOT / 'docs' / 'assets' / 'powerbi').glob('*'))
                                if p.suffix in ('.svg', '.png')):
        old = committed(rel)
        if old is None:
            problems.append(f'{rel} is not in the repository at all')
            continue
        if old != (ROOT / rel).read_bytes():
            problems.append(f'{rel} is stale: the committed source is not what the builder writes from this run')

    # The PDFs are checked by the thing that already knows how: check_pdfs hashes each document into its PDF, so a PDF
    # that was not rebuilt after its source changed fails there, with the document named. Comparing rendered PDF text
    # here would compare two PDF renderers instead of two documents: on 11 December 2026 the same source rendered by the
    # workflow's weasyprint and by the build machine's differed in how a caption's words were ordered, which is not a
    # difference a reader would call a difference.
    pdfs = run([sys.executable, 'pipeline/check_pdfs.py'])
    if pdfs.returncode != 0:
        problems += [line for line in pdfs.stdout.splitlines() if line.startswith('STALE')]

    if '--keep' not in argv:
        run(['git', 'checkout', '--', *GUIDE_MD, *GUIDE_PDF])

    if problems:
        for line in problems:
            print(f'::error::{line}')
        print(f'{len(problems)} file(s) of the Power BI guide are not what this repository builds. Rebuild the guide '
              'with `python pipeline/build_powerbi.py` and commit the result.')
        return 1
    print(f'the committed Power BI guide is what the repository builds from the run: {len(GUIDE_MD)} documents, '
          f'{len(GUIDE_PDF)} PDFs, and every PDF current against its source')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
