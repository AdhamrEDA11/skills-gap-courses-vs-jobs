import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""The source register: every board and catalogue the pipeline pulls, with the terms it is read under.

Lifted out of notebook 02 unchanged so a rebuild of an archived day can name its sources the way the run that published
it did, instead of keeping a second list that drifts. The notebook inserts this list into dim_source and keys its own SN
from it; nothing here decides anything.

  from source_register import SOURCES, BY_KEY
"""
SOURCES = [('mit_ocw','course','MIT Learn (OCW)','https://learn.mit.edu/','CC BY-NC-SA, attribution','Public JSON API'),
('mitx_online','course','MITx Online','https://mitxonline.mit.edu/','MIT terms, metadata and links','Public JSON API'),
('ms_learn','course','Microsoft Learn Catalog','https://learn.microsoft.com/training/','Microsoft API Terms of Use, metadata and links','Public JSON API'),
('freecodecamp','course','freeCodeCamp curriculum','https://github.com/freeCodeCamp/freeCodeCamp/tree/main/curriculum','BSD-3-Clause','Open source repo (raw files)'),
('himalayas','job','Himalayas','https://himalayas.app/jobs','API terms: link to source, own sites only, remove expired','Public JSON API'),
('arbeitnow','job','Arbeitnow','https://www.arbeitnow.com/','Free API, credit appreciated','Public JSON API'),
('jobicy','job','Jobicy','https://jobicy.com/','Credit with direct link','Public JSON API'),
('remoteok','job','Remote OK','https://remoteok.com/','Link back and mention Remote OK','Public JSON API'),
('remotive','job','Remotive','https://remotive.com/','Attribute and link back, max 4 calls/day','Public JSON API'),
('greenhouse','job','Greenhouse career boards','https://developers.greenhouse.io/job-board.html','Public Job Board API; postings stay with each employer, only aggregates are published, link back to the employer posting','Public JSON API, curated employer list'),
('lever','job','Lever career boards','https://github.com/lever/postings-api','Postings are public; Lever documents that they may be read by third parties; only aggregates are published, link back to the posting','Public JSON API, curated employer list'),
('ashby','job','Ashby career boards','https://developers.ashbyhq.com/docs/public-job-posting-api','Public job posting API; only aggregates are published, link back to the posting','Public JSON API, curated employer list')]

# the same register keyed the way the notebook keys SN: by source
BY_KEY = {s[0]: s for s in SOURCES}
