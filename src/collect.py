"""v2 collectors. Raw JSON stored verbatim in data/raw.db (table raw) + pull_log. Polite: 1.5s/host, stop on 403/429."""
import sqlite3,json,time,sys,urllib.request,urllib.parse,tarfile,io,os,datetime
DB=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/data/raw.db')
UA="Mozilla/5.0 (compatible; skills-gap-research/1.0; personal portfolio project)"
os.makedirs(os.path.dirname(DB),exist_ok=True)
db=sqlite3.connect(DB,timeout=120);db.execute("pragma journal_mode=wal")
db.executescript("""create table if not exists raw(source text,page_key text,run_date text,fetched_at text,url text,body text,primary key(source,page_key,run_date));
create table if not exists pull_log(id integer primary key,source text,run_date text,started text,finished text,requests int,records int,status text,note text);""")
TODAY=datetime.date.today().isoformat()
def get(url,delay=1.5,raw=False):
    row=db.execute('select body from raw where url=? and run_date=?',(url,TODAY)).fetchone()
    if row and not raw: return json.loads(row[0])
    time.sleep(delay)
    r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=60)
    b=r.read();return b if raw else json.loads(b)
def save(src,key,url,obj):
    db.execute("insert or replace into raw values(?,?,?,?,?,?)",(src,key,TODAY,datetime.datetime.utcnow().isoformat(),url,json.dumps(obj)));db.commit()
def run(src,fn):
    t=datetime.datetime.utcnow().isoformat();req=rec=0;status='ok';note=''
    cur=db.execute("insert into pull_log(source,run_date,started,status) values(?,?,?,'running')",(src,TODAY,t));pid=cur.lastrowid
    try: req,rec,note=fn()
    except Exception as e: status='error';note=repr(e)
    db.execute("update pull_log set finished=?,requests=?,records=?,status=?,note=? where id=?",(datetime.datetime.utcnow().isoformat(),req,rec,status,str(note),pid));db.commit()
    print(src,status,'requests',req,'records',rec,note,flush=True)
def mit():
    url="https://api.learn.mit.edu/api/v1/learning_resources/?limit=100&offset=0";n=r=0;total=None
    while url:
        d=get(url);r+=1;total=d['count'];save('mit_ocw',f'p{r}',url,d);n+=len(d['results']);url=(d['next'] or '').replace('http://','https://') or None
    return r,n,f'api count {total}'
def mitx():
    url="https://api.mitxonline.mit.edu/api/v2/courses/?page_size=100";n=r=0;total=None
    while url:
        d=get(url);r+=1;total=d['count'];save('mitx_online',f'p{r}',url,d);n+=len(d['results']);url=(d['next'] or '').replace('http://','https://') or None
    return r,n,f'api count {total}'
def msl():
    d=get("https://learn.microsoft.com/api/catalog/");save('ms_learn','all','catalog',d)
    return 1,sum(len(d[k]) for k in('modules','learningPaths','courses','certifications')),{k:len(v) for k,v in d.items() if isinstance(v,list)}
def fcc():
    d=get("https://raw.githubusercontent.com/freeCodeCamp/freeCodeCamp/main/curriculum/structure/curriculum.json");save('freecodecamp','curriculum','structure/curriculum.json',d)
    n=0;req=1
    sup=get("https://api.github.com/repos/freeCodeCamp/freeCodeCamp/contents/curriculum/structure/superblocks");req+=1
    for f in sup:
        if f['name'].endswith('.json'):
            s=get(f['download_url'],1.0);req+=1;save('freecodecamp','sb_'+f['name'],f['download_url'],s);n+=len(s.get('blocks',[])) if isinstance(s,dict) else 0
    return req,n,'superblock files; blocks counted'
QS=["data analyst","data scientist","data engineer","business intelligence","machine learning engineer","analytics engineer","sql","power bi","python data","data analytics","bi developer","data architect","statistician","tableau","analytics"]
def him():
    r=n=0;seen=set()
    for q in QS:
        for p in range(1,11):
            u="https://himalayas.app/jobs/api/search?"+urllib.parse.urlencode({'q':q,'sort':'recent','page':p})
            d=get(u,2.0);r+=1;save('himalayas',f'{q}|{p}',u,d)
            js=d.get('jobs',[])
            if not js:break
            for j in js:
                if j['guid'] not in seen:seen.add(j['guid'])
    return r,len(seen),'unique guids over %d queries'%len(QS)
def him2():
    r=n=0
    for q in QS[:6]:
        for p in range(11,31):
            u="https://himalayas.app/jobs/api/search?"+urllib.parse.urlencode({'q':q,'sort':'recent','page':p})
            d=get(u,2.0);r+=1;save('himalayas',f'{q}|{p}',u,d)
            if not d.get('jobs'):break
            n+=len(d['jobs'])
    return r,n,'deeper pages 11-30 for 6 core queries'
def rem():
    d=get("https://remotive.com/api/remote-jobs?category=data");save('remotive','data','remotive data',d)
    d2=get("https://remotive.com/api/remote-jobs?category=software-dev&limit=200");save('remotive','software-dev','',d2)
    return 2,len(d['jobs'])+len(d2['jobs']),'data+software-dev'
def arb():
    r=n=0
    for p in range(1,11):
        u=f"https://www.arbeitnow.com/api/job-board-api?page={p}";d=get(u,2.0);r+=1;save('arbeitnow',f'p{p}',u,d)
        if not d['data']:break
        n+=len(d['data'])
    return r,n,'10 pages max'
def jobi():
    r=n=0;cur=None
    for i in range(10):
        u="https://jobicy.com/api/v2/remote-jobs?count=50"+("&cursor="+urllib.parse.quote(cur) if cur else "");d=get(u,2.0);r+=1;save('jobicy',f'p{i}',u,d);n+=len(d['jobs']);cur=d.get('nextCursor')
        if not d.get('hasMore') or not cur:break
    return r,n,''
def rok():
    d=get("https://remoteok.com/api");save('remoteok','all','api',d);return 1,len(d)-1,''
S={'him2':him2,'mit':mit,'mitx':mitx,'msl':msl,'fcc':fcc,'him':him,'rem':rem,'arb':arb,'jobi':jobi,'rok':rok}
if __name__=='__main__':
    for k in sys.argv[1:]:run(k,S[k])
