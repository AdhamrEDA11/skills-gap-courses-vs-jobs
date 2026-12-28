"""The README's run line names the run whose figures the repository carries.

The repository is refreshed every day, so a README that names a run it no longer describes is worse than one that names
none: a reader cannot tell current from history. This rewrites that one line from the run date and the published
manifest, and leaves the file alone whenever it cannot name both: when the line already matches the publication, and when there
is no manifest for this run, so the line never carries a date without the publish behind it. Nothing else in the README
is read, moved or rewritten, and the replacement is atomic, so a failure leaves the old line in place.

Run: python pipeline/site/readme_run.py
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import datetime, json, os, re
from pathlib import Path
from history import run_date

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / 'README.md'
MANIFEST = ROOT / 'data' / 'published' / 'manifest.json'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
          'December']
LINE = re.compile(r'^\*\*All figures below are from the run of .*$', re.M)
SENTENCE = ('The project is live, so the next run will move them; that date is how to tell whether what you are reading '
            'is the current run or an earlier one.')


def long_date(iso):
    """'2026-12-09' -> '9 December 2026': the form the case study and the README both use."""
    d = datetime.date.fromisoformat(iso)
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def minutes(ts):
    """'2026-12-09T00:38:00Z' -> '2026-12-09T00:38Z': the line quotes the minute, as the case study does."""
    return re.sub(r':\d{2}Z$', 'Z', ts)


def line_for(run, generated_at):
    """The line: the run's date, the published manifest's timestamp, and the sentence that turns the date into a
    currency check for a reader. Both halves are required, so there is no way to write one without the other."""
    return (f'**All figures below are from the run of {long_date(run)}** '
            f'(published data generated {minutes(generated_at)}). {SENTENCE}')


def stamp(readme=README, manifest=MANIFEST, run=None):
    """Rewrite that line in place. Returns (line, note): the new line and 'written', or None and why the file was left
    alone ('already' when it names this run, 'no-manifest' when this run has no publish behind it). A README that has
    lost the line altogether raises SystemExit: that is a fault to see in the log, not a file to rewrite."""
    run = run or run_date()
    readme = Path(readme)
    text = readme.read_text(encoding='utf-8')
    m = LINE.search(text)
    if not m:
        raise SystemExit(f'{readme} has no "All figures below are from the run of" line to update')
    try:
        published = json.loads(Path(manifest).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None, 'no-manifest'
    if published.get('run_date') != run or not published.get('generated_at'):
        return None, 'no-manifest'   # publish did not run or failed: the old line stays rather than a date with no publish
    new = line_for(run, published['generated_at'])
    # A forced refresh can replace a previous publication on the same UTC day.
    if m.group(0) == new:
        return None, 'already'
    tmp = readme.with_suffix(readme.suffix + '.tmp')
    tmp.write_text(text[:m.start()] + new + text[m.end():], encoding='utf-8')
    os.replace(tmp, readme)      # whole line or none: a failure here cannot leave half a line behind
    return new, 'written'


def stamp_test_count(readme=README, root=ROOT):
    """Use the same workflow-script count as the run manifest, on same-day reruns too."""
    from run_manifest import _tests
    readme=Path(readme)
    text=readme.read_text(encoding='utf-8')
    _, count=_tests(Path(root))
    if not count:
        raise SystemExit('daily workflow test count is unavailable')
    new, n=re.subn(r'^tests/ .*plain-script tests.*$', f'tests/ {count} distinct plain-script tests named by the daily workflow.', text, flags=re.M)
    # The current folder map describes tests without a count. Leave it byte-for-byte intact.
    entries = re.findall(r'^tests/[ \t]+(.+)$', text, flags=re.M)
    if n == 0 and entries == ['the tests the daily workflow runs']:
        return count
    if n != 1 or len(entries) != 1:
        raise SystemExit('Expected one general tests entry or a single legacy workflow count')
    if new!=text:
        tmp=readme.with_suffix(readme.suffix + '.tmp')
        tmp.write_text(new,encoding='utf-8')
        os.replace(tmp,readme)
    return count


def main():
    import sys
    count=stamp_test_count()
    print(f'Daily workflow names {count} distinct test scripts.')
    if sys.argv[1:]==['--tests-only']:
        return
    run = run_date()
    line, note = stamp(run=run)
    print({'written': f'README run line now names the run of {run}: {line}',
           'already': f'README already names the run of {run}, nothing written',
           'no-manifest': f'no published manifest for the run of {run}, so the README line was left as it was'}[note],
          flush=True)


if __name__ == '__main__':
    main()
