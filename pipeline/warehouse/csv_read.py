import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Read a table without losing a value pandas treats as missing by default.

Why. `pandas.read_csv` turns the two-letter country code `NA` into a missing value, so every table read that way loses
Namibia. On 2026-12-16 `mart_country_reach` held 233 countries and the read held 232: Namibia's row (0 single-country
postings, 23 listed mentions) was dropped, the page-1 figure "countries that appear only in postings naming several
countries" came out 112 against 113 in data/history, and the run stopped at run_manifest's two-route check. The figure
was not the only casualty: any measure or table that groups by `country_iso2` after such a read silently leaves Namibia
out, and nothing in the output says so.

What this does. Keeps every token pandas would call missing except `NA`, which is a country. The rest of the default
list is unchanged, so an empty cell is still missing and no number is invented. Pass `keep_default_na=False` yourself
when you also want the empty strings; it is accepted and the same `na_values` still apply.

  from csv_read import read
  d = read(EX / 'mart_country_reach.csv')
"""
import pandas as pd

# pandas' own default list, with 'NA' removed because it is Namibia's ISO code.
NA_VALUES = ['', '#N/A', '#N/A N/A', '#NA', '-1.#IND', '-1.#QNAN', '-NaN', '-nan', '1.#IND', '1.#QNAN', '<NA>',
             'N/A', 'NULL', 'NaN', 'None', 'n/a', 'nan', 'null']


def read(path, **kw):
    """read_csv that keeps the country code NA. Same signature otherwise."""
    kw.setdefault('keep_default_na', False)
    kw.setdefault('na_values', NA_VALUES)
    return pd.read_csv(path, **kw)
