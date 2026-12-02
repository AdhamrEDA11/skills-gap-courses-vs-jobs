"""Analysis blocks for the site: salary (suppressed thin cells) and posting-date trends."""
import statistics,html
E=html.escape
MINN=10
def _stat(vs):
    vs=sorted(vs);qs=statistics.quantiles(vs,n=4) if len(vs)>=4 else [vs[0],statistics.median(vs),vs[-1]]
    return statistics.median(vs),qs[0],qs[2]
def salary_block(w,DJ,tbl):
    q=lambda s,*a:w.execute(s,a).fetchall()
    rows=q("select job_key,role_family,seniority,(salary_min+coalesce(nullif(salary_max,0),salary_min))/2.0 from stg_job where is_data_job=1 and is_duplicate=0 and currency='USD' and salary_period in('annual','yearly') and salary_min>=10000 and salary_min<=1000000")
    allsal=q("select count(*) from stg_job where is_data_job=1 and is_duplicate=0 and salary_min>0")[0][0]
    bad=q("select count(*) from stg_job where is_data_job=1 and is_duplicate=0 and currency='USD' and salary_period in('annual','yearly') and salary_min>0 and (salary_min<10000 or salary_min>1000000)")[0][0]
    sk={r[0]:r[1] for r in q("select skill_id,skill from dim_skill")};tech={r[0] for r in q("select skill from mart_skill_gap where is_technical=1")}
    jk={}
    for k,s in q("select job_key,skill_id from fact_job_skill"):jk.setdefault(k,[]).append(sk[s])
    br,bs,bk={},{},{}
    for k,rf,sn,mid in rows:
        br.setdefault(rf,[]).append(mid);bs.setdefault(sn or 'not stated',[]).append(mid)
        for s in jk.get(k,[]):
            if s in tech:bk.setdefault(s,[]).append(mid)
    supp=[0]
    def tb(d,order):
        out=[]
        for k,v in sorted(d.items(),key=order):
            if len(v)<MINN:supp[0]+=1;continue
            m,a,b=_stat(v);out.append((E(k),len(v),f'{m:,.0f}',f'{a:,.0f} to {b:,.0f}'))
        return tbl(['Group','Postings (n)','Median USD/yr','Middle 50%'],out) if out else '<i>No group reaches the minimum sample.</i>'
    t1=tb(br,lambda kv:-len(kv[1]));t2=tb(bs,lambda kv:-len(kv[1]));t3=tb(bk,lambda kv:-statistics.median(kv[1]))
    return f"""<div class="box"><h3>Salary analysis (annual USD only)</h3><p>{len(rows)} of {DJ:,} data postings have a usable annual USD salary (midpoint of the posted min and max; one value if only one is given). {allsal-len(rows)-bad} other postings state pay in another currency or period (hourly, monthly, EUR, GBP, CAD, INR) and are <b>not converted</b>: no exchange rate or hours-per-year assumption is applied. {bad} annual USD rows under 10,000 or over 1,000,000 were treated as data errors and left out. Only Himalayas and Jobicy expose salary, and only some postings publish it, so this describes remote postings that disclose pay, not the market. Skill medians are not adjusted for seniority or role, so they show what pay accompanies a skill, not what the skill earns. Groups with fewer than {MINN} postings are hidden ({supp[0]} thin groups suppressed).</p>
<div class="grid"><div><h4>By role family</h4>{t1}</div><div><h4>By seniority</h4>{t2}</div></div>
<h4>By skill (a posting counts under every skill it mentions)</h4>{t3}</div>"""
def trend_block(w,tbl,bars):
    q=lambda s,*a:w.execute(s,a).fetchall()
    cov=q("select source_name,min(substr(posted_at,1,10)),max(substr(posted_at,1,10)),count(*),sum(case when is_data_job=1 and is_duplicate=0 then 1 else 0 end) from stg_job where posted_at is not null group by 1 order by 2")
    covt=tbl(['Source','Earliest posting','Latest posting','Postings with a date','Data postings'],[(E(a),b,c,d,e) for a,b,c,d,e in cov])
    # weekly, Himalayas only (longest history, one mix of postings)
    wk=q("select strftime('%Y-%W',posted_at) wk,min(substr(posted_at,1,10)),count(*) from stg_job where source='himalayas' and is_data_job=1 and is_duplicate=0 and posted_at>='2026-10-26' group by 1 order by 1")
    wk=[x for x in wk]
    good=[x for x in wk if x[2]>=30]
    note=f"""<p class="note"><b>What the dates cover.</b> The longest history is Himalayas, from mid-October to 2 December 2026 (about 7 weeks), and only a handful of postings sit before November. The other sources start in late November or December. Feeds list current openings sorted by recency, so older weeks are thinner because postings expire or fall past the pages collected. That is why the trend is weekly (not monthly), uses Himalayas only, and shows <b>share of that week's postings</b> rather than counts. Weeks with fewer than 30 data postings are hidden. The newest week is partial (it ends on 2 December). With fewer than 4 usable weeks the reading is "too short to call": differences can come from which postings the feed happened to list, not from the market. Movement under 5 points counts as no clear change.</p>"""
    if len(good)<3:return f'<div class="box"><h3>Posting dates and weekly trend</h3>{covt}{note}<i>Fewer than 3 weeks with 30+ postings, so no trend is shown.</i></div>'
    wks=[g[0] for g in good];lab=[g[1] for g in good];ns=[g[2] for g in good]
    sk=q("select s.skill_id,s.skill from dim_skill s join mart_skill_gap m using(skill) where m.is_technical=1 order by m.jobs desc limit 12")
    rows=[];mv=[]
    for sid,s in sk:
        sh=[]
        for wkk,n in zip(wks,ns):
            c=q("select count(*) from stg_job j join fact_job_skill f using(job_key) where f.skill_id=? and j.source='himalayas' and j.is_data_job=1 and j.is_duplicate=0 and strftime('%Y-%W',j.posted_at)=?",sid,wkk)[0][0];sh.append(c/n)
        half=max(len(sh)//2,1);first=sum(sh[:half])/half;last=sum(sh[-half:])/half;d=last-first
        tag=('too short to call' if len(sh)<4 else ('rising' if d>=0.05 else 'falling' if d<=-0.05 else 'no clear change'))
        rows.append([E(s)]+[f'{100*x:.0f}%' for x in sh]+[f'{100*d:+.1f} pts',tag]);mv.append((s,d))
    head=['Skill']+[f'wk of {l}' for l in lab]+['Latest vs earliest week(s)','Reading']
    return f'<div class="box"><h3>Posting dates and weekly trend</h3>{covt}{note}<h4>Share of Himalayas data postings mentioning each skill, by week (n per week: {", ".join(str(n) for n in ns)})</h4>{tbl(head,rows)}</div>'
