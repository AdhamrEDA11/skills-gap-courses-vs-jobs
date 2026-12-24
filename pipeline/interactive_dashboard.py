"""Build a standalone interactive report for Pages from published aggregates.
The date key remains the warehouse day. Publication time uses Africa/Cairo.
Offsets 10..23 are internal positions in the moving 14-day window.
"""
from pathlib import Path
import json,csv,collections,re,math,html
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
import interactive_model
root=Path(__file__).resolve().parents[1]
hist=root/'data/history'
pub=root/'data/published'
out=root/'site/Dashboard'
published=json.loads((pub/'manifest.json').read_text())
manifest=json.loads((hist/'run_manifest.json').read_text())
latest=date.fromisoformat(published['run_date'])
stamp=datetime.fromisoformat(published['generated_at'].replace('Z','+00:00')).astimezone(ZoneInfo('Africa/Cairo'))
if latest.isoformat()!=manifest['run_date']:
 raise ValueError("Waiting for matching history and published data")
def day(i,pattern='%d %b'):
 return (latest-timedelta(days=23-i)).strftime(pattern)
def rows(n,all=False):
 path=(pub if n.startswith('mart_course_') else hist)/(n+'.csv')
 with path.open(encoding='utf-8-sig',newline='') as f:
  return [r for r in csv.DictReader(f) if all or r.get('run_date',latest.isoformat())==latest.isoformat()]
pages=[]
fam=sorted(rows('mart_family_summary'),key=lambda r:-int(r['jobs_unfiltered_feed']))
pr=collections.Counter()
for r in rows('mart_course_provider'):pr[r['source']]+=int(r['courses'])
skills=sorted([x for x in rows('mart_skill_gap') if x['is_soft_skill']=='0' and int(x['jobs'])>=30],key=lambda x:-int(x['jobs']))
css="""
*{box-sizing:border-box}@media screen and (max-width:1599px){body{zoom:calc(100vw / 1600px)}}body{margin:0;background:#dbe5f2;color:#102440;font:17px Inter,Arial,sans-serif;font-variant-numeric:tabular-nums}section{width:1600px;height:900px;position:relative;overflow:hidden;margin:0 auto 20px;background:#f5f8fc}header{background:white;height:82px;display:flex;align-items:center;padding:0 52px;border-bottom:1px solid #d7e1ef;gap:18px}strong{font:bold 32px 'DM Sans',Arial;letter-spacing:-1.6px;color:#0056df;margin-right:21px}a{display:flex;align-items:center;justify-content:center;text-decoration:none;min-width:65px;height:82px;padding:4px 7px 0;color:#41516a;font-size:16px;font-weight:600;border-bottom:4px solid transparent}a.on{color:#0056df;border-color:#0056df}a:hover{color:#0056df}time{margin-left:auto;font-size:15px;font-weight:600;color:#304961;padding:11px 16px;border-radius:8px;background:#eff5ff}main{padding:0 52px}.title{height:110px;display:flex;align-items:center;gap:24px}.pg{color:#0056df;font-weight:750;font-size:21px;border-right:2px solid #cad8eb;padding-right:23px}h1,h2,p{margin:0}h1{font:700 40px 'DM Sans',Arial;letter-spacing:-1.6px}h2{font:700 25px 'DM Sans',Arial;letter-spacing:-.7px}.strip{display:grid;grid-template-columns:repeat(3,1fr);height:161px;border:1px solid #d6e1ef;border-radius:19px;background:#fff;overflow:hidden}.k{padding:20px 28px;position:relative;border-right:1px solid #d6e1ef;font-weight:600}.k:first-child{background:radial-gradient(circle at 98% 150%,transparent 34%,#ffffff19 34.2%,transparent 34.6%,transparent 40%,#ffffff19 40.2%,transparent 40.6%,transparent 46%,#ffffff19 46.2%,transparent 46.6%),linear-gradient(110deg,#004cd3,#0966ed);color:white}.k:last-child{border:0}.num{font:700 52px/1.18 'DM Sans',Arial;letter-spacing:-2px;margin:5px 0 7px}.k svg{position:absolute;right:28px;top:28px}.ref{font-size:14px;font-weight:450;letter-spacing:-.14px;color:#526680;line-height:1.35}.ref b{color:#0056cf;font-weight:700}.k:first-child .ref,.k:first-child .ref b,.dark .ref,.dark .ref b{color:#e4efff}.pair{display:grid;gap:22px;height:460px;margin-top:22px}.box{position:relative;background:white;border-radius:19px;border:1px solid #d6e1ef;padding:24px 28px;min-width:0}.box>.ref{position:absolute;left:28px;right:28px;bottom:17px;padding-top:12px;border-top:1px solid #dfe6f0}.dark{background:#062858;color:white;border-color:#062858}.dark>.ref{border-color:#37557c}.body{height:332px;display:flex;flex-direction:column;justify-content:space-evenly;margin-top:6px}.row{display:grid;align-items:center;gap:14px;font-size:16px}.rail{height:14px;background:#eef3fb;border-radius:5px;overflow:hidden}.rail i{height:100%;display:block;border-radius:5px}.val{text-align:right;font-weight:700}.muted{color:#566d88}.small{font-size:14px}.tag{color:#0048b9;background:#e9f2ff;border-radius:6px;padding:6px 11px;font-size:14px;font-weight:650}.dark .muted{color:#c1d6f5}.dark .rail{background:#244674}.line{display:flex;align-items:center;justify-content:space-between;gap:15px}.dot{display:inline-block;width:12px;height:12px;border-radius:4px;margin-right:8px}.giant{font:700 58px/1 'DM Sans',Arial;letter-spacing:-2px}.sub{font-size:16px;line-height:1.55}.pill{font-size:14px;letter-spacing:1px;text-transform:uppercase;font-weight:700;color:#537195}.divider{border-top:1px solid #dce5f0}.dark .divider{border-color:#37557c}footer{position:absolute;bottom:0;left:52px;right:52px;height:64px;display:flex;align-items:center;justify-content:space-between;color:#536680;font-size:14px}footer b{font-size:13px;letter-spacing:1.2px;color:#33547c}.model{position:relative;height:640px}.node{position:absolute;border-radius:12px;border:1px solid #adc2dd;overflow:hidden;background:white;box-shadow:0 4px 10px #113b6510}.node h3{background:#0056df;margin:0;color:white;padding:13px 17px;font-size:18px}.node div{padding:5px 16px;font-size:16px;display:flex;gap:15px}.node em{font-style:normal;color:#557396;font-size:13px;width:22px}.node div:first-of-type{margin-top:6px}.node div:last-child{margin-bottom:8px}.matrix{display:grid;grid-template-columns:1fr 1fr;gap:22px}.matrix .box{height:635px}.mrow{height:38px;display:flex;align-items:center;gap:6px;border-bottom:1px solid #e6edf6;font-size:15px}.mrow b{width:241px;font-weight:600}.mrow .tag{font-size:13px;padding:4px 8px}.model .ref{position:absolute;bottom:0;left:0}.blue{color:#0056df}svg text{font-family:Inter,Arial,sans-serif}
"""
blue='#0056df';teal='#05857c';mint='#6ae8cd';amber='#ffbe55';navy='#062858'
def svg(w,h,s):return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{s}</svg>'
logo=svg(40,40,'<rect width="40" height="40" rx="11" fill="#0056df"/><path fill="white" d="M8 26l8-8v13H8zm10-7 7-7v19h-7z"/><path fill="#79f5d5" d="M27 11l6-6v26h-6z"/>')
def bar(label,v,top,color=blue,w=210,value='',vw=75):
 return f'<div class="row" style="grid-template-columns:{w}px 1fr {vw}px"><span>{label}</span><div class="rail"><i style="background:{color};width:{100*v/top}%"></i></div><span class="val">{value or format(v,",")}</span></div>'
def line(a,b):return f'<div class="line"><span>{a}</span><b>{b}</b></div>'
def ring(v,total,label,color,size=212):
 r=size/2-13;c=2*math.pi*r
 return svg(size,size,f'<g transform="translate({size/2} {size/2})"><circle r="{r}" fill="none" stroke="currentColor" stroke-opacity=".13" stroke-width="21"/><circle r="{r}" fill="none" stroke="{color}" stroke-width="21" stroke-dasharray="{c*v/total} {c}" transform="rotate(-90)"/><text fill="currentColor" text-anchor="middle" y="6" font-weight="700" font-size="36">{100*v/total:.1f}%</text><text y="33" fill="currentColor" text-anchor="middle" font-size="14">{label}</text></g>')
def dot(c):return f'<i class="dot" style="background:{c}"></i>'
nav=['Overview','Role families','Skills & pay','Course supply','Skill gaps','Paths','Trends','Geography','Model']
css+="""
body{background:#dde6f2}section{background:#eff4fa;margin:auto;display:none}section:target,body:not(:has(:target)) section:first-child{display:block}
header{height:66px;padding:0 33px;gap:16px}header strong{font-size:29px;margin-right:15px}header a{height:66px;font-size:16px;padding:3px 10px 0}
header svg{height:34px;width:34px}time{font-size:14px}
main{padding:0 32px}.head{background:linear-gradient(97deg,#052759,#0743ad 72%,#005de7);height:112px;display:flex;align-items:center;padding:0 35px;gap:24px;color:white;position:relative;overflow:hidden}
.head h1{font-size:34px;letter-spacing:-1px;position:relative}.head p{font-size:17px;font-weight:450;margin-top:5px;color:#e0edff;position:relative}.head p b{color:#85f6df}
.head svg{position:absolute;right:0;top:0}.head .id{font:700 25px 'DM Sans';color:#9df7ea;border:1px solid #ffffff4d;border-radius:14px;padding:13px}
.strip{height:117px;margin:14px 0;grid-template-columns:repeat(4,1fr);border-radius:14px}.k,.k:first-child{background:white;color:#162841;font-size:16px;line-height:1.2;padding:13px 18px}.k svg{height:43px;width:43px;top:20px;right:18px}.num{font:700 38px/1.22 'DM Sans',Arial;letter-spacing:-1.2px;margin:4px 0 4px}.k:first-child .num{color:#0056df}.ref,.k:first-child .ref{color:#4c627d;font-size:12px;line-height:1.25;font-weight:450;letter-spacing:-.24px}.ref b,.k:first-child .ref b{color:#085abf;font-size:12px}.box{padding:13px 19px;border-radius:14px;overflow:hidden}.box>.ref{left:19px;right:19px;bottom:10px;padding-top:7px}.dark>.ref,.dark>.ref b{color:#e0ecff}
h2{font:700 20px 'DM Sans',Arial;letter-spacing:-.45px}.grid{display:grid;gap:14px;margin-bottom:14px}.grid .body{height:calc(100% - 56px);margin:0;justify-content:space-evenly}.line,.row{font-size:14px;gap:8px}.rail{height:10px}.val{font-size:14px}.small{font-size:13px}.giant{font-size:41px;letter-spacing:-1.3px}.badge{font-size:13px;font-weight:650;color:#0056d4;background:#eaf3ff;padding:4px 8px;border-radius:6px;float:right}.dark .badge{background:#244674;color:#8df2e4}
footer{height:38px;left:34px;right:34px;font-size:13px}footer b{font-size:12px}.tiles{display:flex;gap:4px;margin:8px 0}.tiles i{height:15px;flex:1;border-radius:3px}.dark .ref b{color:#a6d4ff}.cell{padding:6px 2px;text-align:center;border-radius:5px;font-weight:600;font-size:14px}
.body .line svg{width:147px;height:147px;flex-shrink:0}.body svg{align-self:center}.row:hover,.line:hover{background:#6493f415}.dark .row:hover,.dark .line:hover{background:#ffffff14}
@media screen and (max-width:1599px){body{zoom:calc(100vw / 1600px)}}@media print{section{display:block!important;break-after:page;margin:0}@page{size:1600px 900px;margin:0}}
"""
def header(i):return f'<section id="p{i}"><header>{logo}<strong>Skills Gap</strong>'+''.join(f'<a class="{("on" if i==j else "")}" href="#p{j}">{n}</a>' for j,n in enumerate(nav,1))+'<time></time></header>'
def grid(h,widths,*boxes):
 return f'<div class="grid" style="height:{h}px;grid-template-columns:{widths}">'+''.join(boxes)+'</div>'
def bars(a,w=131,c=blue,fmt=lambda v:f'{v:,}',vw=58,top=0):
 return ''.join(bar(str(n),v,top or max(v for _,v in a),c if j==0 else ('#7daef8' if c==blue else '#48b7ad' if c==teal else c),w,fmt(v),vw) for j,(n,v) in enumerate(a))
def stack(a,colors=None):
 colors=colors or [blue,'#16b8a6','#839fcc','#ffb54c','#835bd8','#ec8877']
 return '<div style="display:flex;height:24px;gap:3px;border-radius:5px;overflow:hidden">'+''.join(f'<div style="flex:{v};background:{c}"></div>' for (n,v),c in zip(a,colors))+'</div>'+''.join(line(dot(c)+n,f'{v:,}　 {v/sum(x[1] for x in a):.1%}')for (n,v),c in zip(a,colors))
def don(a,name,colors=[blue,'#d5e5fd']):
 v=a[0][1];n=sum(r[1] for r in a)
 return '<div class="line">'+ring(v,n,name,colors[0],158)+'<div style="flex:1;padding-left:14px">'+('<div style="height:20px"></div>'.join(line(dot(c)+k,f'{v:,}') for (k,v),c in zip(a,colors)))+'</div></div>'
def txt(x,y,s,size=13,c='#4a607c',anc='middle',wt=550):
 return f'<text x="{x}" y="{y}" text-anchor="{anc}" font-weight="{wt}" fill="{c}" font-size="{size}">{html.escape(str(s))}</text>'
def trend(a,w,h,c=blue,fmt=lambda n:f'{n:,}',labels=4):
 lo=min(a.values());hi=max(a.values());step=(w-118)/(len(a)-1)
 xx=lambda i:62+i*step
 yy=lambda v:26+(hi-v)/(hi-lo or 1)*(h-66)
 z=''
 for value in [hi,(hi+lo)/2,lo]:
  y=yy(value);z+=f'<path d="M55 {y}H{w-20}" stroke="#dfe8f3" stroke-dasharray="5 4"/>'+txt(49,y+5,fmt(round(value,2)) if isinstance(lo,float) else fmt(round(value)),12,anc='end')
 d='M'+' L'.join(f'{xx(i)} {yy(v)}' for i,v in enumerate(a.values()))
 z+=f'<path d="{d} V{h-31} H62Z" fill="{c}" opacity=".09"/><path d="{d}" stroke="{c}" fill="none" stroke-width="3.2"/>'
 for i,(n,v) in enumerate(a.items()):
  x=xx(i);y=yy(v)
  z+=f'<circle cx="{x}" cy="{y}" r="4" fill="white" stroke="{c}" stroke-width="2.4"><title>{day(n)} · {fmt(v)}</title></circle>'
  if i%max(1,round(len(a)/labels))==0 or i==len(a)-1:z+=txt(x,h-8,day(n,"%d"))
  if i==len(a)-1:z+=txt(x,y-11,fmt(v),14,c,wt=750)
 return svg(w,h,z)
def label(n):return {'greenhouse':'Greenhouse','remoteok':'Remote OK','ms_learn':'Microsoft Learn','mit_ocw':'MIT Learn','mitx_online':'MITx Online','freecodecamp':'freeCodeCamp'}.get(n,n.title())
G='mart_skill_gap';F='mart_family_summary';C='mart_country_summary';P='fact_family_path';D='skill_daily';A='mart_course_provider';J='mart_job_mix';B='gate_results'
names=[x['role_family'] for x in fam if not x['role_family'].startswith('Other')]
def short(n):return n.split(' &')[0].replace('Hardware, Research','Engineering').replace('Software Development','Software').replace('Customer Support','Support')
def paytable(n):
 t=(root/'site/p3.html').read_text().split(n+'</h4>')[1].split('</table>')[0]
 return [re.findall('<td>(.*?)</td>',r) for r in t.split('<tr>')[2:]]
money=lambda x:'$'+format(x,',')
def paychart():
 a=''
 for n,count,m,r in paytable('By role family')[:6]:
  l,h=[int(q.replace(',','')) for q in r.split(' to ')]; v=int(m.replace(',',''))
  a+=f'<div class="row" style="grid-template-columns:98px 53px 1fr 74px"><span>{short(html.unescape(n))}</span><span class="small muted">n={count}</span><div style="height:3px;background:#eaf1f8;position:relative"><i style="position:absolute;left:{(l-50000)/1600}%;width:{(h-l)/1600}%;background:#62cbbb;height:10px;top:-4px;border-radius:5px"></i><i style="position:absolute;width:3px;left:{(v-50000)/1600}%;height:18px;top:-8px;background:#07504b"></i></div><b class="val">${m}</b></div>'
def scatter():
 w=590;h=181;z=''
 for a in range(0,21,5):
  x=45+a*24;y=152-a*6.5
  z+=f'<path d="M{x} 12V152M45 {y}H553" stroke="#dfe7f3"/>'+txt(x,170,str(a)+'%',11)+txt(35,y+4,str(a)+'%',11,anc='end')
 z+='<path d="M45 152L549 15.5" stroke="#7893b1" stroke-dasharray="5 5"/>'
 for r in skills:
  x=float(r['supply_share'])*2400+45;y=152-float(r['demand_share'])*650
  z+=f'<circle cx="{x}" cy="{y}" r="4" fill="{blue if y<152-(x-45)*6.5/24 else teal}" fill-opacity=".57"><title>{r["skill"]}</title></circle>'
  if r['skill'] in ['Recruiting','Azure','Data Science','SQL']:z+=txt(x+9 if x<500 else x-9,y+2,r['skill'],12,navy,'start' if x<500 else 'end',650)
 return svg(w,h,z)

css+='\n\n.frame{width:100%}.frame:has(.n:hover) .n{cursor:pointer}.frame{width:966px;margin:auto}#big{position:absolute;opacity:0}#big+label{position:absolute;top:90px;left:32px;z-index:4;padding:12px 20px;border-radius:9px;background:#0056df;color:white;font-weight:bold;cursor:pointer}#big+label:before{content:"＋ Zoom in"}#big:checked+label:before{content:"− Fit model"}#big:checked~div .frame{width:2300px}@media print{.frame{min-width:0;width:965px;margin:auto}}\n'
model=header(9)+ '<input type="checkbox" id="big"><label for="big"></label><div style="height:834px;overflow:auto;background:#f2f4f7"><div class="frame">'+interactive_model.render(day(23,'%d %b %Y')).replace('svg:has(','.frame svg:has(')+'</div></div></section>'
ds=range(10,24);show=range(17,24)
def group(file):
 z={i:[]for i in ds}
 for r in rows(file,True):
  d=23-(latest-date.fromisoformat(r['run_date'])).days
  if d in z:z[d].append(r)
 return z
S=group(G);R=group(F);L=group(P);U=group('mart_source_family');W=group(C);H=group('run_daily')
J={i:int(S[i][0]['denominator_jobs'])for i in ds};Q={i:int(S[i][0]['denominator_courses']) for i in ds}
Y={i:{r['source']:int(r['records_clean'])for r in H[i] if r['kind']=='course'}for i in ds}
assert all(sum(Y[i].values())==Q[i]for i in ds)
assert all(S[i] and W[i] and R[i] and U[i] and L[i] for i in ds)
cont={r['country_iso2']:r['continent'] for r in rows('mart_country_reach',True)}
roles=[x for x in ['Data & AI']+[n for n in names if n!='Data & AI'] if all(any(row['role_family']==x for row in L[i]) and any(row['role_family']==x for row in R[i]) for i in ds)]
terms=list(dict.fromkeys([r['skill']for r in skills[:12]]+['Azure','Data Science','Power BI','Excel','Tableau','Java','Docker','Kubernetes']))
terms=[n for n in terms if all(any(x['skill']==n for x in S[i]) for i in ds)]
regions=['Worldwide','North America','Europe','Asia','South America','Africa','Oceania']
providers=['All catalogs']+list(pr)
filters={'d':list(show)[::-1],'c':[1,7],'r':roles,'t':terms,'g':regions,'y':providers}
def key(k,v):return k+str(filters[k].index(v))
def name(k,v):
 if k=='d':return day(v,'%d %b %Y')
 if k=='c':return 'Previous day' if v==1 else 'Previous week'
 if k=='y' and v in pr:return label(v)
 return short(v) if k=='r' and v!='Data & AI' else v
css+="""
body{width:1600px;margin:auto;position:relative}body:not(:has(section:target)) #p1{display:block}
input[type=radio],.opt{display:none}label{cursor:pointer}form{margin:0}.tools{position:absolute;z-index:10;right:28px;top:12px;display:flex;gap:8px}
.menu{position:relative;min-width:145px;padding:11px 15px;font-weight:600;background:#edf4ff;color:#134886;border-radius:8px;font-size:15px}
.menu:after{content:'⌄';margin-left:15px;float:right}.menu div{position:absolute;right:0;top:100%;display:none;min-width:100%;padding:7px;border:1px solid #d3e0ee;color:#173356;background:white;border-radius:10px;box-shadow:0 9px 22px #142d5930;max-height:465px;overflow:auto}
.menu:hover div,.menu:focus-within div{display:block}.menu label{display:block;white-space:nowrap;padding:9px;border-radius:6px}.menu label:hover{background:#eaf4ff;color:#0056df}
button{border:1px solid #d3dfef;border-radius:8px;background:white;color:#0056df;font:bold 20px Arial;width:40px;cursor:pointer}
header{gap:10px}header a{padding:0 8px}header strong{margin-right:8px}
.head{overflow:visible;z-index:3}.head>svg{overflow:hidden}.head .menu{margin-left:auto;background:white;min-width:204px;font-size:17px}.head p{font-size:18px;word-spacing:1px}.head p b{font-size:20px}
.k .spark{width:102px;height:38px;right:21px;top:34px}.k .num{font-size:37px;margin:1px 0 4px}.delta{display:inline-block;font-weight:700;border-radius:6px;padding:4px 8px;color:#036c5a;background:#d9f8ef;font-size:15px}.down{background:#ffebe5;color:#af4024}.flat{background:#edf2fa;color:#536580}.base{font-size:14px;margin-left:10px;color:#586b83;font-weight:500}
.grid .body{height:calc(100% - 34px);margin-top:6px}.box h2{font-size:20px;line-height:27px}.box .delta,.badge{float:right;font-size:13px;line-height:18px}.dark .delta{background:#234773;color:#a8ffed}.dark .down{color:#ffc8ad}
.row,.line,.val{font-size:15px}.box{padding:16px 19px}.row>span:first-child,.clip{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rail{height:11px}.body .line svg{width:157px;height:157px}.row:hover,.menu label:hover{background:#4986f31c}label.row:hover span:first-child{text-decoration:underline}
.world use:hover{fill:#ffb349;cursor:crosshair}.world{width:100%;height:182px}.dark .rail{background:#284b77}.body>svg:not(.world){max-width:100%}.grid{grid-template-rows:100%}
footer{font-size:14px}.step{font-size:14px}.step b{font-size:14px}a.step{border:0;height:auto;color:inherit;padding:2px;display:grid;justify-content:normal}.step:hover{color:#0056df}
#p9 time{display:none}body:has(#p9:target) .tools{display:none}
@media print{.tools{display:none}section{break-after:page}}
"""
inputs=''
for k,vals in filters.items():
 for j,v in enumerate(vals):
  id=key(k,v)
  inputs+=f'<input type="radio" name="{k}" id="{id}" {"checked" if not j else ""}>'
  css+=f'#{id}:checked~section .{id},#{id}:checked~.tools .{id}'+'{display:contents}'+f'#{id}:checked~section label[for="{id}"],#{id}:checked~.tools label[for="{id}"]'+'{color:#0056df;background:#e6f1ff}'
def switch(k,f):return ''.join(f'<span class="opt {key(k,v)}">{f(v)}</span>'for v in filters[k])
def menu(k):
 return '<div tabindex="0" class="menu">'+switch(k,lambda v:name(k,v))+'<div>'+''.join(f'<label for="{key(k,v)}">{name(k,v)}</label>'for v in filters[k])+'</div></div>'
def fmt(v,u=''):
 if u=='%':return f'{v*100:.2f}%'
 if u=='×':return f'{v:.2f}×'
 return f'{v:,}'
def delta(a,b,u='',tiny=False):
 diff=a-b
 t='▲' if diff>0 else '▼' if diff<0 else '●'
 n=fmt(abs(diff),u) if not b or u=='×' else f'{abs(diff)*100:.2f} pp' if u=='%' else f'{abs(diff/b)*100:.2f}%'
 if diff and n in ('0.00%','0.00 pp','0.00×'):n='&lt;0.01'+n[4:]
 if not diff:n='0' if u!='%' else '0 pp'
 if not b and diff and not u:n+=' net'
 return f'<span class="delta {"down" if diff<0 else "flat" if not diff else ""}" title="{fmt(b,u)} → {fmt(a,u)}">{t} {n}</span>'
def value(f,u=''):return fmt(f(d),u)
def dg(f,u=''):return switch('c',lambda c:delta(f(d),f(d-c),u))
def card(n,f,u=''):
 vals=[f(i) for i in range(d-7,d+1)];lo=min(vals);hi=max(vals);a=vals[-1]
 pts=' '.join(f'{j*14},{30-(v-lo)*25/(hi-lo) if hi!=lo else 17:.2f}'for j,v in enumerate(vals))
 color='#2774e8' if hi!=lo else '#86a4ce'
 sp=f'<svg class="spark" viewBox="-3 0 106 38"><title>{day(d-7)}–{day(d)} · '+ ' / '.join(fmt(x,u)for x in vals)+f'</title><polygon points="0,37 {pts} 98,37" fill="{color}" opacity=".09"/><polyline points="{pts}" stroke="{color}" fill="none" stroke-width="2.6"/><circle cx="98" cy="{pts.split()[-1].split(",")[1]}" r="3.5" fill="{color}"/></svg>'
 def sub(c):return delta(a,f(d-c),u)+f'<span class="base">vs {day(d-c)}　<b>{fmt(f(d-c),u)}</b></span>'
 return f'<div class="k">{n}{sp}<div class="num">{fmt(a,u)}</div>'+switch('c',sub)+'</div>'
def panel(t,v,b='',dark=False):
 if b and '<' not in b:b=f'<span class="badge">{b}</span>'
 return f'<div class="box {"dark" if dark else ""}"><h2>{b}{t}</h2><div class="body">{v}</div></div>'
def chart(a,w=450,h=175,c=blue,u=''):
 arr={i:a(i) for i in range(10,d+1)}
 if min(arr.values())==max(arr.values()):return svg(w,h,f'<path d="M25 83H{w-25}" stroke="{c}" stroke-width="3"/>'+txt(w/2,66,fmt(a(d),u),20,c)+txt(45,120,day(10))+txt(w-45,120,day(d)))
 return trend(arr,w,h,c,lambda v:fmt(v,u))
def rank(data,k='',c=blue,w=138,u='',limit=6):
 a=sorted(data.items(),key=lambda x:-x[1])[:limit];s=''
 for j,(n,v) in enumerate(a):
  title=name(k,n) if k else n
  row=bar(title,v,a[0][1] or 1,c if j==0 or c==mint else '#80adfa' if c==blue else '#48b7ad',w,fmt(v,u),79 if u else 62)
  if k and n in filters[k]:row=row.replace('<div class="row"',f'<label title="{n}" for="{key(k,n)}" class="row"')[:-6]+'</label>'
  s+=row
 return s
def view(ins,cards,top,bottom):
 return f'<p class="ins">{ins}</p><div class="strip">'+''.join(cards)+'</div>'+grid(277,'1.32fr 1.05fr 1fr',*top)+grid(247,'1fr 1fr 1fr',*bottom)
def insight(*a):return '　　 '.join(f'{n}　<b>{v}</b>'for n,v in a)
def total(a,k):return sum(int(x[k])for x in a)
def by(a,k,v):
 z=collections.Counter()
 for x in a:z[x[k]]+=int(x[v])
 return z
def page(i,q,k,func):
 global d
 art='<svg width="540" height="112" viewBox="0 0 540 112"><path d="M0 116 Q 155 112 280 52 T 550 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M4 116 Q 160 103 285 56 T 553 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M8 116 Q 165 94 290 60 T 556 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M12 116 Q 170 85 295 64 T 559 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M16 116 Q 175 76 300 68 T 562 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M20 116 Q 180 67 305 72 T 565 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M24 116 Q 185 58 310 76 T 568 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M28 116 Q 190 49 315 80 T 571 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M32 116 Q 195 40 320 84 T 574 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M36 116 Q 200 31 325 88 T 577 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M40 116 Q 205 22 330 92 T 580 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M44 116 Q 210 13 335 96 T 583 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M48 116 Q 215 4 340 100 T 586 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M52 116 Q 220 -5 345 104 T 589 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M56 116 Q 225 -14 350 108 T 592 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M60 116 Q 230 -23 355 112 T 595 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M64 116 Q 235 -32 360 116 T 598 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M68 116 Q 240 -41 365 120 T 601 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M72 116 Q 245 -50 370 124 T 604 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/><path d="M76 116 Q 250 -59 375 128 T 607 -18" fill="none" stroke="#84d5ff" stroke-opacity=".38" stroke-width="1.5"/></svg>'
 a=header(i).split('<time>')[0]+'</header>'+f'<div class="head">{art}<div class="id">{i:02}</div><h1>{q}</h1>'+(menu(k) if k else '')+'</div><main>'
 for d in show:
  a+=f'<span class="opt {key("d",d)}">'+(switch(k,func) if k else func())+'</span>'
 a+='</main><footer><span>Published '+stamp.strftime('%d %b %Y %H:%M')+' Cairo　 ·　 '+switch('d',lambda v:switch('c',lambda c:f'{day(v)} vs {day(v-c)}'))+'</span><div class="days">'+''.join(f'<label for="{key("d",v)}">{day(v)}</label>'for v in show)+'</div><b>SKILLS GAP　 /　 POWER BI　 •　 0'+str(i)+' OF 08</b></footer></section>'
 pages.append(a)
css+='.ins{position:absolute;top:133px;left:120px;color:#eaf4ff;z-index:4;font-size:17px;pointer-events:none}.ins b{color:#8ff6de;font-size:19px}.head h1{margin-top:-27px}.head .id{width:62px;text-align:center}'
mp=(root/"site/p8.html").read_text().split('<svg viewBox="0 0 972 383"')[1].split('</svg>')[0]
shapes=re.findall('<path d="([^"]+)" fill="[^"]+"><title>(.*?):',mp)
assert len(shapes)>150
alt=dict(zip(['Dominican Rep.','Turks and Caicos Is.','Dem. Rep. Congo','St. Vin. and Gren.','British Virgin Is.','United States of America','Cayman Is.','Antigua and Barb.','St. Kitts and Nevis','Bosnia and Herz.'],['Dominican Republic','Turks and Caicos Islands','Congo (Democratic Republic)','Saint Vincent and the Grenadines','British Virgin Islands','United States','Cayman Islands','Antigua and Barbuda','Saint Kitts and Nevis','Bosnia and Herzegovina']))
shapes=[(a,alt.get(n,n)) for a,v in shapes for n in [html.unescape(v)]]

defs='<svg style="position:absolute;width:0;height:0"><defs>'+''.join(f'<path id="co{j}" d="{a}"/>'for j,(a,n)in enumerate(shapes))+'</defs></svg>'
colors=['#e4e8ee','#d6e6f5','#a9c9e8','#6fa3d6','#2f78b9','#12355b']
def world(g):
 z='<svg class="world" viewBox="0 0 972 383" stroke="#fff" stroke-width=".45">'
 vals=by(geo(d,g),'country','jobs')
 for j,(a,n) in enumerate(shapes):
  v=vals[n];co=colors[sum(v>=i for i in [1,10,50,200,1000])]
  z+=f'<use href="#co{j}" fill="{co}"><title>{html.escape(n)} · {v:,}</title></use>'
 return z+'</svg><div class="line small">'+''.join('<span>'+dot(c)+l+'</span>' for c,l in zip(colors,['0','1–9','10–49','50–199','200–999','1,000+']))+'</div>'
def geo(i,g):return [r for r in W[i] if g==regions[0] or cont[r['country_iso2']]==g]
def markets(g,overview=True):
 a=lambda i:geo(i,g);p=lambda i:total(a(i),'jobs');pct=lambda i:p(i)/J[i];nc=lambda i:len(a(i));direct=lambda i:total(a(i),'named_jobs');lookup=lambda i:total(a(i),'place_jobs')
 countries=by(a(d),'country','jobs');top=max(countries,key=countries.get)
 allreg={n:total(geo(d,n),'jobs')for n in regions[1:]}
 cards=[card('All postings',J.get),card('All course listings',Q.get)] if overview else [card('Named country',direct),card('Place lookup',lookup)]
 local='Placed jobs' if g==regions[0] else g+' jobs'
 top3=[panel('Job locations',world(g),dg(p)),panel('Leading countries',rank(countries,limit=7,w=174),str(nc(d))+' countries'),panel('Jobs by continent',rank(allreg,'g',mint,138),fmt(sum(allreg.values()))+' placed',True)]
 bot=[panel('All postings',chart(J.get),dg(J.get)) if g==regions[0] else panel(g+' jobs',chart(p),dg(p)),panel('All course listings',chart(Q.get,c=teal),dg(Q.get)),panel('Top skills worldwide',rank(jobs(d),'t',w=184),str(len(jobs(d)))+' ranked')] if overview else [panel('Placed jobs',chart(p),dg(p)),panel('Location method',don([('Named',direct(d)),('Lookup',lookup(d))],'named'),dg(direct)),panel('Countries with jobs',chart(nc,c=teal),dg(nc))]
 return view(insight((top,fmt(countries[top])),('Share in selection',fmt(countries[top]/p(d),'%')),('Countries',nc(d))),cards+[card(local,p),card('Share of all postings',pct,'%')],top3,bot)
def ranked(i):return [r for r in S[i] if r['is_soft_skill']=='0' and int(r['jobs'])>=30]
def jobs(i):return {r['skill']:int(r['jobs']) for r in ranked(i)}
def family(i,r):return next(x for x in R[i] if x['role_family']==r)
def role(r):
 v=lambda i,k='jobs_all_sources':int(family(i,r)[k])
 feed=lambda i:v(i,'jobs_unfiltered_feed');pay=lambda i:v(i,'usd_salary_jobs');share=lambda i:feed(i)/total(R[i],'jobs_unfiltered_feed')
 a=[x for x in U[d] if x['role_family']==r];z=by(a,'source_kind','jobs');s={label(n):v for n,v in by(a,'source','jobs').items()}
 return view(insight(('All sources',fmt(v(d))),('Salary coverage',fmt(pay(d)/v(d),'%')),('Sources',len(s))),[card('Unfiltered jobs',feed),card('Share of feed',share,'%'),card('All postings in role',v),card('USD salary postings',pay)],[panel('Unfiltered jobs by role',rank({n:int(family(d,n)['jobs_unfiltered_feed']) for n in roles},'r',limit=8),dg(feed)),panel('Selected role by source',rank(s,w=139,limit=8),str(len(s))+' sources'),panel('Source mix',don([('Employers',z['company_board']),('Boards',v(d)-z['company_board'])],'employers',[mint,'#446188']),dg(v),True)],[panel('Unfiltered jobs',chart(feed),dg(feed)),panel('All sources',chart(v,c=teal),dg(v)),panel('With annual USD pay',chart(pay),dg(pay))])
def skill(t,gap=False):
 global skills
 skills=sorted(ranked(d),key=lambda r:-int(r['jobs']))
 z={i:next(x for x in S[i] if x['skill']==t)for i in ds}
 j=lambda i:int(z[i]['jobs']);q=lambda i:int(z[i]['courses']);a=lambda i:j(i)/J[i];b=lambda i:q(i)/Q[i];ratio=lambda i:float(z[i]['gap_index'])
 pay=lambda i:total(R[i],'usd_salary_jobs')
 if gap:
  g={x['skill']:float(x['gap_index'])for x in skills};un={x['skill']:int(x['jobs'])for x in skills if not int(x['courses'])}
  top=[panel('Job share ↑   /   course share →',scatter().replace('</svg>',f'<circle cx="{45+b(d)*2400}" cy="{152-a(d)*650}" r="7" fill="#ffb341" fill-opacity=".55" stroke="#bd5c00" stroke-width="2"><title>{t} · Jobs {fmt(a(d),"%")} / Courses {fmt(b(d),"%")}</title></circle></svg>'),str(len(g))+' ranked'),panel('Largest gaps',rank(g,'t',w=170,u='×'),str(sum(x>15 for x in g.values()))+' above 15×'),panel('No matching courses',rank(un,'t',mint,174),str(len(un))+' skills',True)]
  bot=[panel('Job mentions',chart(j),dg(j)),panel('Course mentions',chart(q,c=teal),dg(q)),panel('Gap index',chart(ratio,u='×'),dg(ratio,'×'))]
  cards=[card('Job share',a,'%'),card('Course share',b,'%'),card('Gap index',ratio,'×'),card('Matching courses',q)]
  ins=insight((t,fmt(j(d))+' jobs'),('Course matches',fmt(q(d))),('Spread',f'{(a(d)-b(d))*100:+.2f} pp'))
 else:
  top=[panel('Most cited skills',rank(jobs(d),'t',w=190,limit=8),str(len(skills))+' ranked'),panel('Job mentions',chart(j,400),dg(j)),panel('Share of postings',don([('Mention',j(d)),('Other',J[d]-j(d))],'of jobs',[mint,'#446188']),dg(a,'%'),True)]
  bot=[panel('Annual USD by role',paychart(),day(23)+' only') if d==23 else panel('USD salary postings by role',rank({short(n):int(family(d,n)['usd_salary_jobs'])for n in roles}),dg(pay)),panel('All USD salary postings',chart(pay,c=teal),dg(pay)),panel('Course mentions',chart(q),dg(q))]
  cards=[card('Job mentions',j),card('Job share',a,'%'),card('Course mentions',q),card('All USD salary postings',pay)]
  ins=insight((t,fmt(a(d),'%')),('All jobs',fmt(J[d])),('Salary coverage',fmt(pay(d)/J[d],'%')))
 return view(ins,cards,top,bot)
def catalog(y):
 f=lambda i:Q[i] if y==providers[0] else Y[i][y];sh=lambda i:f(i)/Q[i]
 raw=lambda i:sum(int(r['records_raw'])for r in H[i]if r['kind']=='course' and (y==providers[0]or r['source']==y))
 api=lambda i:sum(int(r['requests'])for r in H[i]if r['kind']=='course' and (y==providers[0]or r['source']==y))
 z=[r for r in rows(A) if y==providers[0] or r['source']==y];fr=sum(round(float(r['free_share'])*int(r['courses'])) for r in z);paid=sum(int(r['courses'])for r in z)-fr
 a=[r for r in rows('mart_course_level')if y==providers[0] or r['source']==y]
 h=[r for r in rows('mart_course_hours')if y==providers[0] or r['source']==y]
 return view(insight((name('y',y),fmt(f(d))),('Net listings',switch('c',lambda c:f'{f(d)-f(d-c):+,}')),('All jobs per course',fmt(J[d]/Q[d],'×'))),[card('Selected listings',f),card('Catalog share',sh,'%'),card('Raw catalog records',raw),card('Selected API requests',api)],[panel('Catalog volume',rank(Y[d],'y',w=156),dg(Q.get)),panel('Selected listings',chart(f,408,c=teal),dg(f)),panel('Listing share',don([('Selected',f(d)),('Other',Q[d]-f(d))],'selected',[mint,'#446188']),dg(sh,'%'),True) if d!=23 else panel('Free vs. paid',don([('Listed free',fr),('Listed paid',paid)],'free',[mint,amber]),day(23)+' only',True)],[panel('All course listings',chart(Q.get),dg(Q.get)) if d!=23 else panel('Course level',stack(by(a,'level','courses').most_common()),day(23)+' only'),panel('Raw catalog records',chart(raw,c=teal),dg(raw)) if d!=23 else panel('Duration in hours',rank(by(h,'hours_bucket','courses'),c=teal,limit=8),day(23)+' only'),panel('Catalog requests',chart(api),dg(api))])
def safe_url(url):
 return html.escape(url) if url.startswith(('https://','http://')) else '#'
def pathview(r):
 path=lambda i,n=r:[x for x in L[i]if x['role_family']==n]
 cm=lambda i,n=r:max(int(x['covered_after'])for x in path(i,n))
 need=lambda i,n=r:int(path(i,n)[0]['required'])
 share=lambda i,n=r:cm(i,n)/need(i,n)
 cnt=lambda i:len(path(i));miss=lambda i:need(i)-cm(i)
 z='';gains={};last=0
 for x in path(d):
  num=int(x['covered_after']);gains['Step '+x['step']]=num-last;last=num
  title=html.escape(x['title']);sk=html.escape(x['new_skills'])
  z+=f'<a class="row step" href="{safe_url(x["source_url"])}" target="_blank" rel="noopener" title="{title} · {sk}" style="grid-template-columns:24px 1fr 60px 48px"><b class="blue">0{x["step"]}</b><span class="clip">{title}<br><span class="muted small">+ {sk}</span></span><div class="rail"><i style="width:{num/need(d):.1%};background:{blue}"></i></div><b class="val">{num}/{need(d)}</b></a>'
 return view(insight((short(r),fmt(int(family(d,r)['jobs_all_sources']))+' jobs'),('Covered',f'{cm(d)} / {need(d)}'),('Open',miss(d))),[card('Selected courses',cnt),card('Skills covered',cm),card('Coverage',share,'%'),card('Skills remaining',miss)],[panel('Course sequence ↗',z,dg(cnt)),panel('New skills per step',bars(list(gains.items()),85,teal),dg(cm)),panel('Priority skills',don([('Covered',cm(d)),('Open',miss(d))],'covered',[mint,'#446188']),dg(share,'%'),True)],[panel('Coverage by role',rank({n:share(d,n) for n in roles},'r',u='%',limit=7),'Top 7'),panel('Skills covered',chart(cm,c=teal),dg(cm)),panel('Courses in path',chart(cnt),dg(cnt))])

def gate():
 return ''.join(line(dot(c)+n,f'<span style="font-size:24px">{manifest["gates_"+k]:,}</span>') for n,k,c in [('Passed','passed',mint),('Failed','failed_blocking','#ff9179'),('Advisories','failed_advisory',amber),('Not applied','not_checked','#bdcfee')])
def health():
 api=lambda i:total(H[i],'requests');ok=lambda i:sum(all(y=='ok'for y in x['status'].split(','))for x in H[i]);raw=lambda i:total(H[i],'records_raw')
 a={label(x['source']):int(x['requests'])for x in H[d]};q=sum(int(x['requests'])for x in H[d] if x['kind']=='course')
 diffs={i:J[i]-J[i-1] for i in range(d-6,d+1)}
 z=''
 for j,(i,v) in enumerate(diffs.items()):
  h=abs(v)/max(abs(n)for n in diffs.values())*60;x=40+j*64
  z+=f'<rect x="{x-18}" y="{82-h if v>0 else 82}" width="36" height="{h}" rx="3" fill="{teal if v>0 else "#da7333"}"/>'+txt(x,74-h if v>0 else 98+h,f'{v:+}')+txt(x,176,day(i,"%d"))
 return view(insight(('Net jobs',switch('c',lambda c:f'{J[d]-J[d-c]:+,}')),('Net courses',switch('c',lambda c:f'{Q[d]-Q[d-c]:+,}')),('Sources OK',f'{ok(d)} / {len(H[d])}')),[card('Current jobs',J.get),card('Course listings',Q.get),card('API requests',api),card('Raw records',raw)],[panel('Postings',chart(J.get,535),dg(J.get)),panel('Course listings',chart(Q.get,408,c=teal),dg(Q.get)),panel('Quality checks',gate(),day(23)+' only',True) if d==23 else panel('API request mix',don([('Job feeds',api(d)-q),('Catalogs',q)],'job feeds',[mint,'#446188']),dg(api),True)],[panel('Daily change in jobs',svg(465,180,z),'7 days'),panel('Requests by source',rank(a,limit=7),str(len(a))+' sources'),panel('Raw records',chart(raw),dg(raw))])
page(1,'How broad is the market sample?','g',markets)
page(2,'Which roles lead hiring?','r',role)
page(3,'Which skills appear most often?','t',skill)
page(4,'What is available to learn?','y',catalog)
page(5,'Where do jobs and courses diverge?','t',lambda t:skill(t,True))
page(6,'How much does the learning path cover?','r',pathview)
page(7,'How is the daily refresh changing?','',health)
page(8,'Where are the postings?','g',lambda g:markets(g,False))
css+=""".days{font-weight:600;font-size:13px;letter-spacing:0}.days label{padding:7px 8px;background:white;border:1px solid #d9e6f5;margin:0 2px;border-radius:7px}.days label:hover{border-color:#0056df}.menu label{font-size:15px}.step{line-height:14px}.step span.small{font-size:12px}.step span.clip{display:block}.grid .body .line svg{width:153px;height:153px}"""
css+='.dark label.row{border-radius:5px;padding:3px 6px}.dark label.row:hover{color:#77f1d3}.days label{display:inline-block}.menu label:hover{text-decoration:underline}.menu:after{pointer-events:none}'
tools='<div class="tools">'+menu('d')+menu('c')+'<button type="reset" title="Reset all filters">↺</button></div>'
doc='<!doctype html><html lang="en"><meta charset="utf-8"><title>Skills Gap | Interactive</title><style>'+css+'</style><body><form>'+inputs+tools+defs+''.join(pages)+model+'</form></body></html>'


assert all(J[i]>0 and Q[i]>0 and total(R[i],"jobs_all_sources")==J[i] for i in ds)
assert J[23]==manifest["postings"] and Q[23]==manifest["courses"]
assert len(pages)==8 and doc.count("<section ")==9 and "FIG " not in doc
assert day(23,"%d %b %Y") in doc and "Published "+stamp.strftime("%d %b %Y %H:%M")+" Cairo" in doc
out.mkdir(parents=True,exist_ok=True)
(out/"Skills-Gap-Interactive.html").write_text(doc,encoding="utf-8")
print("Dashboard", latest, "published", stamp)
