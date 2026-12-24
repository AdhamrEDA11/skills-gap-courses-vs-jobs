import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""reference/world_countries.json: the boundaries the site's world map and Europe map are drawn from.

Why this exists. The maps are drawn from this file, and until now nothing in the repository could rebuild it: it was a
1 MB artifact with a provenance note and no generator. On 11 December 2026 that showed. The data placed postings in
Gibraltar (GI), Martinique (MQ) and Guadeloupe (GP), and the file held none of them, because the Natural Earth 1:50m
Admin 0 Countries layer it was cut from stops at 242 features and carries no dependencies. The map left three countries
out and the run stopped on the gap (tests/test_map_geometry.py, tests/test_pipeline.py).

What it does. Keeps the committed base, which is the reviewed 1:50m set the maps have been drawn from, and fills it from
the 1:10m Admin 0 Map Units layer, which carries the dependencies and small territories the 1:50m layer drops, at 0.01
degree. At 0.1 degree Gibraltar rounds to a line, and nine of the base's own entries (Vatican, Monaco, Maldives, Macao,
Tuvalu, Cook Is., St-Martin, St-Barthelemy, Ashmore and Cartier Is.) rounded away to nothing and have been drawn as empty
shapes ever since. After this script every territory the file lists has a shape, and every ISO territory the 1:10m layer
carries is listed. It is idempotent: a second run changes nothing, and a new country code never needs a hand edit.

Why the base is not regenerated. Today's 1:50m layer does not reproduce the committed file: it encodes France, Norway
and Taiwan without a usable ISO_A2 and draws 225 of the 237 entries differently. A full rebuild would drop FR, NO and TW
and redraw the map. The base stays as reviewed; this script only fills it.

  python pipeline/site/build_world_countries.py                      download the 1:10m layer and write the file
  python pipeline/site/build_world_countries.py --check              say what it would change, write nothing
  python pipeline/site/build_world_countries.py --units FILE         use a local copy of the 1:10m layer
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / 'reference' / 'world_countries.json'
UNITS_URL = ('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
             'ne_10m_admin_0_map_units.geojson')

NOTE_BASE = ('Natural Earth 1:50m Admin 0 Countries, public domain, https://www.naturalearthdata.com/ '
             '(file from https://github.com/nvkelso/natural-earth-vector); coordinates rounded to 0.1 degree; '
             'Somaliland, Northern Cyprus and Siachen Glacier have no ISO code and are left out')
NOTE_EXTRA = ('; the territories the 1:50m layer omits, and the listed ones it rounds away to nothing, are taken from '
              'Natural Earth 1:10m Admin 0 Map Units at 0.01 degree (pipeline/site/build_world_countries.py rebuilds this '
              'file)')

# Natural Earth's own code for the UNDOF Zone: no ISO 3166-1 code, so it stays out, like the three named above
NO_ISO = {'XD'}
ISO2 = re.compile(r'^[A-Z]{2}$')
DIGITS = 2          # 0.01 degree, for everything this script writes


def rings_of(geometry):
    if geometry['type'] == 'Polygon':
        return [geometry['coordinates']]
    if geometry['type'] == 'MultiPolygon':
        return list(geometry['coordinates'])
    return []


def area(ring):
    """The ring's area in square degrees: a ring that rounds to a line has none, so it cannot be drawn or pointed at."""
    a = 0.0
    for i in range(len(ring)):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % len(ring)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def polys_of(feature, digits=DIGITS):
    """The feature's polygons as this file stores them: rings of [lon, lat], rounded, no consecutive duplicates, and no
    ring left that has no area."""
    polys = []
    for poly in rings_of(feature['geometry']):
        rings = []
        for ring in poly:
            pts = []
            for lon, lat in ring:
                q = [round(lon, digits), round(lat, digits)]
                if not pts or pts[-1] != q:
                    pts.append(q)
            if len(pts) > 1 and pts[0] == pts[-1]:
                pts = pts[:-1]
            if len(pts) >= 3 and area(pts) > 0:
                rings.append(pts)
        if rings:
            polys.append(rings)
    return polys


def iso_of(props):
    """The feature's ISO 3166-1 alpha-2 code, or '' when it has none.

    ISO_A2_EH is the column Natural Earth keeps for the territories whose ISO_A2 holds a parent's region code instead:
    Martinique is FR-972 there and Guadeloupe FR-971, and both resolve to MQ and GP."""
    for column in ('ISO_A2_EH', 'ISO_A2'):
        code = (props.get(column) or '').strip()
        if ISO2.match(code) and code not in NO_ISO:
            return code
    return ''


def shapes_by_code(units):
    """{iso2: polygons} from the 1:10m layer, the first feature that carries the code and has a shape winning."""
    out = {}
    for feature in units['features']:
        code = iso_of(feature['properties'])
        if not code or code in out:
            continue
        polys = polys_of(feature)
        if polys:
            out[code] = polys
    return out


def changes(countries, units):
    """([{iso2, name, polys}] to append, [(entry, polys)] of listed territories that have no shape to fill in)."""
    shapes = shapes_by_code(units)
    have = {c['iso2'] for c in countries}
    filled, added, seen = [], [], set()
    for entry in countries:
        if entry['polys'] or entry['iso2'] in seen:
            continue
        seen.add(entry['iso2'])
        if entry['iso2'] in shapes:
            filled.append((entry, shapes[entry['iso2']]))
    for feature in units['features']:
        props = feature['properties']
        code = iso_of(props)
        if not code or code in have or code in seen:
            continue
        polys = polys_of(feature)
        if not polys:
            continue
        seen.add(code)
        added.append({'iso2': code, 'name': props.get('NAME') or code, 'polys': polys})
    return added, filled


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='say what it would change, write nothing')
    ap.add_argument('--units', help='a local copy of ne_10m_admin_0_map_units.geojson')
    ap.add_argument('--target', default=str(TARGET))
    a = ap.parse_args(argv)

    target = Path(a.target)
    raw = target.read_text(encoding='utf-8')
    doc = json.loads(raw)
    ascii_only = all(ord(ch) < 128 for ch in raw)

    if a.units:
        units = json.loads(Path(a.units).read_text(encoding='utf-8'))
    else:
        with urllib.request.urlopen(UNITS_URL) as r:
            units = json.loads(r.read().decode('utf-8'))

    added, filled = changes(doc['countries'], units)
    if a.check:
        print(f'{len(doc["countries"])} countries now; would add {len(added)} '
              f'({", ".join(c["iso2"] for c in added) or "none"}) and give a shape to {len(filled)} '
              f'({", ".join(e["iso2"] for e, _ in filled) or "none"})')
        return 0

    for entry, polys in filled:
        entry['polys'] = polys
    if added:
        doc['countries'] = doc['countries'] + added
    doc['source'] = NOTE_BASE + NOTE_EXTRA
    target.write_text(json.dumps(doc, separators=(',', ':'), ensure_ascii=ascii_only), encoding='utf-8')
    print(f'{len(doc["countries"])} countries in {target.name}; added {len(added)} '
          f'({", ".join(c["iso2"] for c in added) or "none"}); gave a shape to {len(filled)} '
          f'({", ".join(e["iso2"] for e, _ in filled) or "none"})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
