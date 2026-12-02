import sqlite3,os,sys
W=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/data/warehouse.db')
sys.path.insert(0,(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/src'))
w=sqlite3.connect(W)
def test_every_row_has_source():
    for t in('stg_course','stg_job'):
        assert w.execute(f"select count(*) from {t} where source_url is null or source_name is null").fetchone()[0]==0
def test_no_failed_gates():
    assert w.execute("select count(*) from gate_results where passed=0").fetchone()[0]==0
def test_skill_matching():
    import skills,re
    comp={n:ps for n,f,ps in skills.compile_all()}
    assert any(p.search("We use Power BI and SQL Server") for p in comp['Power BI'])
    assert not any(p.search("Javascript developer") for p in comp['Java'])
    assert not any(p.search("a tough R&D role") for p in comp['R'])
def test_shares_in_range():
    assert w.execute("select count(*) from mart_skill_gap where demand_share<0 or demand_share>1 or supply_share<0 or supply_share>1").fetchone()[0]==0
if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
