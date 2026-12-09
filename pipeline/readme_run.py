"""The README's run line names the run whose figures the repository carries.

The repository is refreshed every day, so a README that names a run it no longer describes is worse than one that names
none: a reader cannot tell current from history. This rewrites that one line from the run date and the published
manifest, and leaves the file untouched when the line already names that date, so a quiet day produces no commit.
Nothing else in the README is read, moved or rewritten.

Run: python pipeline/readme_run.py
"""
import datetime, json, re
from pathlib import Path
from history import run_date

ROOT = Path(__file__).resolve().parents[1]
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
    return re.sub(r':\d{2}Z$', 'Z', ts) if ts else None


def line_for(run, generated_at=None):
    """The line: the run's date, the published manifest's timestamp when that manifest is this run's, and the sentence
    that turns the date into a currency check for a reader."""
    when = f' (published data generated {minutes(generated_at)})' if generated_at else ''
    return f'**All figures below are from the run of {long_date(run)}**{when}. {SENTENCE}'


def stamp(readme=README, manifest=MANIFEST, run=None):
    """Rewrite that line in place. Returns the new line, or None when the file already names this run's date.
    Raises SystemExit when the line is not there at all: a missing line is a fault to see, not a file to rewrite."""
    run = run or run_date()
    readme = Path(readme)
    text = readme.read_text(encoding='utf-8')
    m = LINE.search(text)
    if not m:
        raise SystemExit(f'{readme} has no "All figures below are from the run of" line to update')
    if f'from the run of {long_date(run)}' in m.group(0):
        return None    # already names this run: the file must not change, so a quiet day commits nothing
    generated_at = None
    try:
        manifest = json.loads(Path(manifest).read_text(encoding='utf-8'))
        if manifest.get('run_date') == run:
            generated_at = manifest.get('generated_at')
    except (OSError, ValueError):
        generated_at = None   # no manifest for this run: the line carries the date alone, never another run's timestamp
    new = line_for(run, generated_at)
    readme.write_text(text[:m.start()] + new + text[m.end():], encoding='utf-8')
    return new


def main():
    run = run_date()
    new = stamp(run=run)
    print(f'README already names the run of {run}, nothing written' if new is None
          else f'README run line now names the run of {run}', flush=True)


if __name__ == '__main__':
    main()
