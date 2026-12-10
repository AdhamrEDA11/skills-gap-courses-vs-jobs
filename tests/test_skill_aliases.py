"""Exercise notebook 03's exact compiled aliases and precheck, without a warehouse."""
import csv
import json
import re
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def matcher(path=ROOT / 'reference' / 'skill_dictionary.csv'):
    rows = list(csv.DictReader(path.read_text().splitlines()))
    nb = json.loads((ROOT / 'notebooks/03_skills.ipynb').read_text())
    cell = next(''.join(c['source']) for c in nb['cells'] if 'def first_match' in ''.join(c['source']))
    code = cell[:cell.index('w.executemany')]
    class D:
        def itertuples(self):
            return [SimpleNamespace(**r) for r in rows]
    a = code.index('D=pd.read_csv(')
    b = code.index('SK=[]', a)
    ns = dict(D=D(), json=json, re=re)
    exec(code[:a] + code[b:], ns)
    return ns['SK'], ns['first_match']


if __name__ == '__main__':
    skills, first = matcher()
    by_name = {row[1]: row for row in skills}
    def match(name, text):
        return bool(first(by_name[name], text, text.lower()))
    yes = ['Advanced Excel', 'Excel formulas', 'Excel spreadsheets', 'pivot tables in Excel', 'Excel and SQL',
           'pivot tables in excel', 'Microsoft excel', 'proficient with excel', 'EXCEL FORMULAS', 'MS Excel, Word']
    no = ['Excel at building relationships', 'excel at presenting', 'excels at writing', 'excellent communication',
          'Excels in a fast-paced environment', 'Excel in this job', 'Excel under pressure', 'excellence']
    assert all(match('Excel', s) for s in yes), [s for s in yes if not match('Excel',s)]
    assert not any(match('Excel', s) for s in no), [s for s in no if match('Excel',s)]
    assert not any(match('Therapy / Counseling', s) for s in ['mental health products', 'degree in psychology', 'developer psychology'])
    assert all(match('Therapy / Counseling', s) for s in ['deliver therapy', 'licensed therapist', 'clinical psychologist', 'provides counselling'])
    print('ok: spreadsheet contexts retained, verb and excellent excluded; domain and degree excluded, therapy practice retained')
