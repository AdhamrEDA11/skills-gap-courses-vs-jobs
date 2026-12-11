"""The world map holds every country the tables place a posting in (reference/world_countries.json).

Run 48880896544 stopped on the map-geometry check with {'GI', 'MQ', 'GP'}: the data placed postings in Gibraltar,
Martinique and Guadeloupe, and the 1:50m countries layer the map is drawn from stops at 242 features and carries none
of them. A country with placed postings that the geometry cannot draw is a country the map silently leaves out, which is
why this reads the committed reach table and the committed geometry and names every code that has no shape.

The three were taken from Natural Earth 1:10m Admin 0 Map Units, which carries them (Martinique and Guadeloupe under
ISO_A2_EH, since the 10m layer gives them the French region codes FR-972 and FR-971), at 0.01 degree: at the file's
0.1 degree Gibraltar rounds to a line with no area.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WC = json.load(open(ROOT / 'reference' / 'world_countries.json', encoding='utf-8'))['countries']
BY = {c['iso2']: c for c in WC}


def area(ring):
    """The ring's area in square degrees; a ring that rounds to a line has none and cannot be drawn or pointed at."""
    a = 0.0
    for i in range(len(ring)):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % len(ring)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


rows = list(csv.DictReader(open(ROOT / 'data' / 'history' / 'mart_country_reach.csv', encoding='utf-8')))
run = max(r['run_date'] for r in rows)
placed = sorted({r['country_iso2'] for r in rows
                 if r['run_date'] == run and int(float(r['single_jobs'] or 0)) > 0})
assert placed, f'the {run} rows of mart_country_reach place no posting in any country'

missing = [k for k in placed if k not in BY]
assert not missing, f'{len(missing)} countries with placed postings have no map geometry: {missing}'

flat = [k for k in placed
        if not any(len(r) >= 3 and area(r) > 0 for p in BY[k]['polys'] for r in p)]
assert not flat, f'{len(flat)} countries have a map entry and no ring with area: {flat}'

# the three the 50m layer omits, taken from the 10m map units on 12 December 2026
for iso, name in (('GI', 'Gibraltar'), ('MQ', 'Martinique'), ('GP', 'Guadeloupe')):
    assert BY[iso]['name'] == name, BY.get(iso)

print(f'ok: all {len(placed)} countries the {run} run placed a posting in have map geometry with area')
