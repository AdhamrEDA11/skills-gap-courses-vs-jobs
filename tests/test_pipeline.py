"""Checks on the last pipeline run. Run: python tests/test_pipeline.py (needs data/warehouse.db from pipeline/run.py)."""
import sqlite3,json,re,csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
w=sqlite3.connect(ROOT/'data'/'warehouse.db')
def test_every_row_has_source():
    for t in('stg_course','stg_job'):
        assert w.execute(f"select count(*) from {t} where source_url is null or source_name is null").fetchone()[0]==0
def test_no_failed_gates():
    assert w.execute("select count(*) from gate_results where passed=0").fetchone()[0]==0
def test_shares_in_range():
    assert w.execute("select count(*) from mart_skill_gap where demand_share<0 or demand_share>1 or supply_share<0 or supply_share>1").fetchone()[0]==0
    assert w.execute("select count(*) from mart_family_skill_gap where demand_share<0 or demand_share>1").fetchone()[0]==0
def test_family_counts_add_up():
    a=w.execute("select count(*) from stg_job where is_duplicate=0").fetchone()[0]
    b=w.execute("select sum(all_jobs) from mart_family_summary").fetchone()[0]
    assert a==b,(a,b)
def test_every_job_has_one_family():
    assert w.execute("select count(*) from stg_job where role_family is null or role_family=''").fetchone()[0]==0
def _compile(skill):
    for r in csv.DictReader(open(ROOT/'reference'/'skill_dictionary.csv')):
        if r['skill']==skill:
            return [re.compile(a[3:] if a.startswith('CS:') else r'(?<![\w])(?:'+a+r')(?![\w])',0 if a.startswith('CS:') else re.I) for a in json.loads(r['alias_patterns_json'])]
def test_skill_matching():
    assert any(p.search("We use Power BI and SQL Server") for p in _compile('Power BI'))
    assert not any(p.search("Javascript developer") for p in _compile('Java'))
    assert not any(p.search("a tough R&D role") for p in _compile('R'))
    assert not any(p.search("Unity Catalog and Delta Lake") for p in _compile('Game Development'))
    assert not any(p.search("professional networking events") for p in _compile('Networking'))
if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
