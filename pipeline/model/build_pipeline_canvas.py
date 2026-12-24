import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Draws the pipeline as a node-and-connector canvas (SVG, then PNG at 1600 px wide).
Every node and edge below is a step of the real code: pipeline/ops/run.py notebooks 01 to 06, then the CI steps.
Usage: python pipeline/model/build_pipeline_canvas.py [outdir]"""
import sys
from pathlib import Path
import os
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else Path(os.environ.get('ASSET_OUT') or (ROOT/'docs'/'assets'))
W,H=1600,1310
INK="#17263c";MUTE="#5b6b82";LINE="#c9d4e5";BG="#f4f7fb"
COL=dict(job="#1f6fd1",course="#2e9e5b",collect="#c97a10",clean="#1f6fd1",skill="#7b4fc9",gate="#e8741a",mart="#12a38f",out="#0f2a4a",fail="#c0392b",ref="#7b8aa3")
o=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Arial, sans-serif">',
   '<defs>'+''.join(f'<marker id="a{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for k,c in COL.items())+'</defs>',
   f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
def esc(t):return t.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
def text(x,y,t,size=13,fill=INK,weight="normal",anchor="start"):
    o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{esc(t)}</text>')
def wrap(t,n):
    out=[];cur=''
    for w in t.split():
        if len(cur)+len(w)+1>n and cur: out.append(cur);cur=w
        else: cur=(cur+' '+w).strip()
    if cur: out.append(cur)
    return out
def card(x,y,w,h,key,title,sub,badge=None,n=24,tsize=16):
    c=COL[key]
    o.append(f'<rect x="{x+2}" y="{y+3}" width="{w}" height="{h}" rx="9" fill="#0f2a4a" opacity="0.08"/>')
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#fff" stroke="{c}" stroke-width="2"/>')
    o.append(f'<path d="M{x},{y+9} a9,9 0 0 1 9,-9 h6 v{h} h-6 a9,9 0 0 1 -9,-9 z" fill="{c}"/>')
    tx=x+24
    if badge:
        o.append(f'<circle cx="{x+27}" cy="{y+20}" r="12" fill="{c}"/>');text(x+27,y+25,badge,13,"#fff","bold","middle");tx=x+46
    text(tx,y+25,title,tsize,INK,"bold")
    for i,l in enumerate(wrap(sub,n)[:4]): text(x+24,y+46+i*16,l,12.5,MUTE)
def small(x,y,w,h,key,title,sub,n=26):
    c=COL[key]
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="#fff" stroke="{c}" stroke-width="1.8"/>')
    o.append(f'<rect x="{x}" y="{y}" width="7" height="{h}" rx="3" fill="{c}"/>')
    text(x+16,y+18,title,13.5,INK,"bold");text(x+16,y+34,sub,11.5,MUTE)
def pill(cx,cy,lines,key="ref",size=11.5):
    w=max(len(l) for l in lines)*size*0.58+14;h=len(lines)*14+8
    o.append(f'<rect x="{cx-w/2:.0f}" y="{cy-h/2:.0f}" width="{w:.0f}" height="{h}" rx="6" fill="#fff" stroke="{LINE}"/>')
    for i,l in enumerate(lines): text(cx,cy-h/2+15+i*14,l,size,INK,"normal","middle")
def edge(pts,key,label=None,lp=None,dash=False,sw=2.4):
    d='M'+' L'.join(f'{x},{y}' for x,y in pts)
    o.append(f'<path d="{d}" fill="none" stroke="{COL[key]}" stroke-width="{sw}"'+(' stroke-dasharray="7 5"' if dash else '')+f' marker-end="url(#a{key})" stroke-linejoin="round"/>')
    if label: pill(lp[0],lp[1],label)
text(30,34,"How the project runs, left to right",24,INK,"bold")
text(30,56,"Each node is one step of the real pipeline (pipeline/ops/run.py notebooks 01 to 06, then the CI steps). Arrows are labelled with what travels on them.",13,MUTE)
# sources
for (x,y,w,h,key,t) in [(30,80,230,442,'job','JOB FEEDS'),(30,540,230,242,'course','COURSE FEEDS')]:
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{COL[key]}" opacity="0.07"/>')
    text(x+14,y+22,t,13,COL[key],"bold")
jobs=[("Himalayas","himalayas.app"),("Arbeitnow","arbeitnow.com"),("Jobicy","jobicy.com"),("Remote OK","remoteok.com"),("Remotive","remotive.com"),("Greenhouse boards","employer career feeds"),("Lever boards","employer career feeds"),("Ashby boards","employer career feeds")]
courses=[("MIT Learn (OCW)","api.learn.mit.edu"),("MITx Online","api.mitxonline.mit.edu"),("Microsoft Learn","learn.microsoft.com"),("freeCodeCamp","open-source GitHub repo")]
CY=440
for i,(n,s) in enumerate(jobs):
    y=108+i*50; small(40,y,210,42,'job',n,s); edge([(250,y+21),(300,y+21),(300,CY),(360,CY)],'job',sw=1.6)
for i,(n,s) in enumerate(courses):
    y=580+i*50; small(40,y,210,42,'course',n,s); edge([(250,y+21),(300,y+21),(300,CY),(360,CY)],'course',sw=1.6)
pill(300,300,["job feeds:","JSON"]);pill(300,600,["course feeds:","JSON, one repo"])
# row A
CW=175;CH=110
def C(x,y,key,title,sub,badge=None): card(x,y,CW,CH,key,title,sub,badge,n=19,tsize=14.5)
C(360,CY-45,'collect','Collect','Daily pull. A failing source is logged and the run goes on.',"1")
edge([(535,CY),(630,CY)],'collect',["raw JSON,","URL, time"],(583,CY-38))
C(630,CY-45,'collect','Raw store','data/raw.db: one row per response, plus pull_log.')
edge([(805,CY),(900,CY)],'clean',["raw pages"],(852,CY-26))
C(900,CY-45,'clean','Clean and load','Common columns, role family, dedup, country, work mode.',"2")
edge([(1075,CY),(1170,CY)],'clean',["common","columns"],(1122,CY-30))
C(1170,CY-45,'clean','Staging tables','stg_job, stg_course, dim_*, job_country, pipeline_run.')
BY=900
edge([(1230,CY+65),(1230,830),(95,830),(95,BY)],'job',["stg_job: current postings"],(700,830))
edge([(1290,CY+65),(1290,858),(160,858),(160,BY)],'course',["stg_course: all courses"],(700,858))
pill(1260,700,["continues on","the next row"])
pill(48,858,["continued","from above"])
C(40,BY,'skill','Skill matching','One dictionary tags jobs and courses: the join of both sides.',"3")
small(30,1072,190,46,'ref','Skill dictionary','reference/skill_dictionary.csv')
edge([(120,1072),(120,BY+CH)],'ref',["alias","patterns"],(160,1030),sw=2)
edge([(215,BY+55),(310,BY+55)],'skill',["skill links,","dim_skill"],(262,BY+20))
C(310,BY,'gate','Quality gates','Each check writes a row to gate_results.',"4")
edge([(485,BY+55),(580,BY+55)],'gate',["gate_results","(all pass)"],(532,BY+20))
C(580,BY,'mart','Marts','SQL views, mart_* tables, coverage paths.',"5")
edge([(755,BY+55),(850,BY+55)],'mart',["mart_*","tables"],(802,BY+24))
C(850,BY,'mart','Exports','CSVs in data/exports and the skill_daily.csv history.')
edge([(1025,BY+55),(1120,BY+55)],'mart',["CSV","exports"],(1072,BY+24))
C(1120,BY,'mart','Model checks','Keys, references, country bridge, totals.',"5")
card(310,1072,CW,110,'fail','Run stops','Notebook 04 raises. No commit, no deploy: live site unchanged.',None,n=19,tsize=14.5)
edge([(397,BY+CH),(397,1072)],'fail',["any gate","fails"],(440,1030))
card(1120,1072,CW,110,'fail','Run stops','Notebook 05 raises on a failed check. No commit, no deploy.',None,n=19,tsize=14.5)
edge([(1207,BY+CH),(1207,1072)],'fail',["any check","fails"],(1250,1030))
# outputs
OX=1420;OW=170
outs=[(850,'Site pages','Eight pages plus Sources; deployed to GitHub Pages.',["mart tables","pipeline_run"],False,"6"),
      (975,'Documents','Markdown to PDF, data dictionary, gate report.',["gate_results","markdown"],False,None),
      (1100,'Poster','build_poster.py, run by hand from the exports. Not in the daily run.',["exports"],True,None)]
o.append(f'<path d="M1295,{BY+55} L1335,{BY+55} L1335,{1100+55}" fill="none" stroke="{COL["out"]}" stroke-width="2.4"/>')
for (y,t,sub,l,dash,bd) in outs:
    card(OX,y,OW,110,'out',t,sub,bd,n=17,tsize=14.5)
    edge([(1335,y+55),(OX,y+55)],'out',None,dash=dash)
    pill(1374,y+26,l)
text(OX,832,"OUTPUTS",13,COL['out'],"bold")
# colour legend
lx=30;ly=1262
text(lx,ly+4,"Colour = stage:",12,MUTE,"bold")
x=lx+110
for k,t in [('job','job source'),('course','course source'),('collect','collect'),('clean','clean and load'),('skill','skills'),('gate','gates'),('mart','marts and checks'),('out','outputs'),('fail','stop')]:
    o.append(f'<rect x="{x}" y="{ly-8}" width="14" height="14" rx="3" fill="{COL[k]}"/>');text(x+20,ly+4,t,12,INK);x+=20+len(t)*7.2+22
text(30,1292,"After the notebooks, GitHub Actions runs the tests, builds the document PDFs, commits the site, exports and history, and deploys to Pages. A source that returned an error shows as a notice on every page.",12,MUTE)
o.append('</svg>')
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'pipeline-canvas.svg').write_text('\n'.join(o),encoding='utf-8')
print('wrote',OUT/'pipeline-canvas.svg')
