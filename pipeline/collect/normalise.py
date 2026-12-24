"""Closed-set employment type and work mode for every posting, from committed rules (no service, no guessing).
employment_type_std: first matching rule in reference/employment_type_rules.csv wins; no raw value gives 'unknown';
a raw value no rule matches gives 'other' (seniority-only strings such as 'experienced' land here).
work_mode: a source's own statement only. Remote-only boards state remote by scope; Arbeitnow and company boards
state a flag or a workplace field; anything else is 'unknown'."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv,re
from pathlib import Path
REF=Path(__file__).resolve().parents[2]/'reference'
import html
import re
from html.parser import HTMLParser


class _Text(HTMLParser):
    """Collects the text nodes of a fragment; the tags themselves are dropped."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def text_of(value):
    """Plain text from an HTML fragment: entities decoded, tags dropped, whitespace collapsed to one space.

    Lifted from notebook 02's `txt` unchanged, because a rebuild of an archived day has to strip the same markup the run
    that published it did. A value with no markup is passed through as it stands, which is what keeps an em dash or a
    curly quote from being re-encoded.
    """
    if not value:
        return ''
    parser = _Text()
    parser.feed(html.unescape(str(value)) if '<' in str(value) else str(value))
    return re.sub(r'\s+', ' ', ' '.join(parser.parts)).strip()


def _rules():
    with open(REF/'employment_type_rules.csv',newline='',encoding='utf-8') as f:
        rows=sorted(csv.DictReader(f),key=lambda r:int(r['order']))
    return [(re.compile(r['pattern'],re.I),r['employment_type_std']) for r in rows]
RULES=_rules()
REMOTE_ONLY_SOURCES={'himalayas','jobicy','remoteok','remotive'}
HYBRID=re.compile(r'\bhybrid\b|\bhybride\b',re.I)
def employment_type_std(raw):
    s=(raw or '').strip()
    if not s:return 'unknown'
    for rx,v in RULES:
        if rx.search(s):return v
    return 'other'
def work_mode(source,remote_flag=None,workplace=None,text=''):
    """remote_flag: True/False when the source gives one; workplace: the source's own text (remote, hybrid, onsite)."""
    w=(workplace or '').strip().lower().replace(' ','')
    if w in('remote','hybrid','onsite','on-site','on_site'):return 'onsite' if w.startswith('on') else w
    if HYBRID.search(text or ''):return 'hybrid'
    if remote_flag is True:return 'remote'
    if source in REMOTE_ONLY_SOURCES:return 'remote'
    return 'unknown'

EU={'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT','LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE','GB','CH','NO','IS','UA','RS'}
NA={'US','CA','MX'}
def region_from_country(iso2):
    """Coarse region group for a posting with a resolved country; no country gives 'Other / mixed' (unresolved)."""
    if iso2 in EU:return 'Europe'
    if iso2 in NA:return 'North America'
    return 'Other / mixed'
