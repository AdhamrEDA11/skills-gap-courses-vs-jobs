"""Country resolution for job postings: free location text in, one country or an honest 'unresolved' out.

The lookup is ours and committed (reference/country_lookup.csv, place_lookup.csv, location_phrases.csv);
nothing here calls a service. A posting resolves to a country only when exactly one country is meant:
  named       the text names one country (name, common variant or a safe uppercase code)
  place       no country is named, but a city or region in the lookup belongs to exactly one country
  unresolved  anything else; unresolved_reason says why
Region phrases (Europe, EMEA, LATAM, Worldwide, Anywhere ...) never resolve to a country, and a region phrase
next to a country keeps the posting unresolved, because the eligibility is then wider than the country.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import csv,re,unicodedata
from functools import lru_cache
from pathlib import Path

REF=Path(__file__).resolve().parents[2]/'reference'
METHODS=('named','place','unresolved')
REASONS=('no_text','remote_only','region_only','region_and_country','multiple_countries','unrecognised')
# Uppercase two-letter codes are read only when the code is written in capitals and is safe: it is not also an
# everyday word (IN, IT, AT, NO, BE, ID, OR, ME ...) and not a US state (CA).
SAFE_CODES={'US':'US','UK':'GB','GB':'GB','DE':'DE','NL':'NL','FR':'FR','CH':'CH','ES':'ES','PT':'PT','PL':'PL','SE':'SE',
            'DK':'DK','FI':'FI','IE':'IE','CZ':'CZ','LU':'LU','AU':'AU','NZ':'NZ','SG':'SG','JP':'JP','BR':'BR','MX':'MX'}

def norm(s):
    s=unicodedata.normalize('NFKD',str(s or ''))
    s=''.join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s=s.replace('ß','ss').replace('\u2019',"'")
    return re.sub(r"[^a-z0-9']+",' ',s).strip()

@lru_cache(maxsize=1)
def tables():
    country={};names={}
    for r in csv.DictReader(open(REF/'country_lookup.csv',encoding='utf-8')):
        country[norm(r['alias'])]=r['iso2'];names.setdefault(r['iso2'],r['country'])
    for r in csv.DictReader(open(REF/'country_lookup.csv',encoding='utf-8')):
        if r['kind']=='name': names[r['iso2']]=r['country']
    place={norm(r['place']):r['iso2'] for r in csv.DictReader(open(REF/'place_lookup.csv',encoding='utf-8'))}
    region=set();work=set()
    for r in csv.DictReader(open(REF/'location_phrases.csv',encoding='utf-8')):
        (region if r['kind']=='region' else work).add(norm(r['phrase']))
    kinds={}
    for a in work:kinds[a]='work'
    for a in region:kinds[a]='region'
    for a in place:kinds[a]='place'
    for a in country:kinds[a]='country'     # a country name wins over a place or phrase of the same spelling
    alts=sorted(kinds,key=lambda a:(-len(a),a))
    rx=re.compile(r"(?<![a-z0-9'])(?:"+'|'.join(re.escape(a) for a in alts)+r")(?![a-z0-9'])")
    return dict(country=country,place=place,kinds=kinds,rx=rx,names=names)

def country_name(iso2):
    return tables()['names'].get(iso2)

def resolve(text):
    """-> (iso2 or None, country or None, method, unresolved_reason or None)"""
    if text is None or not str(text).strip():
        return None,None,'unresolved','no_text'
    t=tables(); raw=str(text)
    n=norm(raw)
    countries=set();places=set();region=False;work=False
    for m in t['rx'].finditer(n):
        k=t['kinds'][m.group(0)]
        if k=='country':countries.add(t['country'][m.group(0)])
        elif k=='place':places.add(t['place'][m.group(0)])
        elif k=='region':region=True
        else:work=True
    for code in re.findall(r"(?<![A-Za-z])([A-Z]{2})(?![A-Za-z])",unicodedata.normalize('NFKD',raw)):
        if code in SAFE_CODES:countries.add(SAFE_CODES[code])
    if len(countries)>1:return None,None,'unresolved','multiple_countries'
    if len(countries)==1:
        if region:return None,None,'unresolved','region_and_country'
        iso=next(iter(countries));return iso,country_name(iso),'named',None
    if region and places:return None,None,'unresolved','region_and_country'
    if len(places)>1:
        isos={*places}
        if len(isos)>1:return None,None,'unresolved','multiple_countries'
    if len(places)==1 and not region:
        iso=next(iter(places));return iso,country_name(iso),'place',None
    if region:return None,None,'unresolved','region_only'
    if work and not re.sub(r"(?<![a-z0-9'])(?:%s)(?![a-z0-9'])"%'|'.join(re.escape(a) for a in sorted((a for a,k in t['kinds'].items() if k=='work'),key=len,reverse=True)),' ',n).strip():
        return None,None,'unresolved','remote_only'
    return None,None,'unresolved','unrecognised'


def resolve_all(text):
    """-> sorted list of every country the text names (a name, a safe code, or a place that sits in one country).
    Used only for postings that list several countries (unresolved_reason 'multiple_countries'): each listed
    country is one bridge row. It never guesses a country that the text does not name."""
    if text is None or not str(text).strip():return []
    t=tables();raw=str(text);n=norm(raw);found=set()
    for m in t['rx'].finditer(n):
        k=t['kinds'][m.group(0)]
        if k=='country':found.add(t['country'][m.group(0)])
        elif k=='place':found.add(t['place'][m.group(0)])
    for code in re.findall(r"(?<![A-Za-z])([A-Z]{2})(?![A-Za-z])",unicodedata.normalize('NFKD',raw)):
        if code in SAFE_CODES:found.add(SAFE_CODES[code])
    return sorted(found)
