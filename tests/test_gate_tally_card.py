"""The gate card and the check that reads it agree, in every shape the card has taken.

On 17 December 2026 the documents step failed with:

  quality gates is (282, 334) in data/history and 282 of 334 passed, 0 blocking failures, 50 advisory, 2 not checked in
  docs/Page1-Numbers.md. One of the two is stale, so neither can be the figure the documents are checked against

Both said 282 of 334. The card had been rewritten (a78dd39) to show its parts so a reader would not take the remainder
for failures, and pipeline/warehouse/run_manifest.py went on matching "282/334" against the whole cell. Two agreeing counts, read
as a disagreement, stopped the day's documents.

The writer and the reader now sit in pipeline/warehouse/gate_tally.py, one above the other: card() writes the cell, parse_card()
takes any of its shapes apart, and run_manifest.cross() uses it instead of carrying its own pattern. This holds them to
each other: every shape the card and the headline produce must parse back to the tally they were built from, the older
"N/M (counted by the run, not audited)" cell a committed document may still carry must parse too, and a card whose
number really is wrong must still stop the run.

Run: python tests/test_gate_tally_card.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import gate_tally as GT  # noqa: E402
import run_manifest as RM  # noqa: E402

COUNTS = {'passed': 282, 'total': 334, 'failed_blocking': 0, 'failed_advisory': 50, 'not_checked': 2}
OTHER = {'passed': 148, 'total': 157, 'failed_blocking': 0, 'failed_advisory': 4, 'not_checked': 5}


def every_shape_parses_back_to_its_own_counts():
    for counts in (COUNTS, OTHER):
        for name, text in (('card', GT.card(counts)), ('headline', GT.headline(counts))):
            assert GT.parse_card(text) == (counts['passed'], counts['total']), (name, text, GT.parse_card(text))
    assert GT.parse_card('280/334 (counted by the run, not audited)') == (280, 334), 'the older cell shape'
    assert GT.parse_card('280/334') == (280, 334)
    assert GT.parse_card('') is None and GT.parse_card('n/a') is None, 'a cell with no tally must not invent one'
    # The case that failed run 50090266098: a leading pair is not enough. "(audited)" claims an audit the run did not
    # perform, so the cell must not be read as a tally of the run - tests/test_doc_numbers.py line 284 holds it too.
    assert GT.parse_card('282/334 (audited)') is None, 'an unapproved suffix was read as a tally of the run'
    assert GT.parse_card('282 of 334 passed') is None, 'a truncated card was read as a tally of the run'
    assert GT.parse_card('282 of 334 passed · 0 blocking failures · 50 advisory · 2 not checked (audited)') is None, \
        'an approved card with an unapproved suffix was read as a tally of the run'
    print('ok every card and headline shape parses back to its counts, and a cell with no tally parses to nothing')


def a_card_the_history_agrees_with_does_not_stop_the_run():
    """The end-to-end case that failed: the card's own text, compared with the same tally, must pass."""
    m, page1 = fixture(GT.card(COUNTS))
    RM.cross(m, page1)
    m, page1 = fixture(GT.headline(COUNTS))
    RM.cross(m, page1)
    m, page1 = fixture('282/334 (counted by the run, not audited)')
    RM.cross(m, page1)
    print('ok the card, the headline and the older cell all cross-check against the same tally')


def a_card_that_really_differs_still_stops_the_run():
    for wrong in ('283 of 334 passed · 0 blocking failures · 50 advisory · 2 not checked', '282/335', 'no tally here',
                  '282/334 (audited)'):
        m, page1 = fixture(wrong)
        try:
            RM.cross(m, page1)
        except SystemExit as stop:
            assert 'quality gates' in str(stop), stop
            continue
        raise AssertionError(f'a card saying {wrong!r} was accepted against a tally of {COUNTS["passed"]} of '
                             f'{COUNTS["total"]}')
    print('ok a card whose number is wrong, and a cell with no tally at all, still stop the run')


def fixture(gate_cell):
    """The manifest values and the page-1 cells cross() compares, all agreeing, with the gate cell as given."""
    m = dict(postings=100, courses=10, skills_tracked=5, placed=90, unplaced=10, reason_multiple_countries=3,
             page1_several=3, reason_unrecognised=2, skills_30plus=7, page1_ranked=7, page1_not_placeable=7,
             gates_passed=COUNTS['passed'], gates_run=COUNTS['total'], gates_failed_blocking=0,
             us_share=30.0, de_share=10.0, gb_share=5.0, top5_share=60.0, work_mode_stated=50.0,
             employment_stated=40.0, countries_only_multi=4, work_mode_unknown=50.0, employment_unknown=60.0,
             clean_rows=1000, raw_rows=1200)
    page1 = {
        ('KPI 1.1', 'Current postings'): '100',
        ('KPI 1.2', 'Course items'): '10',
        ('KPI 1.4', 'Skills mapped'): '5',
        ('Map strip', 'ONE COUNTRY'): '90',
        ('Insight', 'postings that fit no single country'): '10',
        ('Insight', 'postings with unrecognised location text'): '2',
        ('Header', 'Quality gates passed'): gate_cell,
        ('Page 8', 'United States share of placed postings'): '30.0%',
        ('Page 8', 'Germany share of placed postings'): '10.0%',
        ('Page 8', 'United Kingdom share of placed postings'): '5.0%',
        ('Page 8', 'top five countries share of placed postings'): '60.0%',
        ('Page 8', 'work mode stated'): '50.0%',
        ('Page 8', 'employment type stated'): '40.0%',
        ('Page 8', 'countries that appear only in postings naming several countries'): '4',
    }
    return m, page1


def main():
    for test in (every_shape_parses_back_to_its_own_counts, a_card_the_history_agrees_with_does_not_stop_the_run,
                 a_card_that_really_differs_still_stops_the_run):
        test()
    print('3 tests passed')


if __name__ == '__main__':
    main()
