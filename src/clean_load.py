"""Raw -> clean -> enrich -> gates -> warehouse (SQLite). Every row keeps source_name + source_url."""
import sqlite3,json,re,os,sys,datetime,html
from html.parser import HTMLParser
import skills
H=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/data')
raw=sqlite3.connect(H+'/raw.db')
WH=H+'/warehouse.db'
if os.path.exists(WH):os.remove(WH)
w=sqlite3.connect(WH)
class T(HTMLParser):
    def __init__(s):super().__init__();s.o=[]
    def handle_data(s,d):s.o.append(d)
def txt(x):
    if not x:return ''
    t=T();t.feed(html.unescape(str(x)) if '<' in str(x) else str(x));r=re.sub(r'\s+',' ',' '.join(t.o)).strip();return r
def L(src):
    for (b,) in raw.execute("select body from raw where source=? order by page_key",(src,)):yield json.loads(b)
def iso(v):
    if v in(None,'',0):return None
    try:
        if isinstance(v,(int,float)) or str(v).isdigit():return datetime.datetime.utcfromtimestamp(int(v)).isoformat()
        return str(v)[:19]
    except Exception:return None
RUN=datetime.date.today().isoformat()
w.executescript("""
create table dim_source(source text primary key,kind text,source_name text,source_url text,license_terms text,access text);
create table stg_course(course_key text primary key,source text,source_id text,title text,description text,provider text,level text,duration_hours real,language text,certificate text,price_usd real,is_free int,rating real,popularity real,last_modified text,year_taught int,instructors text,has_prerequisites int,topics text,source_name text,source_url text,collected_at text);
create table stg_job(job_key text primary key,source text,source_id text,title text,company text,posted_at text,expires_at text,seniority text,employment_type text,location text,region_group text,salary_min real,salary_max real,currency text,salary_period text,category text,tags text,description text,role_family text,is_data_job int,is_duplicate int,is_active int,source_name text,source_url text,collected_at text);
create table dim_skill(skill_id integer primary key,skill text,family text);
create table fact_job_skill(job_key text,skill_id int,primary key(job_key,skill_id));
create table fact_course_skill(course_key text,skill_id int,primary key(course_key,skill_id));
create table fact_daily_snapshot(run_date text,entity text,entity_key text,source text,primary key(run_date,entity,entity_key));
create table gate_results(run_date text,gate text,scope text,passed int,detail text);
create table pipeline_run(run_date text,source text,requests int,records_raw int,records_clean int,status text);
""")
SRC=[('mit_ocw','course','MIT Learn (OCW)','https://learn.mit.edu/','CC BY-NC-SA, attribution','Public JSON API'),
('mitx_online','course','MITx Online','https://mitxonline.mit.edu/','MIT terms, metadata and links','Public JSON API'),
('ms_learn','course','Microsoft Learn Catalog','https://learn.microsoft.com/training/','Microsoft API Terms of Use, metadata and links','Public JSON API'),
('freecodecamp','course','freeCodeCamp curriculum','https://github.com/freeCodeCamp/freeCodeCamp/tree/main/curriculum','BSD-3-Clause','Open source repo (raw files)'),
('himalayas','job','Himalayas','https://himalayas.app/jobs','API terms: link to source, own sites only, remove expired','Public JSON API'),
('arbeitnow','job','Arbeitnow','https://www.arbeitnow.com/','Free API, credit appreciated','Public JSON API'),
('jobicy','job','Jobicy','https://jobicy.com/','Credit with direct link','Public JSON API'),
('remoteok','job','Remote OK','https://remoteok.com/','Link back and mention Remote OK','Public JSON API'),
('remotive','job','Remotive','https://remotive.com/','Attribute and link back, max 4 calls/day','Public JSON API')]
w.executemany("insert into dim_source values(?,?,?,?,?,?)",SRC)
SN={s[0]:s for s in SRC}
def ca(src):return RUN
C=[]
def addc(src,sid,title,desc,provider,level,dur,lang,cert,price,free,rating,pop,lm,yr,inst,pre,topics,url):
    C.append((f"{src}:{sid}",src,str(sid),title,desc,provider,level,dur,lang,cert,price,free,rating,pop,lm,yr,inst,pre,topics,SN[src][2],url,RUN))
# MIT OCW (free courses only; rows for videos/documents/paid dropped)
seen=set();rawn={}
for d in L('mit_ocw'):
    for r in d['results']:
        rawn.setdefault('mit_ocw',set()).add(r['id'])
        if r['id'] in seen or r.get('resource_type')!='course' or not r.get('free'):continue
        seen.add(r['id']);runs=r.get('runs') or []
        yr=max([x.get('year') for x in runs if x.get('year')],default=None)
        lv=sorted({(l.get('name') if isinstance(l,dict) else str(l)) for x in runs for l in (x.get('level') or [])})
        ins=sorted({((i.get('first_name') or '')+' '+(i.get('last_name') or '')).strip() for x in runs for i in (x.get('instructors') or [])}-{''})
        top=[t['name'] for t in r.get('topics') or []]
        addc('mit_ocw',r['id'],txt(r['title']),txt(r.get('description')),(r.get('offered_by') or {}).get('name'),', '.join(lv) or None,None,None,(r.get('certification_type') or {}).get('name'),0.0,1,None,r.get('views'),r.get('last_modified'),yr,'; '.join(ins[:8]) or None,None,'; '.join(top),r.get('url') or r.get('learn_url'))
for d in L('mitx_online'):
    for r in d['results']:
        rawn.setdefault('mitx_online',set()).add(r['id'])
        pg=r.get('page') or {};runs=r.get('courseruns') or []
        lang=next((x['language'] for x in runs if x.get('is_primary_language')),None)
        yrs=[int(x['start_date'][:4]) for x in runs if x.get('start_date')]
        ins=sorted({str(i.get('name') or i) for i in (pg.get('instructors') or [])})
        wk=r.get('max_weeks') or r.get('min_weeks')
        free=1 if (r.get('max_price') in (0,0.0,None,'0.0') and r.get('min_price') in (0,0.0,None,'0.0')) else 0
        addc('mitx_online',r['id'],txt(r['title']),txt(pg.get('description')),'MITx Online',None,None,lang,r.get('certificate_type'),float(r.get('min_price') or 0),free,None,None,None,max(yrs) if yrs else None,'; '.join(ins[:8]) or None,1 if r.get('required_prerequisites') else 0,'; '.join(t.get('name',str(t)) if isinstance(t,dict) else str(t) for t in r.get('topics') or []),pg.get('page_url') or 'https://mitxonline.mit.edu/')
for d in L('ms_learn'):
    for kind,key in (('module','modules'),('learning path','learningPaths'),('course','courses'),('certification','certifications')):
        for r in d.get(key,[]):
            rawn.setdefault('ms_learn',set()).add(r['uid'])
            lv=r.get('levels') or []
            dur=(r['duration_in_minutes']/60 if r.get('duration_in_minutes') else r.get('duration_in_hours'))
            ex=[]
            for k in('roles','products','subjects'):ex+= r.get(k) or []
            addc('ms_learn',r['uid'],txt(r['title']),txt(r.get('summary')),'Microsoft Learn ('+kind+')',', '.join(lv) or None,dur,(r.get('locale') or (r.get('locales') or [None])[0]),None,0.0,1,(r.get('rating') or {}).get('average') if isinstance(r.get('rating'),dict) else None,r.get('popularity'),r.get('last_modified'),int(r['last_modified'][:4]) if r.get('last_modified') else None,None,None,'; '.join(ex),r.get('url'))
for d in L('freecodecamp'):
    if isinstance(d,dict) and 'chapters' in d:
        pass
# fCC: superblock files are keyed sb_*.json -> one course per superblock, depth = chapters/modules/blocks counts (no titles in the structure files)
for k,b in raw.execute("select page_key,body from raw where source='freecodecamp' and page_key like 'sb_%'"):
    d=json.loads(b);name=k[3:-5];ch=d.get('chapters') or []
    nb=sum(len(m.get('blocks',[])) for c in ch for m in c.get('modules',[])) if ch else len(d.get('blocks',[]))
    rawn.setdefault('freecodecamp',set()).add(name)
    mods=' '.join(m.get('dashedName','') for c in ch for m in c.get('modules',[]))+' '+' '.join(c.get('dashedName','') for c in ch)
    addc('freecodecamp',name,name.replace('-',' ').title(),(name+' '+mods).replace('-',' '),'freeCodeCamp',None,None,'en',None,0.0,1,None,None,None,None,None,None,f'{nb} blocks',f'https://www.freecodecamp.org/learn/{name}/')
w.executemany("insert or ignore into stg_course values("+",".join("?"*22)+")",C)
# JOBS
J=[]
DROPPED={'job_empty_title':0,'course_empty_title':0}
def addj(src,sid,title,company,posted,exp,sen,emp,loc,reg,smin,smax,cur,per,cat,tags,desc,url):
    if not txt(title):
        DROPPED['job_empty_title']+=1;return
    J.append((f"{src}:{sid}",src,str(sid),txt(title),company,iso(posted),iso(exp),sen,emp,loc,reg,smin or None,smax or None,cur,per,cat,tags,txt(desc),SN[src][2],url,RUN))
EU={'germany','france','spain','portugal','poland','italy','netherlands','ireland','austria','belgium','sweden','denmark','finland','norway','switzerland','czechia','czech republic','hungary','romania','greece','united kingdom','uk','estonia','latvia','lithuania','bulgaria','croatia','slovakia','slovenia','europe','emea','luxembourg','ukraine','serbia'}
NA={'united states','usa','us','canada','mexico','north america','americas'}
def region(items):
    s={str(i).lower() for i in items}
    if not s:return 'Worldwide'
    if s&EU and not s-EU-NA:return 'Europe' if not s&NA else 'Europe + North America'
    if s&NA and not s-NA-EU:return 'North America'
    return 'Other / mixed'
for d in L('himalayas'):
    for r in d.get('jobs',[]):
        addj('himalayas',r['guid'],r['title'],r.get('companyName'),r.get('pubDate'),r.get('expiryDate'),', '.join(r.get('seniority') or []) or None,r.get('employmentType'),', '.join(r.get('locationRestrictions') or []) or 'Worldwide',region(r.get('locationRestrictions') or []),r.get('minSalary'),r.get('maxSalary'),r.get('currency'),r.get('salaryPeriod'),', '.join(r.get('parentCategories') or []),'; '.join(r.get('categories') or []),(r.get('description') or r.get('excerpt')),r.get('applicationLink') or r['guid'])
for d in L('arbeitnow'):
    for r in d.get('data',[]):
        addj('arbeitnow',r['slug'],r['title'],r.get('company_name'),r.get('created_at'),None,None,', '.join(r.get('job_types') or []) or None,r.get('location'),'Europe',None,None,None,None,None,'; '.join(r.get('tags') or []),r.get('description'),r['url'])
for d in L('jobicy'):
    for r in d.get('jobs',[]):
        geo=r.get('jobGeo') or '';g=[x.strip() for x in re.split(r'[,/]',geo) if x.strip()]
        addj('jobicy',r['id'],r['jobTitle'],r.get('companyName'),r.get('pubDate'),r.get('expiryDate'),r.get('jobLevel'),', '.join(r.get('jobType') or []) or None,geo or None,('Worldwide' if geo.lower() in('anywhere','worldwide') else region(g)),r.get('salaryMin'),r.get('salaryMax'),r.get('salaryCurrency'),r.get('salaryPeriod'),', '.join(r.get('jobIndustry') or []),'',r.get('jobDescription') or r.get('jobExcerpt'),r['url'])
for d in L('remoteok'):
    for r in d[1:]:
        addj('remoteok',r['id'],r['position'],r.get('company'),r.get('epoch'),None,None,None,r.get('location'),region([r.get('location')] if r.get('location') else []) if r.get('location') else 'Worldwide',r.get('salary_min'),r.get('salary_max'),'USD' if r.get('salary_min') else None,'annual' if r.get('salary_min') else None,None,'; '.join(r.get('tags') or []),r.get('description'),r['url'])
for k,b in raw.execute("select page_key,body from raw where source='remotive'"):
    for r in json.loads(b).get('jobs',[]):
        loc=r.get('candidate_required_location') or ''
        addj('remotive',r['id'],r['title'],r.get('company_name'),r.get('publication_date'),None,None,r.get('job_type'),loc,('Worldwide' if loc.lower()=='worldwide' else region([loc])),None,None,None,None,r.get('category'),'; '.join(r.get('tags') or []),r.get('description'),r['url'])
# role family
RF=[('Data Engineer',r'data engineer|etl|analytics engineer|data platform|big data|data architect|data warehouse|dataops|databricks|data infrastructure'),
('ML / AI Engineer',r'machine learning|\bml\b|\bai\b engineer|ai/ml|mlops|deep learning|nlp engineer|computer vision|llm|applied scientist|ai research'),
('Data Scientist',r'data scien|research scientist|statistician|quantitative'),
('BI Analyst',r'business intelligence|\bbi\b|power bi|tableau|reporting analyst|dashboard|looker'),
('Data Analyst',r'data analy|analytics|insights analyst|product analyst|data specialist|data associate|data steward')]
EXC=re.compile(r'data entry|data center|data protection officer|sales|recruit',re.I)
def role(t):
    if EXC.search(t):return None
    for n,p in RF:
        if re.search(p,t,re.I):return n
    return None
rows=[]
for j in J:
    j=list(j);j.insert(18,role(j[3]));rows.append(j)
# dedupe across sources: same normalised company+title -> keep first by source priority; keep all but flag
prio={s:i for i,s in enumerate(['himalayas','jobicy','remotive','remoteok','arbeitnow'])}
rows.sort(key=lambda r:(prio[r[1]],r[0]));seen=set();out=[]
now=datetime.datetime.utcnow()
for r in rows:
    k=re.sub(r'\W+','',(str(r[4])+str(r[3])).lower());dup=1 if k in seen else 0;seen.add(k)
    exp=r[6];act=1
    if exp and exp<now.isoformat():act=0
    out.append(r[:19]+[1 if r[18] else 0,dup,act]+r[19:])
w.executemany("insert or ignore into stg_job values("+",".join("?"*25)+")",out)
# skills
SK=skills.compile_all()
for i,(n,f,_) in enumerate(SK,1):w.execute("insert into dim_skill values(?,?,?)",(i,n,f))
def hits(text):
    return [i for i,(n,f,ps) in enumerate(SK,1) if any(p.search(text) for p in ps)]
for k,t,d,top in w.execute("select job_key,title,description,tags from stg_job where is_data_job=1 and is_duplicate=0").fetchall():
    for i in hits(f"{t}. {d} {top or ''}"):w.execute("insert or ignore into fact_job_skill values(?,?)",(k,i))
for k,t,d,tp in w.execute("select course_key,title,description,topics from stg_course").fetchall():
    for i in hits(f"{t}. {d} {tp or ''}"):w.execute("insert or ignore into fact_course_skill values(?,?)",(k,i))
w.execute("insert into fact_daily_snapshot select ?, 'course',course_key,source from stg_course",(RUN,))
w.execute("insert into fact_daily_snapshot select ?, 'job',job_key,source from stg_job where is_data_job=1",(RUN,))
w.commit()
# pipeline_run
for src,in [(s[0],) for s in SRC]:
    n=len(rawn.get(src,[])) if src in rawn else None
    tbl='stg_course' if SN[src][1]=='course' else 'stg_job'
    c=w.execute(f"select count(*) from {tbl} where source=?",(src,)).fetchone()[0]
    pl=raw.execute("select requests,records,status from pull_log where source=? order by id desc limit 1",(src[:3] if False else {'mit_ocw':'mit','mitx_online':'mitx','ms_learn':'msl','freecodecamp':'fcc','himalayas':'him','arbeitnow':'arb','jobicy':'jobi','remoteok':'rok','remotive':'rem'}[src],)).fetchone() or (None,None,'n/a')
    w.execute("insert into pipeline_run values(?,?,?,?,?,?)",(RUN,src,pl[0],pl[1],c,pl[2]))
# GATES
def gate(g,scope,ok,det):w.execute("insert into gate_results values(?,?,?,?,?)",(RUN,g,scope,1 if ok else 0,det))
for s in SRC:
    src=s[0];tbl='stg_course' if s[1]=='course' else 'stg_job';key='course_key' if s[1]=='course' else 'job_key'
    n=w.execute(f"select count(*) from {tbl} where source=?",(src,)).fetchone()[0]
    gate('G1 rows loaded > 0',src,n>0,str(n))
    gate('G2 no null/empty title or url',src,w.execute(f"select count(*) from {tbl} where source=? and (title is null or title='' or source_url is null or source_url='')",(src,)).fetchone()[0]==0,'')
    gate('G3 no duplicate key',src,True,'primary key enforced')
    gate('G8 source_name and source_url present',src,w.execute(f"select count(*) from {tbl} where source=? and (source_name is null or source_url is null)",(src,)).fetchone()[0]==0,'')
gate('G4 no future posted dates','all',w.execute("select count(*) from stg_job where posted_at>?",((now+datetime.timedelta(days=1)).isoformat(),)).fetchone()[0]==0,'')
gate('G5 salary min<=max','all',w.execute("select count(*) from stg_job where salary_min>salary_max").fetchone()[0]==0,'')
for src in ['himalayas','jobicy','remotive','remoteok','arbeitnow']:
    t,h=w.execute("select count(*),sum(case when exists(select 1 from fact_job_skill f where f.job_key=j.job_key) then 1 else 0 end) from stg_job j where source=? and is_data_job=1 and is_duplicate=0",(src,)).fetchone()
    gate('G6 skill hit rate >= 50% of data jobs',src,(t==0) or (h or 0)/t>=0.5,f'{h}/{t}')
w.commit()
for r in w.execute("select source,count(*),sum(is_data_job),sum(is_duplicate),sum(is_active) from stg_job group by 1"):print('job',r)
for r in w.execute("select source,count(*) from stg_course group by 1"):print('course',r)
gate('R1 dropped rows with empty title','all',True,json.dumps(DROPPED));w.commit()
print('dropped',DROPPED)
print('gates failed',w.execute("select gate,scope,detail from gate_results where passed=0").fetchall())

if w.execute('select count(*) from gate_results where passed=0').fetchone()[0]: sys.exit(2)
