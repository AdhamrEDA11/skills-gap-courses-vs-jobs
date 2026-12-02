import sqlite3,os,csv,json
H=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/data');w=sqlite3.connect(H+'/warehouse.db')
TECH="('database','bi_tool','analysis','ml','engineering','cloud_data','big_data','orchestration','governance','language','tool','cloud','devops')"
CORE="('database','bi_tool','analysis','ml','engineering','cloud_data','big_data','orchestration','governance')"
w.executescript(f"""
drop table if exists mart_skill_gap;drop table if exists mart_skill_gap_role;drop table if exists fact_role_path;drop table if exists mart_course_data;
create table mart_course_data as select distinct c.course_key from stg_course c join fact_course_skill f on f.course_key=c.course_key join dim_skill s on s.skill_id=f.skill_id where (s.family in {CORE} or s.skill in ('Python','R','Excel')) and s.skill not in ('APIs','Data Cleaning x');
create table mart_skill_gap as
with dj as (select count(*) n from stg_job where is_data_job=1 and is_duplicate=0),
dc as (select count(*) n from mart_course_data),
jd as (select skill_id,count(*) jobs from fact_job_skill group by 1),
cd as (select skill_id,count(*) courses from fact_course_skill f join mart_course_data m using(course_key) group by 1)
select s.skill_id,s.skill,s.family,coalesce(jd.jobs,0) jobs,(select n from dj) data_jobs,round(1.0*coalesce(jd.jobs,0)/(select n from dj),4) demand_share,
coalesce(cd.courses,0) courses,(select n from dc) data_courses,round(1.0*coalesce(cd.courses,0)/(select n from dc),4) supply_share,
round((1.0*coalesce(jd.jobs,0)/(select n from dj))/max(1.0*coalesce(cd.courses,0)/(select n from dc),0.005),2) gap_index
from dim_skill s left join jd using(skill_id) left join cd using(skill_id);
create table mart_skill_gap_role as
with rj as (select role_family,count(*) n from stg_job where is_data_job=1 and is_duplicate=0 group by 1),
jd as (select j.role_family,f.skill_id,count(*) jobs from fact_job_skill f join stg_job j using(job_key) group by 1,2),
dc as (select count(*) n from mart_course_data),
cd as (select skill_id,count(*) courses from fact_course_skill f join mart_course_data m using(course_key) group by 1)
select jd.role_family,s.skill,s.family,jd.jobs,rj.n role_jobs,round(1.0*jd.jobs/rj.n,4) demand_share,coalesce(cd.courses,0) courses,round(1.0*coalesce(cd.courses,0)/(select n from dc),4) supply_share,
round((1.0*jd.jobs/rj.n)/max(1.0*coalesce(cd.courses,0)/(select n from dc),0.005),2) gap_index
from jd join rj using(role_family) join dim_skill s using(skill_id) left join cd using(skill_id);
create table fact_role_path(role_family text,step int,course_key text,title text,provider text,level text,hours real,new_skills text,covered_after int,required int,source_url text);
""")
roles=[r[0] for r in w.execute("select role_family from stg_job where is_data_job=1 and is_duplicate=0 group by 1 having count(*)>=10")]
for rf in roles:
    req=[r for r in w.execute(f"select skill from mart_skill_gap_role where role_family=? and jobs>=3 and demand_share>=0.08 and family in {TECH} order by demand_share desc limit 15",(rf,))]
    req={r[0] for r in req}
    cs={}
    for k,sk in w.execute("select f.course_key,s.skill from fact_course_skill f join dim_skill s using(skill_id) join mart_course_data m using(course_key)"):
        if sk in req:cs.setdefault(k,set()).add(sk)
    meta={r[0]:r for r in w.execute("select course_key,title,provider,level,duration_hours,source_url from stg_course")}
    cov=set();step=0
    while True:
        best=max(cs,key=lambda k:(len(cs[k]-cov),-(meta[k][4] or 9999)),default=None)
        if best is None or len(cs[best]-cov)<2:break
        new=cs[best]-cov;cov|=new;step+=1;m=meta[best]
        w.execute("insert into fact_role_path values(?,?,?,?,?,?,?,?,?,?,?)",(rf,step,best,m[1],m[2],m[3],m[4],', '.join(sorted(new)),len(cov),len(req),m[5]))
w.execute("alter table mart_skill_gap add column is_technical int");w.execute(f"update mart_skill_gap set is_technical=case when family in {TECH} then 1 else 0 end");
if 'is_data_course' not in [r[1] for r in w.execute('pragma table_info(stg_course)')]:w.execute('alter table stg_course add column is_data_course int default 0')
w.execute('update stg_course set is_data_course=1 where course_key in (select course_key from mart_course_data)');w.commit()
import datetime
HD=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'/data/history');os.makedirs(HD,exist_ok=True);HF=HD+'/skill_daily.csv'
today=datetime.date.today().isoformat();old=[]
if os.path.exists(HF):
    old=[r for r in csv.reader(open(HF)) if r and r[0]!=today and r[0]!='run_date']
new=[[today,sk,jobs,dj,ds,c,dc,ss] for sk,jobs,dj,ds,c,dc,ss in w.execute("select skill,jobs,data_jobs,demand_share,courses,data_courses,supply_share from mart_skill_gap")]
with open(HF,'w',newline='') as f:
    cw=csv.writer(f);cw.writerow(['run_date','skill','jobs','data_jobs','demand_share','courses','data_courses','supply_share']);cw.writerows(old+new)
os.makedirs(H+'/exports',exist_ok=True)
for t in ['dim_source','stg_course','stg_job','dim_skill','fact_job_skill','fact_course_skill','mart_skill_gap','mart_skill_gap_role','fact_role_path','fact_daily_snapshot','gate_results','pipeline_run']:
    cur=w.execute(f"select * from {t}");cols=[c[0] for c in cur.description]
    with open(f"{H}/exports/{t}.csv",'w',newline='') as f:
        cw=csv.writer(f);cw.writerow(cols);cw.writerows(cur)
print(w.execute("select count(*) from mart_course_data").fetchone(),'data courses')
for r in w.execute("select skill,jobs,demand_share,courses,supply_share,gap_index from mart_skill_gap order by jobs desc limit 12"):print(r)
print(w.execute("select role_family,count(*) from fact_role_path group by 1").fetchall())
