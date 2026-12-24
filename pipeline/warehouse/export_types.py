"""Column types for the CSV exports that Power BI reads.

A CSV has no types, so Power BI guesses them from the first rows. A column that mixes forms ("1", "1.0", "Z" and "+00:00"
dates, blanks written as text) comes out as text or as decimals. This module fixes the form of every typed column once, at
export time, and `check_dir` proves the form on the files themselves.

Rules (the same ones are listed in docs/DAX-Measures.md, section "Column types"):
  * every column named skill_id (or ending in _id that holds a number) is a whole number: no decimal point, no blank
  * dates are YYYY-MM-DD (a date, not a date and time); last_modified is the UTC calendar date
  * run_ts is an instant: YYYY-MM-DDTHH:MM:SSZ, UTC, so a run's time of day is readable and its zone is never guessed
  * duration_hours, rating, price_usd, popularity are plain decimals; no value is written as text; unknown is an empty cell (null)
  * level is one scale: Beginner, Intermediate, Advanced, Not stated. level_raw keeps the source label, so the mapping is auditable
  * language is the two-letter language code: en-us, en_GB and en all become en; unknown is an empty cell
  * the stg_course export leaves out description: it is catalogue text for the site, not a model column, and the export
    carries exactly the 24 columns reference/model_contract.json declares for the model
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv, re, sys
from datetime import datetime, timezone
from pathlib import Path

LEVELS = ('Beginner', 'Intermediate', 'Advanced', 'Not stated')
# source label (lower case) -> rung of the scale. 'Undergraduate' sits at Intermediate and 'Graduate' at Advanced.
# A label that lists several rungs ("beginner, intermediate") takes the lowest one: it is where the course starts.
_RUNG = {'beginner': 0, 'high school': 0, 'intermediate': 1, 'undergraduate': 1, 'advanced': 2, 'graduate': 2}
INT_COLS = {'skill_id', 'year_taught', 'next_run_year', 'is_free', 'has_prerequisites', 'is_soft_skill', 'is_active', 'is_duplicate'}
DATE_COLS = {'run_date', 'collected_at', 'last_modified', 'posted_at'}
TS_COLS = {'run_ts'}      # an instant, not a day: ISO 8601 UTC with a Z, so the time of day is readable and the zone is never guessed
NUM_COLS = {'duration_hours', 'rating', 'price_usd', 'popularity', 'popularity_count', 'popularity_score'}
# Columns this module adds to a table at export time: they are in the file Power BI loads but not in the warehouse, so a
# description for one of them in reference/column_descriptions.csv is real and not drift.
EXPORT_ONLY = {'level_raw', 'popularity_count', 'popularity_score', 'next_run_year'}


def level_std(raw):
    rungs = [_RUNG[p.strip().lower()] for p in str(raw or '').split(',') if p.strip().lower() in _RUNG]
    return LEVELS[min(rungs)] if rungs else 'Not stated'


def language_std(raw):
    s = str(raw or '').strip().lower().replace('_', '-')
    return s.split('-')[0] if s else ''


def date_std(raw):
    s = str(raw or '').strip()
    if not s:
        return ''
    if re.fullmatch(r'\d{4}-\d\d-\d\d', s):
        return s
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo:
        d = d.astimezone(timezone.utc)
    return d.date().isoformat()


def ts_std(raw):
    """One form for an instant: YYYY-MM-DDTHH:MM:SSZ, UTC. A value with no zone is read as UTC, as the collector writes it."""
    s = str(raw or '').strip()
    if not s:
        return ''
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo:
        d = d.astimezone(timezone.utc)
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


def int_std(raw):
    s = str(raw if raw is not None else '').strip()
    if s == '':
        return ''
    f = float(s)
    if f != int(f):
        raise ValueError(f'not a whole number: {s}')
    return str(int(f))


def num_std(raw):
    s = str(raw if raw is not None else '').strip()
    if s == '' or s.lower() in ('nan', 'none', 'null'):
        return ''
    return repr(round(float(s), 4)).rstrip('0').rstrip('.') if '.' in repr(float(s)) else str(float(s))


COUNT_SOURCES = {'mit_ocw'}      # popularity is a view count here
SCORE_SOURCES = {'ms_learn'}     # popularity is a 0 to 1 score here
CATALOG_UPDATE_YEAR_SOURCES = {'ms_learn'}   # year_taught there is the year of the last catalog update, not a teaching year
EXPORT_YEAR = 2026


def split_stg_course(cols, rows):
    """popularity mixed two scales (a view count for mit_ocw, a 0 to 1 score for ms_learn): it becomes popularity_count and
    popularity_score, each filled only for the source that uses that scale, and popularity is dropped. year_taught keeps only real
    teaching years up to the export year: ms_learn's value is its catalog update year (it equals last_modified's year, so it is
    blank here), and a year after the export year is a scheduled run, moved to next_run_year."""
    cols = list(cols)
    if 'popularity' not in cols:
        return cols, rows
    ip, iy, isrc = cols.index('popularity'), cols.index('year_taught'), cols.index('source')
    out = []
    for r in rows:
        r = list(r); src = r[isrc]; pop = r[ip]; yr = r[iy]
        cnt = pop if src in COUNT_SOURCES else ''
        sc = pop if src in SCORE_SOURCES else ''
        if pop != '' and src not in COUNT_SOURCES | SCORE_SOURCES:
            raise ValueError(f'popularity has a value for {src}, which has no declared scale')
        nxt = ''
        if yr != '':
            if src in CATALOG_UPDATE_YEAR_SOURCES: yr = ''
            elif int(yr) > EXPORT_YEAR: nxt, yr = yr, ''
        r[iy] = yr
        r[ip] = cnt
        r.insert(ip + 1, sc)
        r.append(nxt)
        out.append(r)
    cols[ip] = 'popularity_count'; cols.insert(ip + 1, 'popularity_score'); cols.append('next_run_year')
    return cols, out


def drop_course_description(cols, rows):
    """description is catalogue text for the site, not a model column: the stg_course export leaves it out, so the file carries
    exactly the columns the model declares. The warehouse and the site keep it; only the export drops it."""
    if 'description' not in cols:
        return cols, rows
    i = cols.index('description')
    return cols[:i] + cols[i + 1:], [r[:i] + r[i + 1:] for r in rows]


def normalise(table, cols, rows, already_typed=False):
    """cols: list of names; rows: iterable of sequences. Returns (cols, rows) with typed values as strings.

    A column this table needs and does not have is an error, never a quiet pass. split_stg_course used to return the rows
    untouched when 'popularity' was absent, so a caller that passed the already-split name got every row back unchanged:
    the rebuild of an archived day shipped 70 courses with a 2027 teaching year the run had moved to next_run_year, and
    nothing raised. A loud failure costs a red run; a quiet one costs the numbers.
    """
    cols = list(cols)
    if table == 'stg_course' and not already_typed:
        missing = [c for c in ('popularity', 'year_taught', 'source') if c not in cols]
        if missing:
            raise ValueError(f'export_types.normalise: {table} is missing the raw column(s) {missing}. The export '
                             'splits popularity into count and score and moves a scheduled year into next_run_year; '
                             'without those columns it would hand the rows back unchanged, which is how a plausible '
                             'wrong value ships. Pass the warehouse columns, or already_typed=True for a file that has '
                             'already been through this function.')
    out_cols = list(cols)
    lv = cols.index('level') if 'level' in cols and table in ('stg_course', 'fact_family_path') else None
    if lv is not None:
        out_cols.insert(lv + 1, 'level_raw')
    out = []
    for r in rows:
        r = ['' if v is None else v for v in r]
        row = []
        for i, (c, v) in enumerate(zip(cols, r)):
            if c in INT_COLS or (c.endswith('_id') and c != 'source_id' and str(v).replace('.0', '').isdigit()):
                v = int_std(v)
            elif c in TS_COLS:
                v = ts_std(v)
            elif c in DATE_COLS:
                v = date_std(v)
            elif c in NUM_COLS:
                v = num_std(v)
            elif c == 'language':
                v = language_std(v)
            elif i == lv:
                row.append(level_std(v)); row.append(str(v)); continue
            row.append(v)
        out.append(row)
    if table == 'stg_course':
        return drop_course_description(*split_stg_course(out_cols, out))
    return out_cols, out


def check_dir(d):
    """Returns a list of (file, column, problem) for every typed column that is not in its stated form."""
    bad = []
    for f in sorted(Path(d).glob('*.csv')):
        with open(f, newline='', encoding='utf-8') as fh:
            rd = csv.DictReader(fh)
            for n, r in enumerate(rd, 2):
                for c, v in r.items():
                    if c is None or v is None:
                        continue
                    try:
                        if c in INT_COLS or (c == 'skill_id'):
                            if v != '' and not re.fullmatch(r'-?\d+', v): raise ValueError('not a whole number')
                        elif c in TS_COLS:
                            if v != '' and not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', v): raise ValueError('not a UTC instant YYYY-MM-DDTHH:MM:SSZ')
                        elif c in DATE_COLS:
                            if v != '' and not re.fullmatch(r'\d{4}-\d\d-\d\d', v): raise ValueError('not YYYY-MM-DD')
                        elif c in NUM_COLS:
                            if v != '': float(v)
                        elif c == 'language' and f.stem == 'stg_course':
                            if v != '' and not re.fullmatch(r'[a-z]{2,3}', v): raise ValueError('not a language code')
                        elif c == 'level' and f.stem in ('stg_course', 'fact_family_path'):
                            if v not in LEVELS and not (f.stem == 'fact_family_path' and v == ''): raise ValueError('not on the level scale')
                    except ValueError as e:
                        bad.append((f.name, c, f'row {n}: {e}: {v!r}'))
                        break
    return bad


if __name__ == '__main__':
    d = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/exports')
    if '--fix' in sys.argv:
        for f in sorted(d.glob('*.csv')):
            with open(f, newline='', encoding='utf-8') as fh:
                rd = csv.reader(fh); cols = next(rd); rows = list(rd)
            if 'level_raw' in cols: continue
            nc, nr = normalise(f.stem, cols, rows, already_typed=True)   # this file is already the export's shape
            if nc != cols or nr != rows:
                with open(f, 'w', newline='', encoding='utf-8') as fh:
                    w = csv.writer(fh); w.writerow(nc); w.writerows(nr)
                print('typed', f.name)
    b = check_dir(d)
    print('problems:', len(b))
    for x in b[:20]: print(x)
    sys.exit(1 if b else 0)
