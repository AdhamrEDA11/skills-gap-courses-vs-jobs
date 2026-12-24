"""One definition of a gate that passed, shared by every surface that counts gates.

The site has always counted a gate as passed only when it ran: a row whose detail begins `NOT CHECKED` covers nothing in
that run, and an `EXEMPT` row belongs to a source the run marked as schema drift. On 10 December 2026 the documents
counted those five rows as passes and published `153 of 157` while the site published 148 passed, 4 advisory flags and
5 not applied for the same run. Two definitions of one word is how a document ends up contradicting the page it
describes, so the definition lives here and every counter imports it.

  from gate_tally import tally
  tally(rows)  ->  {'passed': 148, 'failed_blocking': 0, 'failed_advisory': 4, 'not_checked': 5, 'total': 157}

A row is any mapping with `passed`, `detail` and (optionally) `severity`; the severity defaults to `blocking`, which is
how gate_results records a row that has no severity column value.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import re

UNAPPLIED = ('EXEMPT', 'NOT CHECKED')

# Every shape the card and the headline have taken, so a reader can take a document's cell apart whatever wrote it.
# a78dd39 changed card() to "282 of 334 passed · 0 blocking failures · 50 advisory · 2 not checked" so the remainder
# could not be read as failures, and pipeline/warehouse/run_manifest.py went on matching "282/334": on 17 December 2026 the
# documents step failed with "quality gates is (282, 334) in data/history and 282 of 334 passed, 0 blocking failures,
# 50 advisory, 2 not checked in docs/Page1-Numbers.md", two agreeing counts read as a disagreement because the shape
# had moved. The writer and the reader now live in this module, one above the other, so they move together.
CARD = re.compile(r'^(\d+)\s*(?:of|/)\s*(\d+)(.*)$', re.S)
PARTS = re.compile(r'(\d+)\s+blocking failures?\b[^\d]*(\d+)\s+advisory(?: flags)?\b[^\d]*(\d+)\s+not checked')


def parse_card(text):
    """(passed, total) out of a card or headline this module wrote, or None when the text is no tally of a run.

    A leading "282/334" is not enough: the rest of the cell has to be a shape the writers above produce, or one of the
    two cells committed before them. tests/test_doc_numbers.py holds the reason - a cell reading "282/334 (audited)"
    must not be read as a tally of the run, because "(audited)" claims an audit the run did not perform, and a reader
    that stops at the numbers accepts the claim.
    """
    text = str(text or '').strip()
    found = CARD.match(text)
    if not found:
        return None
    passed, total = int(found.group(1)), int(found.group(2))
    if text in (f'{passed}/{total}', f'{passed}/{total} (counted by the run, not audited)'):
        return (passed, total)
    parts = PARTS.search(text)
    if not parts:
        return None
    counts = dict(passed=passed, total=total, failed_blocking=int(parts.group(1)),
                  failed_advisory=int(parts.group(2)), not_checked=int(parts.group(3)))
    return (passed, total) if text in (card(counts), headline(counts)) else None


def is_pass(value):
    """gate_results stores passed as 1/0, and a CSV read gives '1'/'0'."""
    return str(value).strip().lower() in ('1', 'true')


def unapplied(detail):
    """True for a row that records an exemption or a gate that was not checked: not a pass, and not a failure."""
    return str(detail or '').startswith(UNAPPLIED)


def tally(rows):
    """Count the rows the way the site does: passed means it ran and it passed."""
    out = dict(passed=0, failed_blocking=0, failed_advisory=0, not_checked=0, total=0)
    for row in rows:
        out['total'] += 1
        detail = row['detail'] if 'detail' in row.keys() else ''
        severity = str(row['severity'] or 'blocking') if 'severity' in row.keys() else 'blocking'
        if unapplied(detail):
            out['not_checked'] += 1
        elif is_pass(row['passed']):
            out['passed'] += 1
        elif severity == 'advisory':
            out['failed_advisory'] += 1
        else:
            out['failed_blocking'] += 1
    return out


def headline(counts):
    """The one sentence every document and page uses for a run's gates."""
    return (f"{counts['passed']} of {counts['total']} gates passed "
            f"({counts['failed_blocking']} blocking failures, {counts['failed_advisory']} advisory flags, "
            f"{counts['not_checked']} not checked)")


def card(counts):
    """The card text: the passed count with its composition beside it, so a reader cannot take the remainder for failures."""
    return (f"{counts['passed']} of {counts['total']} passed · {counts['failed_blocking']} blocking failures · "
            f"{counts['failed_advisory']} advisory · {counts['not_checked']} not checked")


def note(counts):
    """One line under the card saying what the parts mean."""
    return ('an advisory flag is a check that does not gate (median listing age by board); a not-checked gate covers '
            'nothing in this run because the source was below the row floor the check needs')
