#!/usr/bin/env python3
"""The days each table covers, written as the last section of docs/Page1-Numbers.md.

The Date table starts on the first day every table it relates has a row, so the slicer never offers a date the model
cannot answer. That rule has two visible consequences a reader meets and cannot explain from the pages: a table that was
first loaded after the slicer's start answers blank on the earlier dates, and a table that reaches back before it holds
history the slicer cannot reach at all. Both are facts about the stored days, so they are read from data/history when the
document is written rather than typed into it, and `--check` fails when the committed section and the stored days
disagree.

  python pipeline/history_coverage.py            print the section
  python pipeline/history_coverage.py --check    compare docs/Page1-Numbers.md with the stored days; exit 1 on a difference
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from model_rels import HISTORY_TABLES

DOC = ROOT / 'docs' / 'Page1-Numbers.md'
HIST = ROOT / 'data' / 'history'
HEADING = '## 4. Which days each table covers'
# The tables whose first day decides where the Date table starts: every table related to Date. The same set the DAX in
# dashboard/date-table.dax takes the newest MIN ( run_date ) of, so the section and the slicer cannot disagree.
DATE_TABLES = sorted(set(HISTORY_TABLES) | {'skill_daily'})


def first_days(hist=HIST):
    """{table: (first stored day, last stored day, days stored)} for every history file that carries a run_date."""
    out = {}
    for path in sorted(Path(hist).glob('*.csv')):
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if 'run_date' not in (reader.fieldnames or []):
                continue
            days = sorted({(row.get('run_date') or '').strip() for row in reader} - {''})
        if days:
            out[path.stem] = (days[0], days[-1], len(days))
    return out


def date_start(days):
    """The first day the Date table offers: the newest first day among the tables it relates. Empty when one of them
    has no stored day at all, because then the slicer has no start to state and a guessed one would be a claim."""
    if not days or any(t not in days for t in DATE_TABLES):
        return ''
    return max(days[t][0] for t in DATE_TABLES)


def _names(tables):
    return ', '.join(f'`{t}`' for t in tables)


def section(days=None, hist=HIST):
    """The markdown of the section, from the stored days."""
    days = first_days(hist) if days is None else days
    start = date_start(days)
    lines = [HEADING, '']
    if not days:
        lines += ['No stored day was found under `data/history`, so this section cannot say which day a table starts on.', '']
        return lines
    if not start:
        missing = [t for t in DATE_TABLES if t not in days]
        lines += [f'The Date table takes its first day from the tables it relates, and {_names(missing)} '
                  'has no stored day, so the slicer has no start to state here.', '']
    else:
        later = sorted((t for t, (f, _, _) in days.items() if f > start), key=lambda t: (days[t][0], t))
        earlier = sorted((t for t, (f, _, _) in days.items() if f < start), key=lambda t: (days[t][0], t))
        lines += [f'The Date table starts on **{start}**, the first day every table it relates has a row, so the slicer '
                  'offers no date the model cannot answer.', '']
        if later:
            lines += ['These tables start after that day, so a date before their first day shows nothing from them: '
                      + '; '.join(f'`{t}` from {days[t][0]}' for t in later) + '.', '']
        if earlier:
            earliest = min(days[t][0] for t in earlier)
            lines += [f'These tables hold days from **{earliest}** that the slicer cannot reach, because the tables '
                      'that start later have nothing there: ' + _names(earlier) + '.', '']
    lines += ['| Table | First stored day | Last stored day | Days stored |', '|---|---:|---:|---:|']
    for table in sorted(days, key=lambda t: (days[t][0], t)):
        first, last, count = days[table]
        lines.append(f'| `{table}` | {first} | {last} | {count} |')
    return lines


def check(doc=DOC, hist=HIST):
    """The reason the committed section is not the one the stored days produce, or '' when it is."""
    want = '\n'.join(section(hist=hist)).strip()
    text = Path(doc).read_text(encoding='utf-8')
    at = text.find(HEADING)
    if at < 0:
        return f'{Path(doc).name} has no section "{HEADING}"'
    got = text[at:].strip()
    if got != want:
        first_want = want.split('\n')[0]
        return (f'{Path(doc).name}: section 4 does not match the stored days under {Path(hist).name}. '
                f'The document says {got.split(chr(10))[1][:200]!r} and the stored days say '
                f'{want.split(chr(10))[1][:200]!r}')
    return ''


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--check' in argv:
        problem = check()
        if problem:
            print(f'::error::{problem}')
            return 1
        print('ok: section 4 of docs/Page1-Numbers.md names the stored days exactly')
        return 0
    print('\n'.join(section()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
