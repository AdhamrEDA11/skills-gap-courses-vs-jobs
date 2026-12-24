"""The greenhouse metadata block must reach the parser, and the parser must stay wired to this module.
Run: python tests/test_ats_metadata.py
No warehouse, no network."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ats_metadata as A
import schema_contract as SC


def cell(nb, needle):
    for c in json.load(open(ROOT / 'notebooks' / nb))['cells']:
        s = ''.join(c['source'])
        if c['cell_type'] == 'code' and needle in s:
            return s
    raise AssertionError(needle)


def main():
    meta = [{'name': 'Employment Type', 'value': 'Full-time'},
            {'name': 'Time Type', 'value': 'Regular'},
            {'name': 'Location Type', 'value': 'On-Site'},
            {'name': 'Job Posting Location', 'value': 'Bengaluru, India'}]
    assert A.employment(meta) == 'Full-time', A.employment(meta)
    assert A.work_mode(meta) == 'On-Site', A.work_mode(meta)
    assert A.place(meta) == 'Bengaluru, India', A.place(meta)
    assert A.employment([{'name': 'Time Type', 'value': 'Regular - Unlimited'}]) == 'Regular - Unlimited'
    assert A.employment([]) is None and A.work_mode(None) is None and A.place([]) is None
    assert A.employment([{'name': 'Employment Type', 'value': '  '}]) is None
    assert A.place([{'name': 'Job Posting Location', 'value': ['Lisbon, Portugal', 'London, UK']}]) == 'Lisbon, Portugal, London, UK'
    assert A.employment([{'name': 'Employment Type', 'value': ''}, {'name': 'Employment Type', 'value': 'Intern'}]) == 'Intern'
    assert A.values([None, 'x', {'name': None, 'value': 'y'}, {'name': 'K'}]) == {}
    import normalise
    for raw in ('Full time', 'Full-time', 'Regular', 'Regular - Unlimited', 'Permanent', 'Indefinite', 'Intern',
                'Contract', 'Temporary (Fixed Term)', 'Working Student'):
        assert normalise.employment_type_std(raw) != 'unknown', raw
    gh = cell('02_clean_load.ipynb', "source='greenhouse'")
    for needle in ("meta=r.get('metadata')", 'ats_meta.employment(meta)', 'ats_meta.work_mode(meta)', 'ats_meta.place(meta)'):
        assert needle in gh, needle
    assert ',None,None,ats_meta.employment(meta),loc,' in gh, 'the metadata employment value is not in the addj employment slot'
    assert SC.OPTIONAL.get('greenhouse') == ('metadata',), SC.OPTIONAL
    print('OK: greenhouse metadata reaches the parser for employment, work mode and place, and the contract declares it')
    return 0


if __name__ == '__main__':
    sys.exit(main())
