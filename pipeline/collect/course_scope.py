"""Public access labels for catalogue records. Never infer a fee from a certificate."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from collections import defaultdict


def access_labels(rows):
    by_url = defaultdict(set)
    for url, flag in rows:
        if url:
            by_url[url].add(str(int(flag)) if flag is not None else '?')
    labels = {}
    for url, flags in by_url.items():
        if flags == {'1'}:
            labels[url] = 'Listed free'
        elif flags == {'0'}:
            labels[url] = 'Listed paid'
        elif {'0', '1'} <= flags:
            labels[url] = 'Conflicting listings'
        else:
            labels[url] = 'Check access'
    return labels


def scope_note(page, total, free):
    if page not in ('index.html', 'p1.html', 'p4.html', 'p5.html', 'p6.html', 'p8.html'):
        return ''
    extra = ''
    if page in ('p5.html', 'p6.html'):
        extra = (' Examples and paths use only MIT listings whose details we can publish. '
                 'Microsoft Learn and freeCodeCamp contribute to the overall counts. '
                 'When listings disagree about access, check the linked course before enrolling.')
    basis = ('The free comparison excludes paid items. The full catalog includes both. ' if page == 'p5.html' else
             'Supply and gap calculations include both. ')
    return (f'<aside class="note" data-course-scope="mixed"><b>Course access</b> · '
            f'{free:,} listed free · {total-free:,} listed paid. '
            f'{basis}We count catalog entries, so the same course '
            'can appear in more than one catalog. A skill match means a mention.' + extra + '</aside>')
