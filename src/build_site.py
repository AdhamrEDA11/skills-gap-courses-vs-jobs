import sqlite3,os,html,statistics,json,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import blocks
R=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'');w=sqlite3.connect(R+'/data/warehouse.db');O=R+'/site';os.makedirs(O,exist_ok=True)
E=html.escape
q=lambda s,*a:w.execute(s,a).fetchall()
one=lambda s,*a:w.execute(s,a).fetchone()[0]
RUN=one("select max(run_date) from pipeline_run")
TECH="('database','bi_tool','analysis','ml','engineering','cloud_data','big_data','orchestration','governance','language','tool','cloud','big_data','devops')"
SRCS={r[0]:r for r in q("select * from dim_source")}
CSS="""body{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f4f6fa;color:#1b2a3a}header{background:#12355b;color:#fff;padding:14px 28px}header h1{margin:0;font-size:20px}
nav{background:#1f5f99;padding:6px 28px}nav a{color:#fff;margin-right:14px;font-size:13px;text-decoration:none}nav a.on{font-weight:700;border-bottom:2px solid #fff}
main{max-width:1180px;margin:18px auto;padding:0 20px}h2{color:#12355b;margin:22px 0 6px}.cards{display:flex;gap:12px;flex-wrap:wrap}.card{background:#fff;border-radius:8px;padding:12px 16px;min-width:150px;box-shadow:0 1px 3px #0002}
.card b{display:block;font-size:26px;color:#12355b}.card span{font-size:12px;color:#556}.box{background:#fff;border-radius:8px;padding:14px;margin:10px 0;box-shadow:0 1px 3px #0002}
table{border-collapse:collapse;width:100%;font-size:13px}th{background:#12355b;color:#fff;text-align:left;padding:5px 8px}td{padding:4px 8px;border-bottom:1px solid #e1e6ee}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.note{font-size:12px;color:#556;background:#fff8e1;border-left:4px solid #e0a800;padding:8px 12px;margin:10px 0}.src{font-size:12px;color:#445;margin-top:18px;border-top:1px solid #ccd;padding-top:8px}.blocked{background:#fdecea;border-left:4px solid #c0392b;padding:8px 12px;font-size:13px;margin:8px 0}
a{color:#1f5f99}"""
PAGES=[('index.html','Home'),('p1.html','1 Overview'),('p2.html','2 Skill Demand'),('p3.html','3 Course Supply'),('p4.html','4 Gap Analysis'),('p5.html','5 Skill Detail'),('p6.html','6 Role Paths'),('p7.html','7 Trends & Health'),('sources.html','Sources')]
def page(fn,title,body,used):
    nav=''.join(f'<a class="{"on" if f==fn else ""}" href="{f}">{t}</a>' for f,t in PAGES)
    links=' | '.join(f'<a href="{SRCS[s][3]}">{E(SRCS[s][2])}</a> ({E(SRCS[s][4])})' for s in used)
    open(f'{O}/{fn}','w').write(f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>{E(title)} | Data skills gap: what data jobs ask for vs what free courses teach</title><style>{CSS}</style></head><body><header><h1>Data skills gap: what data jobs ask for vs what free courses teach</h1></header><nav>{nav}</nav><main><h1>{E(title)}</h1>{body}<div class='src'><b>Sources on this page:</b> {links}. Data collected {RUN}. Every row in the warehouse keeps its own source name and URL (columns source_name, source_url). <a href='sources.html'>All sources, including blocked ones</a>. Code and docs: <a href='https://github.com/AdhamrEDA11/data-skills-gap-dashboard'>github.com/AdhamrEDA11/data-skills-gap-dashboard</a>.</div></main></body></html>")
def bars(items,width=520,color='#1f5f99',fmt=lambda v:f'{v:,}'):
    mx=max([v for _,v in items] or [1]) or 1;h=22*len(items)+4
    s=f'<svg width="{width+230}" height="{h}">'
    for i,(l,v) in enumerate(items):
        y=i*22+2;bw=int(width*v/mx)
        s+=f'<text x="0" y="{y+15}" font-size="12">{E(str(l))[:34]}</text><rect x="190" y="{y+3}" width="{max(bw,1)}" height="14" fill="{color}"/><text x="{196+bw}" y="{y+15}" font-size="12">{fmt(v)}</text>'
    return s+'</svg>'
def tbl(head,rows):
    return '<table><tr>'+''.join(f'<th>{E(h)}</th>' for h in head)+'</tr>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in r)+'</tr>' for r in rows)+'</table>'
def card(v,l):return f'<div class="card"><b>{v}</b><span>{E(l)}</span></div>'
pct=lambda x:f'{100*x:.1f}%'
JSRC=['himalayas','arbeitnow','jobicy','remoteok','remotive'];CSRC=['mit_ocw','mitx_online','ms_learn','freecodecamp']
DJ=one("select count(*) from stg_job where is_data_job=1 and is_duplicate=0");AJ=one("select count(*) from stg_job");DC=one("select count(*) from mart_course_data");AC=one("select count(*) from stg_course")
gap=q("select * from mart_skill_gap");
zero=[r for r in q(f"select skill,jobs from mart_skill_gap where courses=0 and jobs>=5 and family in {TECH} order by jobs desc")]
BLOCK="""<div class="blocked"><b>Blocked, not worked around:</b> Kaggle Learn (terms restrict automation, no API), Google Cloud Skills Boost (403 to automated requests), Stanford Online (403), OpenLearn / Open University (bot challenge), HarvardX (non-commercial terms, no API), Saylor (403). Because Google Cloud and AWS catalogs are absent, cloud skills (AWS, GCP) look under-served here partly because of this source limit, not only the market.</div>"""
# P1
src_jobs=q("select source_name,count(*) from stg_job where is_data_job=1 and is_duplicate=0 group by 1 order by 2 desc")
roles=q("select role_family,count(*) from stg_job where is_data_job=1 and is_duplicate=0 group by 1 order by 2 desc")
prov=q("select source_name,count(*) from stg_course group by 1 order by 2 desc")
dprov=q("select c.source_name,count(*) from stg_course c join mart_course_data m using(course_key) group by 1 order by 2 desc")
top=q("select skill,jobs,demand_share,courses,supply_share from mart_skill_gap order by jobs desc limit 10")
b=f"""<div class="cards">{card(f'{DJ:,}','data job postings (deduplicated)')}{card(f'{AJ:,}','job postings collected (all roles)')}{card(f'{DC:,}','data-related free courses')}{card(f'{AC:,}','catalog items collected')}{card(len(gap),'skills tracked')}{card(len(zero),'in-demand skills with 0 courses')}</div>
<div class="grid"><div class="box"><h3>Data jobs by role family</h3>{bars(roles)}</div><div class="box"><h3>Data jobs by source</h3>{bars(src_jobs)}</div></div>
<div class="grid"><div class="box"><h3>Catalog items by provider</h3>{bars(prov)}</div><div class="box"><h3>Data-related courses by provider</h3>{bars(dprov)}</div></div>
<div class="box"><h3>Top 10 skills: demand vs supply</h3>{tbl(['Skill','Postings','Demand share','Courses','Supply share'],[(E(s),j,pct(d),c,pct(sp)) for s,j,d,c,sp in top])}</div>
<div class="note">Job APIs are remote-first or Europe-based, so this describes remote and European demand. Skills are counted by dictionary match (mentions, not depth).</div>{BLOCK}"""
page('p1.html','Page 1. Market Overview',b,JSRC+CSRC)
# P2
tops=q("select skill,jobs,demand_share from mart_skill_gap where jobs>0 order by jobs desc limit 20")
rl=[r[0] for r in roles]
skl=[r[0] for r in q("select skill from mart_skill_gap order by jobs desc limit 15")]
hm=[]
for s in skl:
    row=[E(s)]
    for rf in rl:
        v=q("select demand_share,jobs from mart_skill_gap_role where role_family=? and skill=?",rf,s);ds=v[0][0] if v else 0
        row.append(f'<span style="display:block;background:rgba(31,95,153,{min(ds*1.6,1):.2f});color:{"#fff" if ds>0.35 else "#000"};padding:2px">{pct(ds)}</span>')
    hm.append(row)
sen=q("select coalesce(seniority,'not stated'),count(*) from stg_job where is_data_job=1 and is_duplicate=0 and source in('himalayas','jobicy') group by 1 order by 2 desc")
sal=q("select role_family,count(*),round(avg(salary_min)),round(avg(salary_max)) from stg_job where is_data_job=1 and is_duplicate=0 and currency='USD' and salary_period in('annual','yearly') and salary_min>0 group by 1 order by 2 desc")
nsal=one("select count(*) from stg_job where is_data_job=1 and is_duplicate=0 and salary_min>0")
b=f"""<div class="box"><h3>Top 20 skills by demand share (share of {DJ:,} data postings)</h3>{bars([(s,j) for s,j,d in tops],fmt=lambda v:f'{v} ({100*v/DJ:.0f}%)')}</div>
<div class="box"><h3>Demand share by role family (top 15 skills)</h3>{tbl(['Skill']+[E(r) for r in rl],hm)}</div>
<div class="grid"><div class="box"><h3>Seniority (Himalayas and Jobicy only, where stated)</h3>{bars(sen)}</div>
</div>"""+blocks.salary_block(w,DJ,tbl)
page('p2.html','Page 2. Skill Demand',b,JSRC)
# P3
lvl=q("select coalesce(level,'not stated'),count(*) from stg_course c join mart_course_data m using(course_key) group by 1 order by 2 desc")
yr=q("select year_taught,count(*) from stg_course c join mart_course_data m using(course_key) where year_taught is not null group by 1 order by 1")
fam=q(f"select s.family,count(distinct f.course_key) from fact_course_skill f join dim_skill s using(skill_id) join mart_course_data m using(course_key) group by 1 order by 2 desc")
dur=q("select case when duration_hours<2 then '<2h' when duration_hours<10 then '2-10h' when duration_hours<40 then '10-40h' else '40h+' end,count(*) from stg_course c join mart_course_data m using(course_key) where duration_hours is not null group by 1")
b=f"""<div class="grid"><div class="box"><h3>Data-related courses by skill family</h3>{bars(fam)}</div><div class="box"><h3>Level (as stated by the source)</h3>{bars(lvl)}<p class="note">MIT OCW and freeCodeCamp do not state a level in the API fields collected, so most show "not stated".</p></div></div>
<div class="grid"><div class="box"><h3>Last year taught / updated</h3>{bars(yr)}<p class="note">v1 found created_on is an import date, so year comes from course runs (MIT, MITx) or last_modified (Microsoft Learn).</p></div><div class="box"><h3>Duration (sources that state it)</h3>{bars(dur)}</div></div>{BLOCK}"""
page('p3.html','Page 3. Course Supply',b,CSRC)
# P4
TECHL=set(r[0] for r in q("select distinct family from dim_skill where family in "+TECH))
pts=[r for r in gap if r[3]>=5]
sx=lambda v:60+v*560/max(max(r[8] for r in pts),0.01);sy=lambda v:330-v*300/max(max(r[5] for r in pts),0.01)
svg='<svg width="720" height="370"><line x1="60" y1="330" x2="680" y2="330" stroke="#888"/><line x1="60" y1="30" x2="60" y2="330" stroke="#888"/><text x="300" y="360" font-size="12">Supply share (courses)</text><text x="4" y="20" font-size="12">Demand share (jobs)</text>'
for r in pts:
    svg+=f'<circle cx="{sx(r[8]):.0f}" cy="{sy(r[5]):.0f}" r="5" fill="{"#999" if r[2] not in TECHL else ("#c0392b" if r[9]>=5 else "#1f5f99")}" opacity=".75"/>'+(f'<text x="{sx(r[8])+7:.0f}" y="{sy(r[5])+4:.0f}" font-size="10">{E(r[1])}</text>' if (r[5]>=0.2 or r[8]>=0.08 or r[9]>=30) else '')+''
svg+='</svg>'
tg=q(f"select skill,family,jobs,demand_share,courses,supply_share,gap_index from mart_skill_gap where jobs>=10 and family in {TECH} order by gap_index desc limit 15")
ov=q(f"select skill,family,jobs,demand_share,courses,supply_share,gap_index from mart_skill_gap where courses>=10 and family in {TECH} order by gap_index asc limit 10")
b=f"""<div class="box"><h3>Demand vs supply (skills with 5+ postings; red = gap index 5 or more; grey = soft/business terms matched as words, not a data-skill finding)</h3>{svg}</div>
<div class="box"><h3>Biggest gaps (10+ postings, technical families). Gap index = demand share / max(supply share, 0.5%)</h3>{tbl(['Skill','Family','Postings','Demand','Courses','Supply','Gap index'],[(E(a),E(b_),c,pct(d),e,pct(f),g) for a,b_,c,d,e,f,g in tg])}</div>
<div class="box"><h3>Most over-supplied (10+ courses)</h3>{tbl(['Skill','Family','Postings','Demand','Courses','Supply','Gap index'],[(E(a),E(b_),c,pct(d),e,pct(f),g) for a,b_,c,d,e,f,g in ov])}</div>
<div class="note">Cloud skills (AWS, GCP) have no catalog source here because Cloud Skills Boost and AWS training are not collectable. Read those rows as a coverage limit of this project.</div>{BLOCK}"""
page('p4.html','Page 4. Gap Analysis',b,JSRC+CSRC)
# P5
sec=''
for sk,*_ in tg[:6]:
    sid=one("select skill_id from dim_skill where skill=?",sk)
    g=q("select jobs,demand_share,courses,supply_share,gap_index from mart_skill_gap where skill=?",sk)[0]
    cooc=q("select s.skill,count(*) c from fact_job_skill a join fact_job_skill b on a.job_key=b.job_key and b.skill_id<>a.skill_id join dim_skill s on s.skill_id=b.skill_id where a.skill_id=? group by 1 order by 2 desc limit 6",sid)
    byrole=q("select role_family,jobs,role_jobs from mart_skill_gap_role where skill=? order by jobs desc",sk)
    cs=q("select c.title,c.provider,coalesce(c.level,'-'),coalesce(round(c.duration_hours,1),'-'),c.source_url from stg_course c join fact_course_skill f using(course_key) join mart_course_data m using(course_key) where f.skill_id=? order by c.popularity desc nulls last limit 6",sid)
    js=q("select j.title,j.company,j.source_name,j.source_url from stg_job j join fact_job_skill f using(job_key) where f.skill_id=? and j.is_active=1 order by j.posted_at desc limit 5",sid)
    sec+=f"""<div class="box"><h3>{E(sk)}</h3><div class="cards">{card(g[0],'postings')}{card(pct(g[1]),'demand share')}{card(g[2],'data courses')}{card(pct(g[3]),'supply share')}{card(g[4],'gap index')}</div>
<p><b>Asked most by:</b> {', '.join(f'{E(a)} ({b_}/{c})' for a,b_,c in byrole)}<br><b>Mentioned together with:</b> {', '.join(f'{E(a)} ({b_})' for a,b_ in cooc)}</p>
<h4>Free courses teaching it</h4>{tbl(['Course','Provider','Level','Hours','Link'],[(E(a),E(b_ or ''),E(c),d,f'<a href="{E(e)}">source</a>') for a,b_,c,d,e in cs]) if cs else '<i>No free course in the collected catalogs.</i>'}
<h4>Recent postings</h4>{tbl(['Title','Company','Source','Link'],[(E(a),E(b_ or ''),E(c),f'<a href="{E(d)}">posting</a>') for a,b_,c,d in js])}</div>"""
page('p5.html','Page 5. Skill Detail (top 6 gaps)',sec,JSRC+CSRC)
# P6
sec=''
for rf,n in roles:
    steps=q("select step,title,provider,level,hours,new_skills,covered_after,required,source_url from fact_role_path where role_family=? order by step",rf)
    if not steps:continue
    req=steps[0][7];cov=steps[-1][6]
    allreq=[r[0] for r in q(f"select skill from mart_skill_gap_role where role_family=? and jobs>=3 and demand_share>=0.08 and family in {TECH} order by demand_share desc limit 15",rf)]
    covered=set(', '.join(s[5] for s in steps).split(', '))
    miss=[s for s in allreq if s not in covered]
    sec+=f"""<div class="box"><h3>{E(rf)} ({n} postings)</h3><div class="cards">{card(f'{cov}/{req}','top required skills covered')}{card(len(steps),'courses in greedy path')}{card(f"{sum(s[4] or 0 for s in steps):.1f} h",f"listed hours ({sum(1 for s in steps if s[4])} of {len(steps)} courses state hours)")}</div>
{tbl(['Step','Course','Provider','Hours','Adds skills','Link'],[(s[0],E(s[1]),E(s[2] or ''),(f'{s[4]:.1f}' if s[4] else '-'),E(s[5]),f'<a href="{E(s[8])}">source</a>') for s in steps])}
<p><b>Required skills not covered by this path (no course adds them together with another new skill, or none exists in the collected catalogs):</b> {', '.join(E(m) for m in miss) or 'none'}</p></div>"""
page('p6.html','Page 6. Role Learning Paths',sec+'<div class="note">Required skills = top 15 technical skills in the role (soft and business terms excluded) with 8%+ demand share and 3+ postings. Path is greedy: each step adds the most uncovered skills (a course must add at least 2 new ones), ties go to the shorter course. Courses are matched to skills by words in their title and description, so check each link before relying on it.</div>',JSRC+CSRC)
# P7
pr=q("select source,requests,records_raw,records_clean,status from pipeline_run");ge=q("select gate,scope,passed,detail from gate_results order by passed,gate")
import csv
HF=R+'/data/history/skill_daily.csv'
hist=[r for r in csv.DictReader(open(HF))] if os.path.exists(HF) else []
hdays=sorted({r['run_date'] for r in hist})
trend=''
if len(hdays)>=2:
    tsk=[r[0] for r in q("select skill from mart_skill_gap where is_technical=1 order by jobs desc limit 8")]
    trend='<div class="box"><h3>Demand share by collection day (top technical skills)</h3>'+tbl(['Skill']+hdays,[[E(s)]+[next((pct(float(r['demand_share'])) for r in hist if r['run_date']==d and r['skill']==s),'-') for d in hdays] for s in tsk])+'</div>'
snap=q("select run_date,entity,count(*) from fact_daily_snapshot group by 1,2")
fresh=q("select source_name,max(posted_at),count(*) from stg_job group by 1 order by 2 desc")
b=blocks.trend_block(w,tbl,bars)+trend+f"""<div class="box"><h3>Daily snapshots</h3>{tbl(['Run date','Entity','Rows'],snap)}<p class="note">Only {len(hdays) or 1} daily run(s) recorded in data/history so far. Day-by-day shares appear above once there are 2+ runs; weekly movers need 8+. Nothing is estimated.</p></div>
<div class="box"><h3>Rows per source, this run</h3>{tbl(['Source','API requests','Records raw','Records clean','Pull status'],[(E(a),b_,c,d,E(e)) for a,b_,c,d,e in pr])}</div>
<div class="box"><h3>Newest posting seen per job source</h3>{tbl(['Source','Newest posted_at (UTC)','Postings'],[(E(a),b_,c) for a,b_,c in fresh])}</div>
<div class="box"><h3>Quality gates ({sum(1 for g in ge if g[2])} passed, {sum(1 for g in ge if not g[2])} failed)</h3>{tbl(['Gate','Scope','Result','Detail'],[(E(a),E(b_),'pass' if c else '<b style="color:#c0392b">FAIL</b>',E(d or '')) for a,b_,c,d in ge])}</div>"""
page('p7.html','Page 7. Trends and Pipeline Health',b,JSRC+CSRC)
# sources
rows=[(f'<a href="{s[3]}">{E(s[2])}</a>',s[1],E(s[5]),E(s[4]),one("select count(*) from stg_course where source=?",s[0]) if s[1]=='course' else one("select count(*) from stg_job where source=?",s[0])) for s in SRCS.values()]
b=f"""<div class="box">{tbl(['Source','Kind','Access','Terms','Rows loaded'],rows)}</div><h2>Blocked or excluded</h2>
{tbl(['Source','Why not used'],[('Kaggle Learn','Terms limit use to personal non-commercial use and restrict automated access; no API'),('Google Cloud Skills Boost','403 to automated requests; no public API'),('Stanford Online','403 to automated requests; no API'),('OpenLearn (Open University)','Cloudflare bot challenge on every request; not bypassed'),('HarvardX / Harvard Online','Non-commercial terms, no modification, no API'),('Saylor Academy','403 to automated requests; no API'),('Yale Open Courses','Allowed by robots.txt, no API, about 40 courses. Not collected yet (low value)'),('Adzuna','Needs a free API key. Not collected until a key is registered'),('The Muse','Cloudflare challenge on automated requests'),('USAJobs','Needs a key; US federal jobs only')])}"""
page('sources.html','Sources: allowed and blocked',b,[])
# index
b=f"""<p><b>Question:</b> which data skills do employers ask for, how well do free online courses cover them, and where is the gap?</p>
<div class="cards">{card(f'{DJ:,}','data job postings')}{card(f'{DC:,}','data-related free courses')}{card(len(SRCS),'sources in use')}{card(len(gap),'skills tracked')}</div>
<div class="box"><h3>Headline gaps</h3>{tbl(['Skill','Demand share','Supply share','Gap index'],[(E(a),pct(d),pct(f),g) for a,b_,c,d,e,f,g in tg[:8]])}</div>
<p>Open the pages in the menu above. Every number comes from the warehouse built from the public APIs listed on the Sources page.</p>{BLOCK}
<div class="note">Limits: remote-first and European job sources; dictionary skill matching; only {len(set(s[0] for s in snap))} day of history so far.</div>"""
page('index.html','Data skills gap dashboard',b,JSRC+CSRC)
print('site built',DJ,DC)
