"""Headline figures that text, mock-ups and diagram labels quote, read from data/exports so nothing is typed by hand.

Use these instead of writing a number into a string. tests/test_headline.py fails when a pipeline script holds a typed
figure of 1,000 or more (a daily run changes them), and when a diagram row count disagrees with its export.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'data' / 'exports'
HIST = EX.parent / 'history'      # skill_daily, the history table, is kept here


def _path(table):
    """Where the table is: the run's own working set in data/exports (skill_daily lives in data/history).

    This only names the path. Whether it exists is the caller's question, because a caller that has an answer for a
    missing table must be able to ask: row_label prints a diagram label without a count when there is no export to
    count, and an existence check that raised here took that fallback away and failed test_diagram_labels on 11
    December 2026."""
    return (HIST if table == 'skill_daily' else EX) / f'{table}.csv'


def _rows(table):
    path = _path(table)
    try:
        with open(path, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        raise FileNotFoundError(f'headline: {path} is missing. The documents state this run\'s figures, so they are '
                                'built from the run\'s exports; fetch them with pipeline/collect/fetch_run_exports.py.') from None


def rows(table):
    """Number of data rows in an export."""
    return len(_rows(table))


def figures():
    """Posting totals: JOBS (current postings), SINGLE (postings naming one country), MENTIONS (listed-country mentions)."""
    jobs = sum(int(r['jobs_all_sources']) for r in _rows('mart_family_summary'))
    reach = _rows('mart_country_reach')
    single = sum(int(r['single_jobs']) for r in reach)
    mentions = sum(int(r['listed_country_mentions']) for r in reach)
    return dict(JOBS=jobs, SINGLE=single, MENTIONS=mentions, SINGLE_PLUS_MENTIONS=single + mentions)


def skill(name):
    """(jobs, is_soft_skill) of one skill in mart_skill_gap."""
    r = next(r for r in _rows('mart_skill_gap') if r['skill'] == name)
    return int(r['jobs']), int(r['is_soft_skill'])


def soft_share_of_mentions():
    """Soft-skill postings-mentions over all skill mentions in mart_skill_gap (sum of jobs is mentions, never a posting count)."""
    r = _rows('mart_skill_gap')
    tot = sum(int(x['jobs']) for x in r)
    return sum(int(x['jobs']) for x in r if x['is_soft_skill'] == '1') / tot


def row_label(table, text):
    """Replace the leading 'N rows' of a diagram label with the real row count of the table's export (label text kept)."""
    import re
    if not _path(table).exists():
        # no export to count: say nothing rather than print a count typed into the diagram source
        return re.sub(r'^(?:[\d,]+|N) rows?(?: · )?', '', text)
    return re.sub(r'^(?:[\d,]+|N) rows?', lambda m: f'{rows(table):,} row' + ('' if rows(table) == 1 else 's'), text)


def history_label():
    """'N rows . D run dates x S skills . history' for the skill_daily card."""
    r = _rows('skill_daily')
    return f"N rows · {len({x['run_date'] for x in r})} run dates × {len({x['skill_id'] for x in r})} skills · history"


def run_label():
    """The latest run date in data/history/skill_daily.csv as '5 Dec 2026' (never typed)."""
    import datetime
    d = max(x['run_date'] for x in _rows('skill_daily'))
    x = datetime.date.fromisoformat(d)
    return f'{x.day} {x:%b %Y}'
