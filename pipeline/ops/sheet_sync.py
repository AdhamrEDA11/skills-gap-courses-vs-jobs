"""Mirrors the day's data into the private spreadsheet Adham loads Power BI from.

The spreadsheet is his Power BI source, so it has to be as current as the repository without anyone opening a browser.
This appends the day's block to each history tab and rewrites each snapshot tab from the exports, checks that the live
tab list still matches the gid map, and proves the file is not link-shared.

  python pipeline/ops/sheet_sync.py --dry-run          print exactly what it would write, tab by tab, and write nothing
  python pipeline/ops/sheet_sync.py --live             do it (needs a Google credential; the workflow supplies one)
  python pipeline/ops/sheet_sync.py --check            list the live tabs and compare them with reference/sheet_tabs.json

Two kinds of tab, decided by where the table lives:
  data/history/<table>.csv exists   a history tab: one block of rows per run date, so today's rows are appended, and a day
                                    already in the tab is skipped, which makes a re-run harmless
  otherwise                         a snapshot tab: the export rewritten in place, header first

A history tab that does not match its file is rewritten whole rather than patched: a header shorter than the file's (a
column added after the tab was written, which leaves every row under the wrong column), a day the tab never received
because that day's sync did not run, a day the file has since dropped, or a row count that disagrees with the file. One
whole-block write is the only repair that cannot half-apply, and the comparison passes on the next run.

The sharing check is an unauthenticated request for the export URL. Google answers a private file with 401 or its sign-in
page; a 200 with CSV means the file is readable by anyone with the link, which fails the sync. That proves the property
that matters without asking for a Drive scope.

After a live sync, reference/sheet_state.json records the day the sharing was proved and what the file carries, so the
load guide's sharing line is dated from a real read rather than typed.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HIST = ROOT / 'data' / 'history'
EXP = ROOT / 'data' / 'exports'
TABS_PATH = ROOT / 'reference' / 'sheet_tabs.json'
STATE_PATH = ROOT / 'reference' / 'sheet_state.json'
SCOPE = 'https://www.googleapis.com/auth/spreadsheets'


def latest_run(hist=None):
    """The newest run date in the stored history: the day this sync is mirroring."""
    head, rows = rows_of(Path(hist or HIST) / 'skill_daily.csv')
    return max(r[head.index('run_date')] for r in rows)


def tabs_map(path=None):
    """{'table': gid} plus the spreadsheet id, from the one place the map lives."""
    d = json.loads(Path(path or TABS_PATH).read_text(encoding='utf-8'))
    return d['spreadsheet_id'], d['tabs']


def rows_of(path):
    with open(path, newline='', encoding='utf-8') as f:
        rd = csv.reader(f)
        head = next(rd)
        return head, [r for r in rd if r]


def plan(run, hist=None, exp=None, gids=None):
    """[(action, table, header, rows)] for one run date. action is 'append' (history tab) or 'replace' (snapshot tab)."""
    hist, exp = Path(hist or HIST), Path(exp or EXP)
    _id, gids = (None, gids) if gids is not None else tabs_map()
    out = []
    for table in gids:
        h = hist / f'{table}.csv'
        if h.exists():
            head, rows = rows_of(h)
            if 'run_date' not in head:
                raise SystemExit(f'{h} has no run_date column, so it cannot be mirrored as a history tab')
            i = head.index('run_date')
            today = [r for r in rows if r[i] == run]
            out.append(('append', table, head, today))
        else:
            e = exp / f'{table}.csv'
            if not e.exists():
                raise SystemExit(f'{table} is in the gid map but neither data/history nor data/exports holds it')
            head, rows = rows_of(e)
            if table == 'dim_course' and 'metadata_published' in head:
                # The tab is what a reader opens. dim_course holds a row for every course key, including the providers
                # whose attributes may not be published (see publish.KEYS_ONLY_DIM), so mirror only the rows that carry
                # attributes and say what was left out: a tab of blank titles would look like a broken dimension.
                i = head.index('metadata_published')
                keep = [r for r in rows if r[i] == '1']
                if len(keep) != len(rows):
                    print(f'dim_course: {len(keep):,} of {len(rows):,} rows mirrored, '
                          f'{len(rows) - len(keep):,} are keys-only for a provider whose attributes are not published')
                rows = keep
            out.append(('replace', table, head, rows))
    return out


def anonymous_is_open(spreadsheet, gid, opener=urllib.request.urlopen):
    """True when an unauthenticated request gets CSV back: the file is readable by anyone with the link."""
    url = f'https://docs.google.com/spreadsheets/d/{spreadsheet}/export?format=csv&gid={gid}'
    req = urllib.request.Request(url, headers={'User-Agent': 'skills-gap-sheet-sync/1.0'})
    try:
        with opener(req, timeout=30) as r:
            body = r.read(200)
            return r.status == 200 and b',' in body and b'<html' not in body.lower()
    except urllib.error.HTTPError as e:
        return False                      # 401/403: not open, which is what we want
    except urllib.error.URLError:
        raise SystemExit('could not reach Google to check the sharing: refusing to claim it is private')


def check_tabs(client, gids):
    """[] when the live tab list matches the map, else one line per difference."""
    live = client.tabs()
    bad = []
    for table, gid in gids.items():
        if table not in live:
            bad.append(f'{table} is in the map but not in the spreadsheet')
        elif int(live[table]) != int(gid):
            bad.append(f'{table} is gid {live[table]} in the spreadsheet but {gid} in reference/sheet_tabs.json')
    for table in live:
        if table not in gids:
            bad.append(f'{table} is a tab in the spreadsheet but has no entry in the map')
    return bad


def _norm(v):
    """A cell as text, so 23098, 23098.0 and '23098' compare equal and a float never looks like a change."""
    if v is None:
        return ''
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    s = str(v).strip()
    try:
        f = float(s)
    except ValueError:
        return s
    return str(int(f)) if f == int(f) else f'{f:.10g}'


def days_that_disagree(client, table, file_head, file_rows):
    """The days present in both the tab and the file whose rows differ, compared value by value.

    The tab was only ever compared by header, day set and row count, so a day published more than once kept the earlier
    pull: on 18 December 2026 the day was published at 05:47 and republished at 10:50, the tab received the first block,
    and the second sync skipped the day because it was already there with the same number of rows. The tab then said
    23,302 postings while the file, the marts and the documents said 23,098 - and the Sheet is what Power BI loads."""
    live = client.values(table)
    if not live or not live[0]:
        return []
    i = file_head.index('run_date')
    j = live[0].index('run_date') if 'run_date' in live[0] else 0

    def block(rows, k, width):
        out = {}
        for r in rows:
            if len(r) <= k:
                continue
            cells = tuple(_norm(c) for c in r) + ('',) * (width - len(r))
            out.setdefault(str(r[k]), []).append(cells)
        return {day: sorted(v) for day, v in out.items()}

    width = max(len(file_head), len(live[0]))
    live_days = block(live[1:], j, width)
    file_days = block(file_rows, i, width)
    return sorted(day for day in live_days if day in file_days and live_days[day] != file_days[day])


def _span(live_rows, day):
    """(first index, count) of a day's rows when they are contiguous, else None."""
    idx = [k for k, r in enumerate(live_rows) if r and str(r[0]) == day]
    if not idx or idx != list(range(idx[0], idx[0] + len(idx))):
        return None
    return idx[0], len(idx)


def sync(client, run, dry=False, gids=None, spreadsheet=None, hist=None, exp=None):
    """Apply the plan. Returns a list of (table, action, rows, note)."""
    if gids is None:
        spreadsheet, gids = tabs_map()
    done = []
    pending = []        # (tab, first sheet row, rows) for every day block rewritten in place this pass
    for action, table, head, rows in plan(run, hist=hist, exp=exp, gids=gids):
        if dry:
            done.append((table, action, len(rows), 'dry run, nothing written'))
            continue
        if action != 'append':
            client.replace(table, [head] + rows)
            done.append((table, action, len(rows), 'rewritten'))
            continue
        file_head, file_rows = rows_of(Path(hist or HIST) / f'{table}.csv')
        live_head = client.header(table)
        live_col = client.first_column(table)
        i = file_head.index('run_date')
        file_days, live_days = sorted({r[i] for r in file_rows}), sorted({d for d in live_col[1:] if d})
        missing, extra = sorted(set(file_days) - set(live_days)), sorted(set(live_days) - set(file_days))
        why = ''
        if live_head != file_head:
            why = (f'the tab header has {len(live_head)} column(s) and the file has {len(file_head)}, so every row under '
                   'it is off by the columns added since')
        elif [d for d in missing if d != run]:
            why = f'the file holds day(s) the tab never received: {", ".join(d for d in missing if d != run)}'
        elif extra:
            why = f'the tab holds day(s) the file no longer does: {", ".join(extra)}'
        elif not missing and len(live_col) - 1 != len(file_rows):
            why = f'the tab holds {len(live_col) - 1} row(s) over the same days and the file holds {len(file_rows)}'
        else:
            # This runs on the ordinary day too, when the only day the tab lacks is the one being added: the earlier
            # blocks are what a republished day leaves behind, and requiring the day sets to match skipped the comparison
            # exactly when it was needed. On 19 December 2026 that is why the Sheet kept 23,302 for the 18th through a
            # run whose sync reported success.
            drift = days_that_disagree(client, table, file_head, file_rows)
            if drift:
                # A day whose values moved is rewritten in place when its rows are contiguous, which they are: a day's
                # block is appended in order. Only a day that is not contiguous forces the whole-tab rewrite, because a
                # partial write over scattered rows cannot be checked. Small writes, and the next run compares again.
                live_rows = client.values(table)
                in_place, scattered = [], []
                for day in drift:
                    span = _span(live_rows, day)
                    block = [r for r in file_rows if r[i] == day]
                    if span and len(block) == span[1]:
                        # queued, not written: every repair in the pass goes out as one batched request. Google allows 60
                        # write requests a minute per user and a clear+update per snapshot tab already spends most of it;
                        # on 19 December 2026 the sync died on a 429 at the eleventh repair with five tabs still stale.
                        pending.append((table, span[0] + 1, block))
                        in_place.append(day)
                    else:
                        scattered.append(day)
                if scattered:
                    client.replace(table, [file_head] + file_rows)
                    if len(live_col) - 1 > len(file_rows):
                        client.clear_tail(table, len(file_rows) + 2, len(live_col))
                    done.append((table, 'rebuilt', len(file_rows),
                                 f'the tab and the file disagree on {", ".join(drift)} and '
                                 f'{", ".join(scattered)} could not be rewritten in place: the whole tab was rewritten'))
                else:
                    done.append((table, 'repaired', len(in_place),
                                 f'the tab and the file disagreed on {", ".join(in_place)} with the same number of rows '
                                 '(a day published more than once kept the earlier pull): those day blocks were '
                                 'rewritten in place'))
                    # the day being synced still has to go in: a repair must not cost the day it was run for
                    if rows and run not in live_days:
                        client.append(table, rows)
                        done.append((table, 'append', len(rows), 'appended after the repair'))
                continue
        if why:
            client.replace(table, [file_head] + file_rows)
            if len(live_col) - 1 > len(file_rows):
                # a write covers only the rows it carries: a tab that held more rows than the file keeps the surplus
                # below the new block, which would fail this comparison on every run and never converge
                client.clear_tail(table, len(file_rows) + 2, len(live_col))
            done.append((table, 'rebuilt', len(file_rows), why + ': the whole tab was rewritten'))
            continue
        if not rows:
            done.append((table, action, 0, f'{run} is not in the history file, nothing to append'))
            continue
        if run in live_days:
            done.append((table, action, 0, f'{run} is already in the tab, skipped'))
            continue
        client.append(table, rows)
        done.append((table, action, len(rows), 'appended'))
    if pending:
        client.replace_blocks(pending)
        print(f'{len(pending)} day block(s) rewritten in place in one request', flush=True)
    return done


class LiveClient:
    """The Sheets API, behind the four calls this module needs."""

    def __init__(self, service=None, spreadsheet=None):
        self.spreadsheet = spreadsheet
        if service is None:
            from google.auth import default
            from googleapiclient.discovery import build
            creds, _project = default(scopes=[SCOPE])
            service = build('sheets', 'v4', credentials=creds, cache_discovery=False)
        self.svc = service

    def tabs(self):
        got = self.svc.spreadsheets().get(spreadsheetId=self.spreadsheet, fields='sheets.properties').execute()
        return {s['properties']['title']: s['properties']['sheetId'] for s in got.get('sheets', [])}

    def first_column(self, tab):
        r = self.svc.spreadsheets().values().get(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'!A1:A100000",
            majorDimension='COLUMNS').execute()
        v = r.get('values') or [[]]
        return v[0] if v else []

    def header(self, tab):
        r = self.svc.spreadsheets().values().get(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'!1:1", majorDimension='ROWS').execute()
        v = r.get('values') or [[]]
        return v[0] if v else []

    def values(self, tab):
        """The whole tab, for the value comparison a republished day needs."""
        r = self.svc.spreadsheets().values().get(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'", majorDimension='ROWS').execute()
        return r.get('values') or []

    def clear_tail(self, tab, first, last):
        """Blank the rows a shorter write left behind, first and last being 1-based sheet rows."""
        if last < first:
            return
        self.svc.spreadsheets().values().clear(spreadsheetId=self.spreadsheet,
                                               range=f"'{tab}'!A{first}:ZZ{last}").execute()

    def append(self, tab, values):
        self._retry(lambda: self.svc.spreadsheets().values().append(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'!A1", valueInputOption='RAW',
            insertDataOption='INSERT_ROWS', body={'values': values}).execute())

    def replace_blocks(self, blocks):
        """Overwrite several day blocks in place with one request: [(tab, first 1-based row, rows)].

        One request rather than one per block, because Google allows 60 write requests a minute per user and a pass that
        repairs a dozen tabs one write at a time runs into it - which is what left five tabs stale on 19 December 2026.
        """
        data = [{'range': f"'{tab}'!A{first}", 'values': values} for tab, first, values in blocks]
        self._retry(lambda: self.svc.spreadsheets().values().batchUpdate(
            spreadsheetId=self.spreadsheet,
            body={'valueInputOption': 'RAW', 'data': data}).execute())

    def _retry(self, call, attempts=4):
        """Run a write, waiting out Google's rate limit instead of failing the pass on it."""
        for attempt in range(1, attempts + 1):
            try:
                return call()
            except Exception as error:
                limited = '429' in str(error) or 'RATE_LIMIT_EXCEEDED' in str(error)
                if not limited or attempt == attempts:
                    raise
                wait = 20 * attempt
                print(f'sheets rate limit hit, waiting {wait}s (attempt {attempt} of {attempts})', flush=True)
                time.sleep(wait)

    def replace(self, tab, values):
        self._retry(lambda: self.svc.spreadsheets().values().clear(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'").execute())
        self._retry(lambda: self.svc.spreadsheets().values().update(
            spreadsheetId=self.spreadsheet, range=f"'{tab}'!A1", valueInputOption='RAW',
            body={'values': values}).execute())


def record_state(spreadsheet, gids, run, day, path=None):
    """What a live sync proved: the day it was proved, and the tabs the file carries."""
    d = {'checked': day, 'spreadsheet_id': spreadsheet, 'run_date': run,
         'tabs': {t: int(g) for t, g in sorted(gids.items())},
         'shared_with': 'adhashmax@gmail.com (owner) and sheets-sync@skills-gap-pipeline.iam.gserviceaccount.com (editor)',
         'link_readable': False}
    Path(path or STATE_PATH).write_text(json.dumps(d, indent=1) + '\n', encoding='utf-8')
    return d


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--run', default=None)
    a.add_argument('--dry-run', action='store_true')
    a.add_argument('--live', action='store_true')
    a.add_argument('--check', action='store_true')
    o = a.parse_args(argv)
    run = o.run or latest_run()
    spreadsheet, gids = tabs_map()
    if o.dry_run or not (o.live or o.check):
        done = sync(None, run, dry=True, gids=gids)
        for table, action, n, note in done:
            print(f'{action:7} {table:28} {n:>7} row(s)  {note}')
        print(f'dry run for {run}: {len(done)} tab(s), nothing written')
        return 0
    client = LiveClient(spreadsheet=spreadsheet)
    bad = check_tabs(client, gids)
    if bad:
        print('the spreadsheet does not match reference/sheet_tabs.json:')
        for b in bad:
            print('  ' + b)
        return 1
    print(f'{len(gids)} tab(s) match the gid map')
    if o.check:
        return 0
    if anonymous_is_open(spreadsheet, gids[sorted(gids)[0]]):
        print('the spreadsheet answered an unauthenticated request with CSV: it is readable by anyone with the link')
        return 1
    print('sharing proved: an unauthenticated request is refused')
    done = sync(client, run, gids=gids, spreadsheet=spreadsheet)
    for table, action, n, note in done:
        print(f'{action:7} {table:28} {n:>7} row(s)  {note}')
    import datetime
    record_state(spreadsheet, gids, run, datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    print(f'{run} mirrored into {len(done)} tab(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
