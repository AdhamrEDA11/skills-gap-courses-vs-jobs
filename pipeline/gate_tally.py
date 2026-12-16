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
UNAPPLIED = ('EXEMPT', 'NOT CHECKED')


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
