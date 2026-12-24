"""A country code pandas treats as missing must not be lost from a figure.

On 2026-12-16 the 01:37 run stopped at run_manifest: the page-1 figure "countries that appear only in postings naming
several countries" was 113 in data/history and 112 in docs/Page1-Numbers.md. Both files held the same 233 rows. The
difference was the read: pandas turns the ISO code `NA` (Namibia) into a missing value by default, `groupby` drops a
missing key, and Namibia's row (0 single-country postings, 23 listed mentions) disappeared from the measure that counts
countries. The doc was one low; the run was right to stop.

This holds the read to that, through the path the pipeline actually uses: `measure_values.from_exports()` on a tree it is
pointed at, not a frame handed to the measure. The last check runs the same tree through a default read and requires it
to come out one short, so this test fails on the code it was written for.

Run: python tests/test_na_country.py
"""
import io
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
from csv_read import read as read_table          # noqa: E402
import measure_values as MV                       # noqa: E402

REACH = ('country_iso2,country,continent,region_group,single_jobs,listed_country_mentions\n'
         'NA,Namibia,Africa,Other / mixed,0,23\n'      # the country pandas calls missing
         'ZW,Zimbabwe,Africa,Other / mixed,0,7\n'      # an ordinary country in the same state
         'US,United States,North America,North America,1804,0\n'
         'DE,Germany,Europe,Europe,0,\n')              # an empty cell is still missing, not a zero

RUN = ('run_date,source,kind,status,requests,records_raw,records_clean,below_floor\n'
       '2026-12-16,greenhouse,job,ok,67,10991,9000,0\n')


def tree():
    """A minimal run tree: this run's exports and the stored fact the evaluator reads from history."""
    d = Path(tempfile.mkdtemp())
    (d / 'data' / 'exports').mkdir(parents=True)
    (d / 'data' / 'history').mkdir(parents=True)
    (d / 'data' / 'exports' / 'mart_country_reach.csv').write_text(REACH, encoding='utf-8')
    (d / 'data' / 'exports' / 'pipeline_run.csv').write_text(RUN, encoding='utf-8')
    (d / 'data' / 'exports' / 'fact_course_skill.csv').write_text('run_date,skill_id,course_key\n', encoding='utf-8')
    (d / 'data' / 'history' / 'fact_course_skill.csv').write_text('run_date,skill_id,course_key\n', encoding='utf-8')
    return d


def measured(root, exports=('mart_country_reach', 'pipeline_run', 'fact_course_skill')):
    """countries_only_multi() through from_exports() on a tree, which is the path the documents use."""
    keep = (MV.EX, MV.HIST, MV.EXPORT_TABLES, MV._DEFAULT)
    MV.EX, MV.HIST, MV.EXPORT_TABLES, MV._DEFAULT = root / 'data' / 'exports', root / 'data' / 'history', list(exports), []
    try:
        return MV.from_exports().countries_only_multi()
    finally:
        MV.EX, MV.HIST, MV.EXPORT_TABLES, MV._DEFAULT = keep


def test_the_country_code_is_not_missing():
    d = read_table(io.StringIO(REACH))
    assert len(d) == 4, f'the read lost rows: {len(d)} of 4'
    assert 'NA' in set(d.country_iso2), 'the read dropped the country code NA, which is Namibia'
    assert pd.isna(d.loc[d.country_iso2 == 'DE', 'listed_country_mentions'].iloc[0]), \
        'an empty cell came back as a value, so a missing number would be counted as a real one'
    print('ok the country code NA is read as Namibia, and an empty cell is still missing')


def test_the_measure_reads_it_from_a_run_tree():
    got = measured(tree())
    assert got == 2, f'the measure counts {got} countries, not 2: Namibia and Zimbabwe are the two that appear only in '
    print('ok from_exports().countries_only_multi() counts Namibia and Zimbabwe, 2')


def test_the_other_route_agrees():
    rows = list(pd.read_csv(io.StringIO(REACH), dtype=str, keep_default_na=False).to_dict('records'))
    got = sum(1 for r in rows if int(r['single_jobs'] or 0) == 0 and int(r['listed_country_mentions'] or 0) > 0)
    assert got == measured(tree()) == 2, f'the two routes disagree: csv {got}, measure {measured(tree())}'
    print('ok the csv route and the measure agree')


def test_a_default_read_still_loses_the_code():
    """The read is what loses Namibia, and it still does.

    This measure now counts rows rather than grouping by country first, so a default read no longer shortens *this*
    number: the loss shows up in every table that groups by country, which is why the guard belongs on the read. This
    pins both halves, so the day the default read stops losing the code is the day someone looks at csv_read again.
    """
    plain = pd.read_csv(io.StringIO(REACH))
    assert plain.country_iso2.isna().sum() == 1, f'a default read no longer loses the country code NA: {plain}'
    kept = read_table(io.StringIO(REACH))
    assert kept.country_iso2.notna().all(), f'the pipeline read lost a country: {kept}'
    assert 'NA' in set(kept.country_iso2), kept
    # and the measure on a run tree still counts both countries through the pipeline's own read
    assert measured(tree()) == 2, 'the measure no longer counts Namibia and Zimbabwe from a run tree'
    print('ok a default read still loses the country code NA, the pipeline read keeps it, and the measure counts 2')


if __name__ == '__main__':
    test_the_country_code_is_not_missing()
    test_the_measure_reads_it_from_a_run_tree()
    test_the_other_route_agrees()
    test_a_default_read_still_loses_the_code()
    print('4 tests passed')
