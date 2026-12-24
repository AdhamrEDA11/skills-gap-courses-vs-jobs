"""The pull-status notice at the top of every site page.

A source is never quietly short. Two states are stated on the pages:

- failed (status contains 'error'): the source answered with an error before the run kept anything from it. Rows are
  never carried over from an earlier day (gate G14), and a source with an error that still serves rows fails gate G13.
- partial (status 'partial:429' or 'partial:403'): the source stopped answering partway through the run. The rows kept
  are real, but the sample is shorter than a complete pull, so every count that includes it is lower than a full run.

Everything else ('ok', or a source that was not collected today) produces no notice.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import html

E = html.escape

ERR_TEXT = ('<b>Pull failed in the latest run:</b> {names}. The source answered with an error (for example HTTP 429, '
            'too many requests), so the latest run got no new rows from it. Nothing from it '
            'is shown for this run, and nothing from an earlier day is used in its place. Other sources are not affected.')

PART_TEXT = ('<b>Partial pull in the latest run:</b> {names} stopped answering partway through ({codes}), so this run '
             'holds fewer of its postings than a complete pull and every count that includes it is lower than a full '
             'run. What is shown is what the source returned; nothing was estimated or filled in. Other sources are '
             'not affected.')


def _codes(statuses):
    out = set()
    for st in statuses:
        for part in str(st or '').split(','):
            part = part.strip()
            if part.startswith('partial:') and part.split(':')[-1].isdigit():
                out.add(part.split(':')[-1])
    return sorted(out)


def pull_notice(rows, names=None):
    """rows: [(source, status)] for the latest run. names: {source: display name}. Returns the HTML banner or ''."""
    names = names or {}
    rows = list(rows or [])
    failed = [s for s, st in rows if 'error' in str(st or '')]
    partial = [(s, st) for s, st in rows if 'partial' in str(st or '')]

    def nm(src):
        return E(str(names.get(src, src)))

    out = ''
    if failed:
        out += '<div class="blocked">' + ERR_TEXT.format(names=', '.join(nm(s) for s in failed)) + '</div>'
    if partial:
        codes = _codes(st for _, st in partial)
        out += '<div class="blocked">' + PART_TEXT.format(
            names=', '.join(nm(s) for s, _ in partial),
            codes=('HTTP ' + ', '.join(codes)) if codes else 'HTTP 403 or 429') + '</div>'
    return out
