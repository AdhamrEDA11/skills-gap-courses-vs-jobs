"""A country code pandas treats as missing must not be lost from a figure.

On 2026-12-16 the 01:37 run stopped at run_manifest: the page-1 figure "countries that appear only in postings naming
several countries" was 113 in data/history and 112 in docs/Page1-Numbers.md. Both files held the same 233 rows. The
difference was the read: pandas turns the ISO code `NA` (Namibia) into a missing value by default, `groupby` drops a
missing key, and Namibia's row (0 single-country postings, 23 listed mentions) disappeared from the measure that counts
countries. The doc was one low; the run was right to stop.

This holds the read to that: the helper keeps `NA`, an empty cell is still missing, the measure counts Namibia, and the
plain csv route agrees with it. The last check runs the same frame through a default read and requires it to come out one
short, so this test fails on the code it was written for.

Run: python tests/test_na_country.py
"""
import io
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from csv_read import read as read_table          # noqa: E402
import measure_values as MV                       # noqa: E402

CSV = ('country_iso2,country,continent,region_group,single_jobs,listed_country_mentions\n'
       'NA,Namibia,Africa,Other / mixed,0,23\n'      # the country pandas calls missing
       'ZW,Zimbabwe,Africa,Other / mixed,0,7\n'      # an ordinary country in the same state
       'US,United States,North America,North America,1804,0\n'
       'DE,Germany,Europe,Europe,0,\n')              # an empty cell is still missing, not a zero


def frame():
    return read_table(io.StringIO(CSV))


def ev(frames):
    return MV.Eval(lambda n: frames[n], ['2026-12-16'], 'fixture')


def test_the_country_code_is_not_missing():
    d = frame()
    assert len(d) == 4, f'the read lost rows: {len(d)} of 4'
    assert 'NA' in set(d.country_iso2), 'the read dropped the country code NA, which is Namibia'
    assert pd.isna(d.loc[d.country_iso2 == 'DE', 'listed_country_mentions'].iloc[0]), \
        'an empty cell came back as a value, so a missing number would be counted as a real one'
    print('ok the country code NA is read as Namibia, and an empty cell is still missing')


def test_the_measure_counts_it():
    got = ev({'mart_country_reach': frame()}).countries_only_multi()
    assert got == 2, f'the measure counts {got} countries, not 2: Namibia and Zimbabwe are the two that appear only in '
    print('ok countries_only_multi counts Namibia and Zimbabwe, 2')


def test_the_other_route_agrees():
    rows = list(pd.read_csv(io.StringIO(CSV), dtype=str, keep_default_na=False).to_dict('records'))
    got = sum(1 for r in rows if int(r['single_jobs'] or 0) == 0 and int(r['listed_country_mentions'] or 0) > 0)
    assert got == ev({'mart_country_reach': frame()}).countries_only_multi() == 2, \
        f'the two routes disagree: csv {got}, measure {ev({"mart_country_reach": frame()}).countries_only_multi()}'
    print('ok the csv route and the measure agree')


def test_the_old_read_loses_it():
    """The fault, reproduced: a default read drops Namibia and the count comes out one short."""
    d = pd.read_csv(io.StringIO(CSV))
    groups = d.groupby('country_iso2', as_index=False)[['single_jobs', 'listed_country_mentions']].sum()
    got = int(((groups.single_jobs == 0) & (groups.listed_country_mentions > 0)).sum())
    assert got == 1, ('a default read no longer loses Namibia, so this test no longer proves the fault it was written '
                      f'for (it counts {got})')
    print('ok a default read drops Namibia and counts 1, which is the fault this change removes')


if __name__ == '__main__':
    test_the_country_code_is_not_missing()
    test_the_measure_counts_it()
    test_the_other_route_agrees()
    test_the_old_read_loses_it()
    print('4 tests passed')
