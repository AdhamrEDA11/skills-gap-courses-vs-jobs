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
def test_same_day_guard(tmp_path=None):
    import sys,tempfile
    sys.path.insert(0,str(ROOT/'pipeline'))
    from run import already_refreshed
    d=Path(tempfile.mkdtemp());h=d/'skill_daily.csv'
    assert already_refreshed('2026-12-03',h) is False      # no history file yet
    h.write_text('run_date,skill,jobs\n2026-12-02,SQL,5\n')
    assert already_refreshed('2026-12-02',h) is True       # today already in history: skip
    assert already_refreshed('2026-12-03',h) is False      # a new day runs
    assert len({r[0] for r in w.execute("select run_date from pipeline_run")})>=1
def test_history_has_one_block_per_day():
    import collections
    rows=list(csv.DictReader(open(ROOT/'data'/'history'/'skill_daily.csv')))
    per=collections.Counter((r['run_date'],r['skill']) for r in rows)
    assert max(per.values())==1,'duplicate history rows for one day and skill'
if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
