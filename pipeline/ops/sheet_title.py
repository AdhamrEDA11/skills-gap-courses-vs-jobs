"""Names the private spreadsheet with the run it carries, so its title cannot go stale.

The title is the one label read before the file is opened: how far the history runs, how many run dates are in it,
which commit on main produced the run, and which run date the data belongs to. Nothing in the repository
used to write it, so it was typed by hand and drifted at the first sync after it was typed: on 7 Dec 2026 the title
still said "history to 2026-12-06, 5 run dates - repo main 907c0cb, data run 2026-12-06" while every history tab
already held 12-07. This module is that writer; the workflow runs it right after the mirror step, with the same
Google credential.

  python pipeline/ops/sheet_title.py            print the title these numbers give, write nothing
  python pipeline/ops/sheet_title.py --live     set it (needs a Google credential; the workflow supplies one)

Each field is read, never typed:
  history to <date>   the newest run date any history file holds
  <n> run dates       how many distinct run dates the history files hold together
  repo main <sha>     git rev-parse --short HEAD in the checkout: the data commit this step follows, which holds the
                      rows the Sheet just mirrored. It used to be ${GITHUB_SHA:0:7}, the commit the workflow was
                      triggered by, which is that commit's parent, so on 9 Dec 2026 the title said ca1e0fb while the
                      data it carried was 3a01dc4
  data run <date>     the run date the sync just mirrored (sheet_sync.latest_run)

A title that already says this is left alone, so a re-run writes nothing.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HIST = ROOT / 'data' / 'history'
pass  # the bootstrap above puts every pipeline folder on the path
import history_tables as H
import sheet_sync as S

NAME = 'Skills Gap exports (private, Power BI source)'
FORMAT = NAME + ' - history to {end}, {n} run dates - repo main {sha}, data run {run}'


def title_text(history_end, n_dates, sha, run):
    """The title, from the four numbers the sync already has."""
    return FORMAT.format(end=history_end, n=n_dates, sha=sha, run=run)


def history_span(dest=HIST):
    """(newest run date, how many distinct run dates) over every history file in the folder."""
    dates = set()
    for p in sorted(Path(dest).glob('*.csv')):
        dates.update(H.days(p.stem, dest))
    if not dates:
        raise SystemExit(f'no run dates in {dest}: nothing to name the Sheet with')
    return max(dates), len(dates)


def short_sha(cwd=ROOT):
    """git rev-parse --short HEAD in the checkout, the fallback when the step does not pass --sha."""
    out = subprocess.run(['git', '-C', str(cwd), 'rev-parse', '--short', 'HEAD'],
                         check=True, capture_output=True, text=True)
    return out.stdout.strip()


def sync_title(client, want):
    """Set the live title to `want` when it says something else. Returns (old title, whether it was written)."""
    old = client.title()
    if old == want:
        return old, False
    client.set_title(want)
    return old, True


class TitleClient:
    """The two Sheets API calls this module needs, built the way sheet_sync builds its client."""

    def __init__(self, service=None, spreadsheet=None):
        self.spreadsheet = spreadsheet
        if service is None:
            from google.auth import default
            from googleapiclient.discovery import build
            creds, _project = default(scopes=[S.SCOPE])
            service = build('sheets', 'v4', credentials=creds, cache_discovery=False)
        self.svc = service

    def title(self):
        got = self.svc.spreadsheets().get(spreadsheetId=self.spreadsheet, fields='properties.title').execute()
        return got.get('properties', {}).get('title', '')

    def set_title(self, text):
        self.svc.spreadsheets().batchUpdate(
            spreadsheetId=self.spreadsheet,
            body={'requests': [{'updateSpreadsheetProperties': {'properties': {'title': text},
                                                               'fields': 'title'}}]}).execute()


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--live', action='store_true', help='set the title; without it, print what it would say')
    a.add_argument('--sha', default=None, help='the commit to name (default: git rev-parse --short HEAD)')
    a.add_argument('--run', default=None, help='the run date mirrored (default: the newest in the history)')
    o = a.parse_args(argv)
    sha = o.sha or short_sha()
    trigger = (os.environ.get('GITHUB_SHA') or '')[:7]
    if trigger and trigger != sha:
        print(f'note: naming {sha}, the commit the checkout is on, not the triggering commit {trigger}: this run '
              'committed after it started, and the Sheet mirrors that commit')
    run = o.run or S.latest_run()
    end, n = history_span()
    want = title_text(end, n, sha, run)
    print(f'history files hold {n} run date(s), newest {end}; data run {run}; repo {sha}')
    if not o.live:
        print(f'would write: {want}')
        return 0
    spreadsheet, _gids = S.tabs_map()
    old, changed = sync_title(TitleClient(spreadsheet=spreadsheet), want)
    print(f'live title was: {old}')
    print(f'{"wrote" if changed else "already current"}: {want}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
