"""The certificate share is a share of one population, not of two (pipeline/warehouse/run_manifest.py).

On 12 December 2026 the documents read "563 items (7.0%) carry a certificate". The numerator counted the rows on the
per-course publish switch, the 3,263 MIT courses, and the denominator was the whole catalogue, 8,031 items, so the
figure was neither set's share: the published set's own share was 17.3%. This holds the two claims to their own
populations, as a property of the numbers rather than as fixed values, so it keeps holding when the counts move.
"""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_manifest as RM


def export(rows):
    path = Path(tempfile.mkdtemp()) / 'stg_course.csv'
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['course_key', 'source', 'certificate'])
        for key, source, cert in rows:
            w.writerow([key, source, cert])
    return path


CERT = 'Certificate of Completion'
NONE = 'No Certificate'
# four rows on the publish switch, four off it; the certificate sits in a different place in each population
ROWS = [
    ('mit_ocw:1', 'mit_ocw', CERT),
    ('mit_ocw:2', 'mit_ocw', NONE),
    ('mit_ocw:3', 'mit_ocw', NONE),
    ('mitx_online:4', 'mitx_online', NONE),
    ('ms_learn:5', 'ms_learn', CERT),
    ('ms_learn:6', 'ms_learn', NONE),
    ('freecodecamp:7', 'freecodecamp', CERT),
    ('freecodecamp:8', 'freecodecamp', NONE),
]

c = RM.certificate_counts(export(ROWS), 8)
assert c['cert_count'] == 3, c                       # mit_ocw:1, ms_learn:5, freecodecamp:7
assert c['cert_pct'] == 37.5, c                      # 3 of the catalogue's 8
assert c['cert_published_count'] == 1, c             # only mit_ocw:1 is on the switch
assert c['cert_published_courses'] == 4, c           # mit_ocw x3 + mitx_online x1
assert c['cert_published_pct'] == 25.0, c            # 1 of those 4

# the property: each share reads only its own population. Adding a certificate off the switch moves the catalogue share
# and leaves the published one alone; removing the off-switch rows entirely leaves the published share identical.
off_switch_cert = ROWS + [('freecodecamp:9', 'freecodecamp', CERT)]
c2 = RM.certificate_counts(export(off_switch_cert), 9)
assert c2['cert_count'] == 4 and c2['cert_pct'] == round(100 * 4 / 9, 1), c2
assert (c2['cert_published_count'], c2['cert_published_courses'], c2['cert_published_pct']) == \
       (c['cert_published_count'], c['cert_published_courses'], c['cert_published_pct']), c2

only_switch = [r for r in ROWS if r[1] in ('mit_ocw', 'mitx_online')]
c3 = RM.certificate_counts(export(only_switch), 4)
assert c3['cert_published_pct'] == c['cert_published_pct'] == 25.0, c3

# with every row on the switch the two claims coincide, which is what makes them comparable when the pool is one pool
same = RM.certificate_counts(export(only_switch), 4)
assert same['cert_pct'] == same['cert_published_pct'], same

# and a catalogue figure that disagrees with the export never becomes the share's denominator: the share stays over the
# rows its numerator counted, and the manifest says the two figures describe different catalogues
c4 = RM.certificate_counts(export(ROWS), 9)
assert c4['cert_count'] == 3 and c4['cert_pct'] == 37.5, c4      # of the export's 8 rows, not of a catalogue of 9

print('ok certificate share: catalogue 3 of 8 = 37.5% and published 1 of 4 = 25.0% are each counted over their own '
      'population, and a catalogue figure that disagrees with the export never becomes the share')
