"""Checks on the last pipeline run. Run: python tests/test_pipeline.py (needs the SQL Server warehouse that pipeline/ops/run.py just built: MSSQL_SA_PASSWORD and, if not local, MSSQL_HOST)."""
import sys,json,re,csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import wh
w=wh.connect()
def test_every_row_has_source():
    for t in('stg_course','stg_job'):
        assert w.execute(f"select count(*) from {t} where source_url is null or source_name is null").fetchone()[0]==0
def test_no_failed_gates():
    # A blocking gate that failed is a broken day. An advisory row (volume against the source's own median, median posting
    # age) is recorded and shown and does not stop the run, so it is not a failed gate here either. A row recorded as not
    # checked or exempt covers nothing in that run: it is stored with passed=0 because it did not pass, and it is not a
    # failure, so it is left out here by the same rule pipeline/warehouse/gate_tally.py applies everywhere else.
    assert w.execute("select count(*) from gate_results where passed=0 and coalesce(severity,'blocking')='blocking' "
                     "and detail not like 'NOT CHECKED%' and detail not like 'EXEMPT%'").fetchone()[0]==0
def test_shares_in_range():
    assert w.execute("select count(*) from mart_skill_gap where demand_share<0 or demand_share>1 or supply_share<0 or supply_share>1").fetchone()[0]==0
    assert w.execute("select count(*) from mart_family_skill_gap where demand_share<0 or demand_share>1").fetchone()[0]==0
def test_family_counts_add_up():
    a=w.execute("select count(*) from stg_job where is_duplicate=0").fetchone()[0]
    b=w.execute("select sum(jobs_all_sources) from mart_family_summary").fetchone()[0]
    assert a==b,(a,b)
def test_every_job_has_one_family():
    assert w.execute("select count(*) from stg_job where role_family is null or role_family=''").fetchone()[0]==0
def test_served_sources_have_a_real_pull():
    """A source that serves rows must have an ok or partial pull with real counts, and every row must be from today's run."""
    run=w.execute("select max(run_date) from pipeline_run").fetchone()[0]
    for src,req,rec,st,n in w.execute("select source,requests,records_raw,status,records_clean from pipeline_run where run_date=?",(run,)).fetchall():
        sts=[x.strip() for x in (st or '').split(',') if x.strip()]
        assert sts and all(x=='ok' or x.startswith('partial:') for x in sts),(src,st,n)
        if n: assert (req or 0)>0 and (rec or 0)>0,(src,req,rec,n)
    for t in ('stg_job','stg_course'):
        assert w.execute(f"select count(*) from {t} where collected_at<>?",(run,)).fetchone()[0]==0,t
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
    for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
        _p = str(ROOT / 'pipeline' / _d)
        if _p not in sys.path:
            sys.path.insert(0, _p)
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

# ---- the pull notice: a short pull is stated on the pages, never hidden ----
import notices
def test_pull_notice_text():
    names={'himalayas':'Himalayas','arbeitnow':'Arbeitnow'}
    assert notices.pull_notice([('himalayas','ok,ok'),('arbeitnow','ok')],names)==''
    assert notices.pull_notice([('himalayas','not collected today')],names)==''
    part=notices.pull_notice([('himalayas','ok,partial:429')],names)
    assert 'Partial pull' in part and 'Himalayas' in part and '429' in part and 'blocked' in part
    assert 'estimated' in part
    err=notices.pull_notice([('himalayas','error')],names)
    assert 'Pull failed' in err and 'Partial pull' not in err
    both=notices.pull_notice([('himalayas','partial:403'),('arbeitnow','error')],names)
    assert 'Partial pull' in both and 'Pull failed' in both and '403' in both
def test_site_states_a_short_pull():
    rows=w.execute("select source,status from pipeline_run where run_date=(select max(run_date) from pipeline_run)").fetchall()
    part=[s for s,st in rows if 'partial' in (st or '')]
    fail=[s for s,st in rows if 'error' in (st or '')]
    if not part and not fail:return             # a complete run has nothing to state
    names={r[0]:r[1] for r in w.execute("select source,source_name from dim_source").fetchall()}
    for p in sorted((ROOT/'site').glob('*.html')):
        h=p.read_text(encoding='utf-8')
        if part:
            assert 'Partial pull in the latest run' in h,p.name
            for s in part: assert names.get(s,s) in h,(p.name,s)
        if fail:
            assert 'Pull failed in the latest run' in h,p.name

# ---- country resolution (pipeline/collect/geo.py and the lookups in reference/) ----
import sys
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import geo
def test_country_named_and_place():
    assert geo.resolve('United States')[:3]==('US','United States','named')
    assert geo.resolve('London, England, United Kingdom')[0]=='GB'
    assert geo.resolve('Amsterdam, Noord-Holland, Nederland')[:3][2]=='named'
    assert geo.resolve('Berlin')[0::2]==('DE','place')
    assert geo.resolve('Zürich')[0]=='CH' and geo.resolve('Köln')[0]=='DE'
def test_country_never_guessed_from_regions():
    for t in ['Worldwide','Anywhere','EMEA','Europe','LATAM','Latin America','APAC','Americas']:
        r=geo.resolve(t); assert r[0] is None and r[2]=='unresolved' and r[3]=='region_only',(t,r)
    assert geo.resolve('Remote')[3]=='remote_only' and geo.resolve('')[3]=='no_text' and geo.resolve(None)[3]=='no_text'
def test_country_several_or_wider_than_one_stays_unresolved():
    assert geo.resolve('Canada, United States')[3]=='multiple_countries'
    assert geo.resolve('USA, Canada, USA timezones')[3]=='multiple_countries'
    assert geo.resolve('Europe, Germany')[3]=='region_and_country'
    assert geo.resolve('LATAM, Europe, USA, Canada, APAC')[0] is None
    assert geo.resolve('Albania, Algeria, Angola, Argentina, Australia, Austria')[3]=='multiple_countries'
def test_country_codes_and_words_that_are_not_countries():
    assert geo.resolve('NL - Amsterdam')[0]=='NL' and geo.resolve('London (GB)')[0]=='GB'
    assert geo.resolve('Work in the office')[0] is None          # "in", "it", "no" etc. are not codes
    assert geo.resolve('IT Support, Remote')[0] is None           # capital IT is not Italy
    assert geo.resolve('Nigeria')[0]=='NG' and geo.resolve('Niger')[0]=='NE'   # whole words only
def test_country_lookup_files_are_clean():
    import csv
    rows=list(csv.DictReader(open(ROOT/'reference'/'country_lookup.csv',encoding='utf-8')))
    seen={}
    for r in rows:
        a=geo.norm(r['alias']); assert seen.setdefault(a,r['iso2'])==r['iso2'],('alias on two countries',a)
        assert len(r['iso2'])==2
    pl={}
    for r in csv.DictReader(open(ROOT/'reference'/'place_lookup.csv',encoding='utf-8')):
        a=geo.norm(r['place']); assert pl.setdefault(a,r['iso2'])==r['iso2'],('place on two countries',a)
        assert r['iso2'] in {x['iso2'] for x in rows},('place country not in country list',r)
def test_country_columns_are_consistent():
    q=lambda s:w.execute(s).fetchone()[0]
    assert q("select count(*) from stg_job where country_method not in('named','place','unresolved') or country_method is null")==0
    assert q("select count(*) from stg_job where (case when country_iso2 is null then 1 else 0 end) != (case when country_method='unresolved' then 1 else 0 end)")==0
    assert q("select count(*) from stg_job where (case when country_unresolved_reason is null then 1 else 0 end) != (case when country_method!='unresolved' then 1 else 0 end)")==0
    assert q("select count(*) from stg_job where country_iso2 is not null and (country is null or len(country_iso2)!=2)")==0
def test_country_resolution_recomputes_from_location():
    import random
    rows=w.execute("select location,country_iso2,country_method,country_unresolved_reason from stg_job").fetchall()
    random.seed(1)
    for loc,iso,meth,reason in random.sample(rows,min(len(rows),500)):
        r=geo.resolve(loc); assert (r[0],r[2],r[3])==(iso,meth,reason),(loc,r,iso,meth,reason)
def test_country_marts_add_up():
    q=lambda s:w.execute(s).fetchone()[0]
    cur=q("select count(*) from v_job_current"); res=q("select count(*) from v_job_current where country_iso2 is not null")
    assert q("select sum(jobs) from mart_country_summary")==res
    assert q("select sum(jobs) from mart_country_coverage")==cur
    assert q("select count(*) from mart_country_skill_gap where demand_share<0 or demand_share>1")==0
def test_employment_type_rules_and_closed_set():
    import sys
    for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
        _p = str(ROOT / 'pipeline' / _d)
        if _p not in sys.path:
            sys.path.insert(0, _p)
    import normalise as n
    for raw,exp in [('Full Time','full_time'),('Part Time','part_time'),('Contract','contract'),('Intern','internship'),
                    ('Werkstudent','internship'),('Unbefristeter arbeitsvertrag','full_time'),('Befristeter arbeitsvertrag','temporary'),
                    ('Minijob','part_time'),('Freelance','freelance'),('berufserfahren','other'),('',"unknown"),(None,'unknown')]:
        assert n.employment_type_std(raw)==exp,(raw,n.employment_type_std(raw),exp)
    assert n.work_mode('himalayas')=='remote' and n.work_mode('arbeitnow',False)=='unknown' and n.work_mode('arbeitnow',True)=='remote'
    assert n.work_mode('arbeitnow',False,None,'Data Analyst (hybrid)')=='hybrid'
def test_employment_type_columns_in_warehouse():
    q=lambda s:w.execute(s).fetchone()[0]
    assert q("select count(*) from stg_job where employment_type_std not in (select employment_type_std from dim_employment_type) or employment_type_std is null")==0
    assert q("select count(*) from stg_job where work_mode not in (select work_mode from dim_work_mode) or work_mode is null")==0
    assert q("select count(*) from stg_job where employment_type is null and employment_type_std!='unknown'")==0

def test_source_kind_and_job_mix():
    q=lambda s:w.execute(s).fetchone()[0]
    assert q("select count(*) from stg_job where source_kind not in('remote_board','company_board') or source_kind is null")==0
    assert q("select count(*) from stg_job where (case when source in('greenhouse','lever','ashby') then 1 else 0 end)!=(case when source_kind='company_board' then 1 else 0 end)")==0
    cur=q("select count(*) from v_job_current")
    for m in ('mart_job_mix','mart_source_region','mart_source_family'):
        assert q(f"select sum(jobs) from {m}")==cur,m

def test_resolve_all_lists_only_named_countries():
    import geo
    assert geo.resolve_all('Germany, France or Spain')==['DE','ES','FR']
    assert geo.resolve_all('Remote')==[] and geo.resolve_all(None)==[]
    assert geo.resolve('Germany, France or Spain')[3]=='multiple_countries'

def test_dim_country_bridge_and_dedup_key():
    q=lambda s:w.execute(s).fetchone()[0]
    assert q("select count(*) from dim_country where continent is null or continent=''")==0
    assert q("select count(*) from stg_job where country_iso2 is not null and country_iso2 not in (select country_iso2 from dim_country)")==0
    assert q("select count(*) from job_country where country_iso2 not in (select country_iso2 from dim_country)")==0
    assert q("select count(*) from stg_job where country_iso2 is not null")==q("select count(*) from job_country where relation in('named','place')")
    assert q("select count(*) from job_country b join stg_job j on j.job_key=b.job_key where b.relation='listed' and j.country_iso2 is not null")==0
    assert q("select count(*) from stg_job where dedup_key is null or dedup_key=''")==0
    assert q("select count(*) from (select dedup_key from stg_job where is_duplicate=0 group by dedup_key having count(*)>1) x")==0
    assert q("select sum(single_jobs) from mart_country_reach")==q("select count(*) from v_job_current where country_iso2 is not null")

def test_namibia_code_survives_and_map_geometry_matches():
    import json
    q=lambda s:w.execute(s).fetchone()
    assert q("select country from dim_country where country_iso2='NA'")[0]=='Namibia'
    wc={c['iso2'] for c in json.load(open(ROOT/'reference'/'world_countries.json',encoding='utf-8'))['countries']}
    assert 'NA' in wc
    codes={r[0] for r in w.execute("select country_iso2 from mart_country_reach where single_jobs>0")}
    # Every code the reach table places a posting in must be drawable: a country the map cannot draw is a gap to fill
    # with geometry, not a rounding error to allow. Run 48880896544 placed postings in Gibraltar, Martinique and
    # Guadeloupe and the 1:50m layer the map was cut from had none of them; the geometry now comes from
    # pipeline/site/build_world_countries.py, which fills every territory that layer omits, and tests/test_map_geometry.py
    # reads the committed geometry and the committed reach table so the gap is caught before a run needs the warehouse.
    assert codes<=wc, codes-wc
    site=(ROOT/'site'/'p8.html')
    if site.exists():
        h=site.read_text(encoding='utf-8')
        assert 'current postings after deduplication' in h and 'never be added' in h

def test_model_verification_passes():
    sys_path=str(ROOT/'pipeline')
    import sys; sys.path.insert(0,sys_path)
    import verify_model
    res=verify_model.run(w,ROOT)
    bad=[(n,d) for g,n,ok,d in res if not ok]
    assert not bad, bad
    assert len(res)>=60

def test_column_descriptions_parse():
    rows=list(csv.reader(open(ROOT/'reference'/'column_descriptions.csv',encoding='utf-8')))
    bad=[(i,len(r)) for i,r in enumerate(rows,1) if len(r)!=3]
    assert not bad,bad

def test_no_orphan_duplicates():
    q=lambda s:w.execute(s).fetchone()[0]
    assert q("select count(*) from stg_job d where d.is_duplicate=1 and not exists (select 1 from stg_job k where k.dedup_key=d.dedup_key and k.is_duplicate=0)")==0

def test_repeated_source_id_cannot_orphan_a_duplicate():
    import dedupe
    def load(rows):
        jsight={};alias={};seen={};out=[];bridge=[]
        for job_key,dedup_key in rows:
            k,rep=dedupe.sighting(jsight,alias,job_key,dedup_key)
            if rep:continue                                  # the loader drops the repeat, as notebook 02 does
            bridge.append((job_key,k))
            if k in seen:out.append((job_key,k,1))
            else:seen[k]=1;out.append((job_key,k,0))
        table={}
        for job_key,k,dup in out:table.setdefault(job_key,(job_key,k,dup))   # the staging primary key, ignore_dup_key = on
        kept={k for _,k,dup in table.values() if dup==0}
        stored={r[0] for r in table.values()}
        return table,kept,[b for b in bridge if b[0] not in stored]
    # one source returns the same id twice with a changed title, and a second source cross-posts the changed title
    table,kept,bridge=load([('himalayas:1','acme|dataanalyst|US'),('himalayas:1','acme|dataanalystii|US'),('jobicy:9','acme|dataanalystii|US')])
    assert kept=={'acme|dataanalyst|US'},kept
    assert [r for r in table.values() if r[2]==1 and r[1] not in kept]==[],table
    assert table['jobicy:9'][2]==1                  # the cross-post stays a duplicate, so no count moves
    assert bridge==[]                               # nothing is written to the bridge for a row that is not stored
    # an id the source repeats with nothing changed is still one posting
    table,kept,bridge=load([('jobicy:1','acme|dataanalyst|US'),('jobicy:1','acme|dataanalyst|US')])
    assert kept=={'acme|dataanalyst|US'} and table['jobicy:1'][2]==0 and bridge==[],(table,bridge)
    # two different ids with the same company, title and country still deduplicate as before
    table,kept,bridge=load([('himalayas:1','acme|dataanalyst|US'),('jobicy:9','acme|dataanalyst|US')])
    assert kept=={'acme|dataanalyst|US'} and table['jobicy:9'][2]==1 and bridge==[],(table,bridge)

if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
