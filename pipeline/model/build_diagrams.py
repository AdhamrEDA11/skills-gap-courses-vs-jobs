import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Generates every diagram used by the documents in docs/, as SVG, into docs/assets/.

  python pipeline/model/build_diagrams.py            write the SVGs
  python pipeline/model/build_diagrams.py --list     list the files it writes

Colours, type and shapes match docs/assets/docs.css, so a diagram sits in the PDF like a table does.
Each canvas is 900 units wide and is drawn at the full width of the text column, so 1 unit is about
0.2 mm: an 11-unit label prints at about 6.5 pt, a 14-unit heading at about 8 pt.
pipeline/docs/build_docs.py calls this before it renders, so the SVGs are never stale."""
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
ASSETS=ROOT/'docs'/'assets'
import csv as _csv
NSK=sum(1 for _ in _csv.DictReader(open(ROOT/'reference'/'skill_dictionary.csv',encoding='utf-8')))

NAVY="#0f2a4a"; BLUE="#1f6fd1"; TEAL="#12a38f"; ORANGE="#f08a24"; PURPLE="#7b4fc9"
RED="#c0392b"; GREEN="#2e9e5b"; AMBER="#c97a10"
LINE="#c9d4e5"; BG="#eef2f8"; INK="#17263c"; MUTE="#5b6b82"; WHITE="#ffffff"; SOFT="#f7f9fd"
FONT="DejaVu Sans, Arial, sans-serif"


def esc(t):
    return t.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')


class C:
    """One canvas: a list of SVG elements plus text measuring and wrapping."""
    def __init__(self,w,h):
        self.w,self.h=w,h
        self.o=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
                f'<rect x="0" y="0" width="{w}" height="{h}" fill="{WHITE}"/>']

    def add(self,s): self.o.append(s)

    def rect(self,x,y,w,h,fill=WHITE,stroke=None,sw=1.2,rx=5,dash=None):
        s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
        if stroke: s+=f' stroke="{stroke}" stroke-width="{sw}"'
        if dash: s+=f' stroke-dasharray="{dash}"'
        self.o.append(s+'/>')

    def line(self,x1,y1,x2,y2,color=MUTE,sw=1.6,dash=None):
        s=f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"'
        if dash: s+=f' stroke-dasharray="{dash}"'
        self.o.append(s+'/>')

    def text(self,x,y,t,size=12,fill=INK,weight="normal",anchor="start",ls=None):
        s=(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
           f'font-weight="{weight}" text-anchor="{anchor}"')
        if ls: s+=f' letter-spacing="{ls}"'
        self.o.append(s+f'>{esc(t)}</text>')

    def tw(self,t,size): return len(t)*size*0.552

    def wrap(self,x,y,t,size=11,fill=INK,maxw=200,lead=None,weight="normal"):
        lead=lead if lead else size*1.36
        cur=""; lines=[]
        for word in t.split():
            test=(cur+" "+word).strip()
            if self.tw(test,size)>maxw and cur: lines.append(cur); cur=word
            else: cur=test
        if cur: lines.append(cur)
        for i,l in enumerate(lines): self.text(x,y+i*lead,l,size,fill,weight)
        return y+(len(lines)-1)*lead if lines else y

    def vline(self,x,y1,y2,color=NAVY,sw=2.0):
        self.line(x,y1,x,y2,color,sw)
        self.add(f'<polygon points="{x-5.5},{y2-10} {x+5.5},{y2-10} {x},{y2}" fill="{color}"/>')

    def hline(self,x1,x2,y,color=MUTE,sw=1.7):
        self.line(x1,y,x2,y,color,sw)
        self.add(f'<polygon points="{x2-9},{y-4.5} {x2-9},{y+4.5} {x2},{y}" fill="{color}"/>')

    def chip(self,x,y,w,h,label,fill,color=WHITE,size=10.5,weight="bold",stroke=None):
        self.rect(x,y,w,h,fill=fill,stroke=stroke,sw=1.2,rx=h/2)
        self.text(x+w/2,y+h/2+size*0.36,label,size,color,weight,"middle")

    def save(self,name):
        self.o.append('</svg>')
        path=ASSETS/name
        path.write_text("\n".join(self.o)+"\n",encoding="utf-8")
        return path


# ---------------------------------------------------------------- 1. system flow
def flow():
    W,H=900,700; SC=210; TX=250; TW=W-TX
    c=C(W,H)
    c.rect(0.5,0.5,W-1,131,fill=SOFT,stroke=LINE,sw=1.3)
    c.text(16,23,"Where the data comes from",14.5,NAVY,"bold")
    for y,label,names,col,dash in [
      (40,"Job APIs (5)","Himalayas · Arbeitnow · Jobicy · Remote OK · Remotive",BLUE,None),
      (70,"Course catalogs (4)","MIT Learn (OCW) · MITx Online · Microsoft Learn · freeCodeCamp",TEAL,None),
      (100,"Probed, blocked (6)","Kaggle Learn · Google Cloud Skills Boost · Stanford Online · OpenLearn · HarvardX · Saylor",MUTE,"5 4"),
    ]:
        c.rect(14,y,W-28,26,fill=WHITE,stroke=col,sw=1.1,rx=4,dash=dash)
        c.text(26,y+17.5,label,11.4,col,"bold")
        c.text(168,y+17.5,names,11.4,INK if not dash else MUTE)
    c.vline(SC/2,131,142)
    rows=[
     (144,"01","Collect","notebooks/01_collect.ipynb",
       "data/raw.db","one collector per source: verbatim responses and a pull log",
       "nothing is parsed at this stage"),
     (216,"02","Clean and load","notebooks/02_clean_load.ipynb",
       "staging and dimensions",f"stg_job, stg_course · dim_skill ({NSK} skills), dim_source",
       "HTML stripped, dates parsed, role family assigned, duplicates removed"),
     (288,"03","Skills","notebooks/03_skills.ipynb",
       "facts","fact_job_skill, fact_course_skill",
       f"each posting and course scanned against the {NSK}-skill dictionary; soft skills flagged"),
    ]
    for y,num,name,sub,tab,tabline,tabnote in rows:
        c.rect(0,y,SC,60,fill=NAVY)
        c.text(12,y+21,f"{num}  {name}",15,WHITE,"bold")
        c.wrap(12,y+37,sub,10.4,"#cfe0f5",30,lead=11)
        c.hline(SC+4,TX-4,y+30)
        c.rect(TX,y,TW,60,fill=WHITE,stroke=BLUE,sw=1.2)
        c.text(TX+14,y+21,tab,13.6,NAVY,"bold")
        c.text(TX+14,y+36,tabline,12.2,INK)
        c.text(TX+14,y+50,tabnote,11,MUTE)
        if y<288: c.vline(SC/2,y+60,y+74)
    c.vline(SC/2,348,360)
    c.rect(0,360,W,60,fill="#fff4e6",stroke=ORANGE,sw=1.8)
    c.rect(0,360,7,60,fill=ORANGE,rx=0)
    c.text(20,385,"04  Quality gates: G1 to G14 and R1",15,"#8a4b00","bold")
    c.text(20,404,"Every run must pass before anything is published. A failed gate raises, so the run stops: no commit, no deploy.",12,"#6b3d0d")
    c.chip(W-100,374,86,24,"STOP",ORANGE,size=12)
    c.vline(SC/2,420,432)
    for y,num,name,sub,tab,tabline,tabnote in [
     (432,"05","Marts","notebooks/05_marts.ipynb",
       "marts","mart_skill_gap · mart_family_summary · mart_family_skill_gap",
       "fact_family_path, fact_daily_snapshot: shares, gap index, paths, trends"),
     (504,"06","Site and docs","notebooks/06_site_and_docs.ipynb",
       "what the reader gets","site/: the dashboard pages + Sources  →  GitHub Pages",
       "docs/: markdown and PDFs  ·  data/exports/: CSVs for Power BI"),
    ]:
        c.rect(0,y,SC,60,fill=NAVY)
        c.text(12,y+21,f"{num}  {name}",15,WHITE,"bold")
        c.wrap(12,y+37,sub,10.4,"#cfe0f5",30,lead=11)
        c.hline(SC+4,TX-4,y+30)
        c.rect(TX,y,TW,60,fill=WHITE,stroke=BLUE,sw=1.2)
        c.text(TX+14,y+21,tab,13.6,NAVY,"bold")
        c.text(TX+14,y+36,tabline,12.2,INK)
        c.text(TX+14,y+50,tabnote,11,MUTE)
        if y<504: c.vline(SC/2,y+60,y+74)
    c.rect(0,576,W,116,fill=BG,stroke=LINE,sw=1.3)
    c.text(16,600,"Automation — no one at the keyboard",14.5,NAVY,"bold")
    c.text(16,616,"GitHub Actions runs the whole pipeline; n8n can start the same run from outside",11.2,MUTE)
    chips=["cron 00:17 UTC","daily.yml","pipeline/ops/run.py","tests","document PDFs","commit and push","pages.yml deploy"]
    subs=["six slots","starts the run","notebooks 1 to 6","gates must pass","markdown to PDF","one a day","publishes site/"]
    cw,gap=112,12
    for i,(ch,sub) in enumerate(zip(chips,subs)):
        x=16+i*(cw+gap)
        c.rect(x,626,cw,44,fill=WHITE,stroke=MUTE if i<2 else LINE,sw=1.2,rx=4)
        c.text(x+cw/2,644,ch,10.8,NAVY,"bold","middle")
        c.text(x+cw/2,661,sub,9.2,MUTE,"normal","middle")
        if i<len(chips)-1:
            ax=x+cw+1.5; bx=x+cw+gap-1.5; y=648
            c.line(ax,y,bx,y,MUTE,1.5)
            c.add(f'<polygon points="{bx-6},{y-3.6} {bx-6},{y+3.6} {bx},{y}" fill="{MUTE}"/>')
    c.text(16,686,"The same-day guard stops a second run on a day that already has rows, unless the run is forced.",10.8,MUTE)
    return c.save("flow.svg")


# ---------------------------------------------------------------- 2. target question
# ---------------------------------------------------------------- 7. phase timeline
def timeline():
    W,H=900,470
    c=C(W,H)
    phases=[("0","Source probes and terms","a live request result for each source",True),
            ("1","Plan and design","reviewed",True),
            ("2","Collect: one collector per allowed source, raw storage","row counts per source",True),
            ("3","Clean to common shapes, role families, load to the warehouse","an idempotent re-run",True),
            ("4","Skill dictionary and matching","a matched-string spot check",True),
            ("5","Quality gates","a failed gate raises",True),
            ("6","Marts","counts add up (tests)",True),
            ("7","Site, exports and generated docs","pages read and viewed",True),
            ("8","Scheduling","a green CI run",True),
            ("9","Let it run","the trend page needs more days",False)]
    c.text(14,20,"Ten phases, each with the check that closed it. The plan is in section 1; what each phase did is in the write-ups.",11.4,NAVY,"bold")
    x=150; y0=44; step=40
    c.line(x,y0-8,x,y0+step*(len(phases)-1)+8,LINE,2)
    for i,(num,what,check,done) in enumerate(phases):
        y=y0+i*step
        if done:
            c.add(f'<circle cx="{x}" cy="{y}" r="11" fill="{NAVY}"/>')
            c.text(x,y+3.8,num,10,WHITE,"bold","middle")
        else:
            c.add(f'<circle cx="{x}" cy="{y}" r="11" fill="{WHITE}" stroke="{ORANGE}" stroke-width="2.4"/>')
            c.text(x,y+3.8,num,10,ORANGE,"bold","middle")
        c.text(16,y+4,f"Phase {num}",10.4,NAVY if done else ORANGE,"bold")
        c.text(x+22,y+4,what,11.2,INK)
        c.text(880,y+4,check,9.8,MUTE,"normal","end")
        if i<len(phases)-1: c.line(14,y+14,886,y+14,"#eef2f8",0.8)
    c.text(14,y0+step*(len(phases)-1)+30,"Filled: done and checked. Open: running now, waiting on more days of history.",9.8,MUTE)
    return c.save("phase-timeline.svg")


# ---------------------------------------------------------------- 8. gate flow
def target_question():
    W,H=900,470
    c=C(W,H)
    c.rect(60,6,780,66,fill=NAVY)
    c.text(78,26,"THE QUESTION",9.6,"#7fc4f2","bold",ls="1.4")
    c.wrap(78,46,"What do jobs across the market ask for, how well do free online courses cover it, and where is the gap, per role family?",
           14,WHITE,730,lead=19,weight="bold")
    c.line(450,72,450,88,NAVY,1.8)
    c.line(230,88,650,88,NAVY,1.8)
    c.vline(230,88,110,NAVY,1.8); c.vline(650,88,110,NAVY,1.8)
    for x,fill,stroke,title,lines in [
      (30,"#edf3fd",BLUE,"Demand · job boards and employer boards",
       ["each posting: one role family, then its skills",
        "demand share = postings with the skill / current postings",
        "hiring volume read only from unfiltered feeds"]),
      (470,"#e9f7f4",TEAL,"Supply · course catalogs",
       ["each course is scanned for the same skills",
        "supply share = courses with the skill / courses",
        "soft skills flagged, and can be hidden"]),
    ]:
        c.rect(x,110,400,96,fill=fill,stroke=stroke,sw=1.4)
        c.text(x+16,132,title,13.6,stroke,"bold")
        for i,ln in enumerate(lines):
            c.text(x+16,152+i*17,ln,10.6,INK)
    c.vline(230,206,224,BLUE,1.8); c.vline(650,206,224,TEAL,1.8)
    c.line(230,224,670,224,LINE,1.8)
    c.vline(450,224,240,NAVY,1.8)
    c.rect(270,240,360,46,fill=WHITE,stroke=BLUE,sw=1.4)
    c.text(450,258,f"Join on one skill dictionary · {NSK} skills",12.6,NAVY,"bold","middle")
    c.text(450,275,"the same skill is counted on both sides",10.6,MUTE,"normal","middle")
    c.vline(450,286,306,NAVY,1.8)
    c.rect(180,306,540,62,fill=NAVY)
    c.text(450,328,"Gap index = demand share / max(supply share, 0.5%)",14,WHITE,"bold","middle")
    c.text(450,350,"per skill and per role family; above 1 means free courses under-serve it",11,"#cfe0f5","normal","middle")
    c.line(450,368,450,392,NAVY,1.8)
    c.line(84,392,816,392,NAVY,1.8)
    for i,(big,small) in enumerate([("Pages 2-3","families and pay"),("Page 4","course supply"),("Page 5","gap analysis"),
                        ("Page 6","coverage paths"),("Page 7","trends and health"),("Page 8","countries")]):
        x=14+146*i
        c.line(x+70,392,x+70,404,NAVY,1.6)
        c.rect(x,404,140,52,fill=SOFT,stroke=LINE,sw=1.2)
        c.text(x+70,424,big,12.4,NAVY,"bold","middle")
        c.text(x+70,441,small,10.4,MUTE,"normal","middle")
    return c.save("target-question.svg")


def source_matrix():
    cats=[
     ("MIT Learn (OCW)","Public JSON API, 100 per page","Allowed"),
     ("MITx Online","Public JSON API, no key","Allowed"),
     ("Microsoft Learn catalog","Public JSON, one call","Allowed"),
     ("freeCodeCamp curriculum","Open GitHub repository","Allowed"),
     ("Yale Open Courses","HTML pages, no API","Conditional"),
     ("Kaggle Learn","No API","Blocked"),
     ("Google Cloud Skills Boost","403 to automated requests","Blocked"),
     ("Stanford Online","403 on robots.txt and pages","Blocked"),
     ("OpenLearn (Open University)","Cloudflare challenge","Blocked"),
     ("HarvardX / Harvard Online","No API","Blocked"),
     ("Saylor Academy","robots.txt returns 403","Blocked"),
    ]
    jobs=[
     ("Himalayas","Public JSON, no key","Allowed"),
     ("Remotive","Public JSON, small free feed, 4 calls a day","Allowed"),
     ("Arbeitnow","Public JSON, 300 per page","Allowed"),
     ("Jobicy","Public JSON, cursor pagination","Allowed"),
     ("Remote OK","Public JSON, a small feed","Allowed"),
     ("Greenhouse career boards","Public JSON per employer, curated list","Allowed"),
     ("Lever career boards","Public JSON per employer, curated list","Allowed"),
     ("Ashby career boards","Public JSON per employer, curated list","Allowed"),
     ("Adzuna","Needs an app id and key","Needs a key"),
     ("USAJobs","Needs a key, US federal only","Skipped"),
     ("The Muse","Cloudflare challenge","Blocked"),
     ("Bundesagentur für Arbeit (DE)","403 with its documented client id","Blocked"),
     ("ReliefWeb (UN OCHA)","403, approved appname gate","Blocked"),
     ("EURES (EU)","405, no published API","Blocked"),
     ("JobSearch (Sweden)","200, no key, CC0 ads; capped pull not built yet","Parked"),
    ]
    RH=25
    H=48+2*26+len(cats)*RH+22+len(jobs)*RH+84
    c=C(900,H)
    COL={"Allowed":GREEN,"Conditional":AMBER,"Needs a key":BLUE,"Skipped":MUTE,"Blocked":RED,"Parked":PURPLE}
    c.text(14,22,"Every candidate source probed, with its access decision",13.6,NAVY,"bold")
    c.text(14,38,"Access found from live requests and each source's own terms. Nothing bypasses a challenge, a login or a key gate.",10.4,MUTE)
    y=48
    def group(title,count,rows,y):
        c.text(14,y+17,f"{title}",11.4,NAVY,"bold",ls="0.6")
        c.line(14,y+24,886,y+24,LINE,1)
        y+=26
        for name,access,decision in rows:
            col=COL[decision]
            c.rect(0,y,6,RH-3,fill=col,rx=0)
            c.text(16,y+17,name,11.2,INK if decision!="Blocked" else MUTE,"bold")
            c.text(330,y+17,access,10.8,MUTE if decision=="Blocked" else INK)
            c.rect(650,y+4,150,17,fill=col,rx=8.5)
            c.text(725,y+16,decision,9.8,WHITE,"bold","middle")
            c.line(14,y+RH-3,886,y+RH-3,"#e6ecf5",0.8)
            y+=RH
        return y+22
    y=group("Course catalogs",len(cats),cats,y)
    y=group("Job sources",len(jobs),jobs,y)
    c.text(14,y+16,"Allowed (green): a public API or open license, or a page whose robots rules and terms permit it, read politely.",10.2,MUTE)
    c.text(14,y+31,"Blocked (red): no access, or a challenge, a login or a key gate. Nothing here is worked around.",10.2,MUTE)
    c.text(14,y+46,"Parked (purple): access verified and terms read; nothing is collected until a capped design is agreed.",10.2,MUTE)
    return c.save("source-matrix.svg")


def wireframes():
    W,H=900,486
    c=C(W,H)
    tiles=[
     (1,"Market overview",["kpi","bars","limits"]),
     (2,"Role families",["bars","table","note"]),
     (3,"Skill demand and pay",["bars","matrix","table"]),
     (4,"Course supply",["donut","bars","table"]),
     (5,"Gap analysis",["scatter","bars","table"]),
     (6,"Coverage paths",["cards","ring"]),
     (7,"Trends and health",["line","health"]),
     (8,"Countries",["map","table","note8"]),
    ]
    TW_,TH=210,196; GAP=10; X0=15; Y0=8
    for i,(num,title,parts) in enumerate(tiles):
        col=i%4; row=i//4
        x=X0+col*(TW_+GAP); y=Y0+row*(TH+8)
        c.rect(x,y,TW_,TH,fill=WHITE,stroke=BLUE,sw=1.2,rx=4)
        c.rect(x,y,TW_,24,fill=NAVY,rx=4)
        c.rect(x,y+16,TW_,8,fill=NAVY,rx=0)
        c.text(x+8,y+16,f"{num}  {title}",10.4,WHITE,"bold")
        by=y+30
        for part in parts:
            if part=="kpi":
                for k in range(5):
                    c.rect(x+8+k*39,by,34,24,fill=SOFT,stroke=LINE,sw=0.8,rx=3)
                    c.text(x+25+k*39,by+16,"KPI",6.6,MUTE,"bold","middle")
                by+=30
            elif part=="bars":
                c.rect(x+8,by,TW_-16,48,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                for k,h in enumerate([14,26,20,34,27,17,38,23]):
                    c.rect(x+16+k*22,by+42-h,14,h,fill=BLUE,rx=1.5)
                c.line(x+14,by+42,x+TW_-14,by+42,LINE,0.8)
                c.text(x+12,by+10,"bars",6.6,MUTE,"bold")
                by+=54
            elif part=="table":
                c.rect(x+8,by,TW_-16,46,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.rect(x+8,by,TW_-16,9,fill="#dde6f4",rx=0)
                for k in range(4):
                    c.line(x+12,by+21+k*8,x+TW_-12,by+21+k*8,"#e6ecf5",0.8)
                c.text(x+12,by+7,"table",6.4,MUTE,"bold")
                by+=52
            elif part=="matrix":
                c.rect(x+8,by,TW_-16,52,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"family x skill",6.4,MUTE,"bold")
                for r in range(4):
                    for k in range(7):
                        v=(r*3+k*5)%9
                        c.rect(x+14+k*26,by+16+r*8,22,6,fill=BLUE if v>4 else "#dbe7f7",rx=1)
                by+=58
            elif part=="donut":
                c.rect(x+8,by,TW_-16,48,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"share by family",6.4,MUTE,"bold")
                cx=x+TW_-46; cy=by+26
                c.add(f'<circle cx="{cx}" cy="{cy}" r="15" fill="none" stroke="{TEAL}" stroke-width="8" stroke-dasharray="58 36"/>')
                c.add(f'<circle cx="{cx}" cy="{cy}" r="15" fill="none" stroke="{BLUE}" stroke-width="8" stroke-dasharray="21 73" transform="rotate(230 {cx} {cy})"/>')
                for k in range(4):
                    c.rect(x+14,by+16+k*8,70,5,fill="#dbe7f7",rx=2)
                by+=54
            elif part=="scatter":
                c.rect(x+8,by,TW_-16,48,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"supply x demand",6.4,MUTE,"bold")
                c.line(x+16,by+42,x+TW_-16,by+42,LINE,0.8)
                c.line(x+16,by+14,x+16,by+42,LINE,0.8)
                for px,py in [(34,34),(52,26),(70,30),(92,18),(110,24),(130,14),(150,20),(168,12)]:
                    c.add(f'<circle cx="{x+px}" cy="{by+py}" r="3" fill="{ORANGE}"/>')
                by+=54
            elif part=="cards":
                for k in range(3):
                    c.rect(x+8,by,TW_-16,25,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                    c.add(f'<circle cx="{x+22}" cy="{by+12}" r="7" fill="{TEAL}"/>')
                    c.text(x+22,by+15,str(k+1),7,WHITE,"bold","middle")
                    c.line(x+36,by+9,x+TW_-18,by+9,"#dbe7f7",3)
                    c.line(x+36,by+17,x+TW_-50,by+17,"#e6ecf5",3)
                    by+=29
                by+=2
            elif part=="ring":
                cx=x+TW_/2; cy=by+32
                c.add(f'<circle cx="{cx}" cy="{cy}" r="24" fill="none" stroke="#dbe7f7" stroke-width="9"/>')
                c.add(f'<circle cx="{cx}" cy="{cy}" r="24" fill="none" stroke="{GREEN}" stroke-width="9" stroke-dasharray="101 50" transform="rotate(-90 {cx} {cy})"/>')
                c.text(cx,cy+3,"coverage",7.2,NAVY,"bold","middle")
                by+=66
            elif part=="line":
                c.rect(x+8,by,TW_-16,62,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"by posting date",6.4,MUTE,"bold")
                pts=[(x+18,by+50),(x+48,by+40),(x+78,by+45),(x+108,by+30),(x+138,by+35),(x+168,by+20),(x+194,by+25)]
                c.add('<polyline points="'+" ".join(f"{a},{b}" for a,b in pts)+f'" fill="none" stroke="{BLUE}" stroke-width="2.2"/>')
                c.line(x+16,by+56,x+TW_-16,by+56,LINE,0.8)
                by+=68
            elif part=="health":
                c.rect(x+8,by,TW_-16,36,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"gate results",6.4,MUTE,"bold")
                for k in range(6):
                    c.rect(x+16+k*30,by+16,22,13,fill=GREEN,rx=3)
                by+=42
            elif part=="map":
                c.rect(x+8,by,TW_-16,62,fill="#fbfcfe",stroke=LINE,sw=0.8,rx=3)
                c.text(x+12,by+10,"world map by country",6.4,MUTE,"bold")
                for (mx,my,mw,mh,f) in [(24,24,34,20,BLUE),(30,46,14,12,"#9fc0e6"),(72,22,16,14,NAVY),(90,28,12,16,BLUE),(106,22,48,22,"#9fc0e6"),(138,46,18,10,BLUE),(80,46,16,10,"#dbe7f7")]:
                    c.rect(x+mx,by+my-8,mw,mh,fill=f,rx=3)
                by+=68
            elif part=="note8":
                c.text(x+8,by+6,"single-country postings only",6.8,TEAL,"bold")
                by+=12
            elif part=="limits":
                c.rect(x+8,by,TW_-16,34,fill="#fff7e8",stroke=ORANGE,sw=0.8,rx=3)
                c.text(x+14,by+13,"limits box",7,MUTE,"bold")
                c.line(x+14,by+21,x+TW_-20,by+21,"#f0dcc0",2)
                c.line(x+14,by+27,x+TW_-60,by+27,"#f0e5d0",2)
                by+=40
            elif part=="note":
                c.text(x+8,by+6,"unfiltered feeds only",6.8,TEAL,"bold")
                by+=12
    # the key, as a strip under the pages
    x=X0; y=Y0+2*(TH+8)-2; kw=4*TW_+3*GAP
    c.rect(x,y,kw,62,fill=BG,stroke=LINE,sw=1.2,rx=4)
    c.text(x+10,y+16,"How to read these",10.4,NAVY,"bold")
    key=[("Navy bar","the page title"),("KPI","a single number card"),("bars","a ranked bar chart"),
         ("table","rows with a link column"),("shapes","charts, not data"),("orange","a limits or warning box")]
    for k,(a_,b_) in enumerate(key):
        cx_=x+10+(k%3)*280; cy_=y+34+(k//3)*16
        c.text(cx_,cy_,a_,8.2,NAVY,"bold")
        c.text(cx_+56,cy_,b_,8.2,MUTE)
    c.text(x+kw-10,y+16,"Each page is a wireframe: layout, not the live numbers.",8,MUTE,anchor="end")
    return c.save("page-wireframes.svg")


def architecture():
    def boxh(desc,w):
        chars=max(8,int((w-24)/(9.4*0.552)))
        lines=max(1,-(-len(desc)//chars))
        return 18+lines*10.4+6
    cols=[dict(x=14,w=206,title="Landing",sub="data/raw.db",col=NAVY,boxes=[
             ("raw","verbatim API responses, one row per record","01"),
             ("pull_log","requests and records per source per run","01")]),
          dict(x=300,w=300,title="Warehouse",sub="SQL Server",col=BLUE,boxes=[
             ("staging","stg_job, stg_course: one row per posting or course","02"),
             ("dimensions",f"dim_skill ({NSK} skills), dim_source, dim_employment_type, dim_work_mode","02"),
             ("facts","fact_job_skill, fact_course_skill","03"),
             ("GATES","quality gates G1 to G14 and R1, raises on failure","04"),
             ("views","v_job_current, v_job_skill, v_course_skill","05"),
             ("marts","mart_skill_gap, mart_family_*, mart_country_*, mart_job_mix, mart_source_*, fact_family_path","05"),
             ("operations","gate_results, pipeline_run","")]),
          dict(x=660,w=226,title="Presentation",sub="published or exported",col=TEAL,boxes=[
             ("site/","the dashboard pages, GitHub Pages","06"),
             ("data/exports/","CSV for Power BI","06"),
             ("docs/pdf/","generated from the markdown","06"),
             ("docs/reference/","the data dictionary","06")])]
    top=104; gap=6
    ends={}
    for col in cols:
        y=top
        for name,desc,_tag in col['boxes']:
            y+=boxh(desc,col['w'])+gap
        ends[col['x']]=y
    bottom=max(ends.values())
    H=int(bottom+46)
    c=C(900,H)
    c.rect(0,0,900,50,fill=BG,stroke=LINE,sw=1.3)
    c.text(16,21,"Public sources",12.4,NAVY,"bold")
    c.text(16,37,"read politely, one collector per source, responses stored verbatim",10.2,MUTE)
    for x,label,col in [(420,"job feeds",BLUE),(548,"course catalogs",TEAL),(706,"probed, blocked",MUTE)]:
        c.rect(x,13,118,23,fill=WHITE,stroke=col,sw=1.1,rx=12)
        c.text(x+59,28.5,label,9.6,col,"bold","middle")
    c.vline(110,50,72,NAVY,1.8)
    for col in cols:
        x,w=col['x'],col['w']
        c.rect(x,72,w,28,fill=col['col'])
        c.text(x+12,85,col['title'],12.2,WHITE,"bold")
        c.text(x+12,96,col['sub'],9.2,"#d8e4f5" if col['col']!=TEAL else "#d5f2ee")
        y=top
        for name,desc,tag in col['boxes']:
            h=boxh(desc,w)
            if name=="GATES":
                c.rect(x,y,w,h,fill="#fff4e6",stroke=ORANGE,sw=1.6)
                c.text(x+12,y+13,name,10.2,"#8a4b00","bold")
                c.wrap(x+12,y+24,desc,9,"#6b3d0d",w-24,lead=10.4)
            else:
                c.rect(x,y,w,h,fill=WHITE,stroke=col['col'],sw=1.1)
                c.text(x+12,y+13,name,10.6,NAVY,"bold")
                c.wrap(x+12,y+24,desc,9,MUTE,w-24,lead=10.4)
            if tag: c.text(x+w-9,y+13,tag,8,MUTE,"normal","end")
            y+=h+gap
    c.line(266,72,266,bottom-2,LINE,1.2,dash="4 4")
    c.line(632,72,632,bottom-2,LINE,1.2,dash="4 4")
    c.text(14,bottom+18,"GitHub Actions runs this unattended: cron 00:17 UTC (five more slots through the morning), pipeline/ops/run.py, the tests, the document PDFs, a commit, then pages.yml deploys site/. n8n can dispatch the same run.",9.6,MUTE)
    c.text(14,bottom+34,"The same-day guard stops a second run on a day that already has rows, unless the run is forced. Section 5 has the table.",9.6,MUTE)
    return c.save("architecture.svg")


def er():
    def ent_h(rows): return 22+len(rows)*13+8
    A=dict(x=14,w=226); B=dict(x=280,w=226); Cc=dict(x=546,w=340)
    boxes={}
    boxes['dim_source']=(A['x'],48,A['w'],[("source  PK","TEXT"),("kind","course / job"),("source_name","TEXT"),("source_url","TEXT"),("license_terms","TEXT"),("access","TEXT")],NAVY,"")
    boxes['dim_skill']=(Cc['x'],48,Cc['w'],[("skill_id  PK","INTEGER"),("skill","TEXT"),("family","TEXT"),("is_soft_skill","INT"),("origin","TEXT")],NAVY,f"{NSK} rows")
    boxes['stg_job']=(A['x'],176,A['w'],[("job_key  PK","TEXT"),("source  FK","dim_source"),("title","TEXT"),("posted_at","TEXT"),("role_family","TEXT"),("country_iso2","TEXT"),("employment_type_std, work_mode","TEXT")],BLUE,"")
    boxes['fact_job_skill']=(B['x'],176,B['w'],[("job_key  FK","stg_job"),("skill_id  FK","dim_skill")],BLUE,"")
    boxes['stg_course']=(A['x'],304,A['w'],[("course_key  PK","TEXT"),("source  FK","dim_source"),("title","TEXT"),("provider","TEXT"),("level","TEXT")],BLUE,"")
    boxes['fact_course_skill']=(B['x'],304,B['w'],[("course_key  FK","stg_course"),("skill_id  FK","dim_skill")],BLUE,"")
    marts=[("mart_skill_gap",[("skill, family","demand_share, gap_index"),("jobs, denominator_jobs","counts")]),
           ("mart_family_skill_gap",[("role_family, skill","demand_share"),("thin_coverage","1 under 5 courses")]),
           ("mart_family_summary",[("role_family","share_of_unfiltered_feed"),("jobs_unfiltered_feed, usd_salary_jobs","unfiltered feeds")]),
           ("fact_family_path",[("role_family, step","course_key"),("skills added, hours","greedy path")]),
           ("mart_country_*",[("country_iso2","jobs, named_jobs, place_jobs"),("source, country_method","excluded share")]),
           ("mart_job_mix, mart_source_*",[("source_kind","employment_type_std, work_mode"),("source","region_group, role_family")])]
    views=[("v_job_current",["duplicates removed","active flag"]),("v_job_skill",["role_family","skill"]),("v_course_skill",["skill","is_soft_skill"])]
    ops=[("gate_results",["gate, scope","passed, detail"]),("pipeline_run",["run_date, source","records_raw, status"]),("fact_daily_snapshot",["run_date, entity","entity_key"])]
    mart_y=190; mv_h=56; mv_gap=14
    marts_end=mart_y+len(marts)*(mv_h+mv_gap)
    views_y=marts_end+14; ops_y=views_y+44+34
    H=int(ops_y+56+34)
    c=C(900,H)
    c.text(14,18,"Tables, views and marts of the warehouse, by layer. The arrows are the foreign keys listed in section 3.",11.4,NAVY,"bold")
    def entity(x,y,w,title,rows,col,tag=""):
        h=ent_h(rows)
        c.rect(x,y,w,h,fill=WHITE,stroke=col,sw=1.3,rx=4)
        c.rect(x,y,w,22,fill=col,rx=4)
        c.rect(x,y+14,w,8,fill=col,rx=0)
        c.text(x+10,y+15,title,10.6,WHITE,"bold")
        if tag: c.text(x+w-8,y+15,tag,8,WHITE,"normal","end")
        for i,(k,t) in enumerate(rows):
            if not k: continue
            c.text(x+10,y+34+i*13,k,8.8,INK)
            c.text(x+w-8,y+34+i*13,t,8,MUTE,"normal","end")
        return h
    c.text(14,42,"DIMENSIONS",8.6,MUTE,"bold",ls="1.2")
    c.text(546,42,"DIMENSION",8.6,MUTE,"bold",ls="1.2")
    for name,(x,y,w,rows,col,tag) in boxes.items(): entity(x,y,w,name,rows,col,tag)
    c.text(14,170,"STAGING",8.6,MUTE,"bold",ls="1.2")
    c.text(280,170,"FACTS",8.6,MUTE,"bold",ls="1.2")
    c.text(546,182,"MARTS",8.6,MUTE,"bold",ls="1.2")
    y=mart_y
    for name,rows in marts:
        entity(546,y,340,name,rows,PURPLE)
        y+=mv_h+mv_gap
    c.text(14,views_y-8,"VIEWS",8.6,MUTE,"bold",ls="1.2")
    for i,(name,rows) in enumerate(views):
        entity(14+i*168,views_y,160,name,[(r,"") for r in rows],TEAL)
    c.text(14,ops_y-8,"OPERATIONS",8.6,MUTE,"bold",ls="1.2")
    for i,(name,rows) in enumerate(ops):
        entity(14+i*168,ops_y,160,name,[(r,"") for r in rows],AMBER)
    def v(x,y1,y2,col=BLUE):
        c.line(x,y1,x,y2-8,col,1.5)
        c.add(f'<polygon points="{x-4.5},{y2-8} {x+4.5},{y2-8} {x},{y2}" fill="{col}"/>')
    v(100,156,176)
    c.line(240,120,258,120,BLUE,1.5); c.line(258,120,258,314,BLUE,1.5); c.line(258,314,240,314,BLUE,1.5)
    c.add(f'<polygon points="{248},{309.5} {248},{318.5} {240},{314}" fill="{BLUE}"/>')
    c.hline(240,280,204,BLUE,1.5); c.hline(240,280,332,BLUE,1.5)
    c.line(546,110,516,110,NAVY,1.5); c.line(516,110,516,204,NAVY,1.5); c.line(516,204,506,204,NAVY,1.5)
    c.add(f'<polygon points="{514},{199.5} {514},{208.5} {506},{204}" fill="{NAVY}"/>')
    c.line(546,132,532,132,NAVY,1.5); c.line(532,132,532,332,NAVY,1.5); c.line(532,332,506,332,NAVY,1.5)
    c.add(f'<polygon points="{514},{327.5} {514},{336.5} {506},{332}" fill="{NAVY}"/>')
    c.text(14,H-14,"The views and the facts feed the marts; the marts are what the site reads. Column lists here are the keys and the columns that carry meaning; the full list is in the data dictionary. dim_employment_type and dim_work_mode hold the closed value lists that stg_job uses.",9.4,MUTE)
    return c.save("data-model-er.svg")


def gate_flow():
    H=404
    c=C(900,H)
    gates=[("G1","rows loaded",9),("G2","title and url",9),("G3","no duplicate key",9),
           ("G4","posted dates",1),("G5","salary bounds",1),("G6","skill hit rate",5),
           ("G7","role families",1),("G8","source links",9),("G9","dictionary",1),("G10","country fields",1),("G11","employment",1),("G12","country model",3),("R1","dropped rows",1)]
    c.text(14,20,"Every check runs, in this order, on every run. Every check must pass before anything downstream is written.",11.4,NAVY,"bold")
    c.rect(14,36,120,34,fill=NAVY)
    c.text(74,58,"run starts",10.4,WHITE,"bold","middle")
    c.hline(134,166,53,NAVY,1.7)
    cw,gap=108,8; x0=170
    for i in range(6):
        g,label,n=gates[i]; x=x0+i*(cw+gap); y=36
        c.rect(x,y,cw,50,fill=WHITE,stroke=BLUE,sw=1.2,rx=4)
        c.text(x+10,y+18,g,11.4,NAVY,"bold")
        c.text(x+10,y+32,label,9.8,INK)
        if i<5:
            c.line(x+cw+1,y+25,x+cw+gap-1,y+25,MUTE,1.4)
            c.add(f'<polygon points="{x+cw+gap-5},{y+21.5} {x+cw+gap-5},{y+28.5} {x+cw+gap-1},{y+25}" fill="{MUTE}"/>')
    c.line(804,86,804,110,MUTE,1.6)
    c.add(f'<polygon points="{799.5},{110} {808.5},{110} {804},{118}" fill="{MUTE}"/>')
    for i in range(6):
        g,label,n=gates[6+i]; x=x0+(5-i)*(cw+gap); y=118
        c.rect(x,y,cw,50,fill=WHITE,stroke=BLUE,sw=1.2,rx=4)
        c.text(x+10,y+18,g,11.4,NAVY,"bold")
        c.text(x+10,y+32,label,9.8,INK)
        if i<5:
            c.line(x-1,y+25,x-gap+1,y+25,MUTE,1.4)
            c.add(f'<polygon points="{x-gap+5},{y+21.5} {x-gap+5},{y+28.5} {x-gap+1},{y+25}" fill="{MUTE}"/>')
    c.line(224,168,224,190,NAVY,1.7)
    c.rect(14,190,350,46,fill=WHITE,stroke=NAVY,sw=1.6)
    c.text(189,210,"every check must pass",12,NAVY,"bold","middle")
    c.text(189,226,"gate groups G1 to G14 and R1",9.8,MUTE,"normal","middle")
    c.line(80,236,80,286,GREEN,1.8)
    c.add(f'<polygon points="{75.5},{286} {84.5},{286} {80},{292}" fill="{GREEN}"/>')
    c.text(86,262,"pass",9.4,GREEN,"bold")
    c.rect(14,292,300,54,fill="#eaf7ef",stroke=GREEN,sw=1.6)
    c.text(164,314,"publish",12.4,"#1e6b3d","bold","middle")
    c.text(164,332,"marts, pages, PDFs, commit, deploy",9.8,"#2c7a4b","normal","middle")
    c.line(250,236,250,264,RED,1.6,dash="5 4"); c.line(250,264,400,264,RED,1.6,dash="5 4")
    c.line(400,264,400,286,RED,1.6,dash="5 4")
    c.add(f'<polygon points="{395.5},{286} {404.5},{286} {400},{292}" fill="{RED}"/>')
    c.text(256,258,"fail",9.4,RED,"bold")
    c.rect(400,292,486,54,fill="#fdecea",stroke=RED,sw=1.6)
    c.text(416,314,"the run stops",12.4,"#8e2b20","bold")
    c.text(416,332,"no mart, no page, no commit, no deploy",9.8,"#a4443a")
    c.text(14,372,"A run that reaches publish has passed every check.",10.2,MUTE)
    c.text(14,390,"G1, G2, G3 and G8 run once per source and G6 once per job source; G10 and G11 once per source for their coverage; the rest run once for the whole warehouse.",10.2,MUTE)
    return c.save("gate-flow.svg")


DIAGRAMS=[("target-question.svg",target_question),("source-matrix.svg",source_matrix),
          ("page-wireframes.svg",wireframes),("phase-timeline.svg",timeline),("gate-flow.svg",gate_flow)]


def build(verbose=True):
    ASSETS.mkdir(parents=True,exist_ok=True)
    made=[]
    for name,fn in DIAGRAMS:
        made.append(fn().name)
    if verbose: print('diagrams written:',', '.join(made))
    return made


if __name__=='__main__':
    if '--list' in sys.argv:
        for name,_fn in DIAGRAMS: print(name)
    else:
        build()
