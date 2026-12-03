"""Draws the seven page wireframes and builds docs/pdf/Power-BI-Dashboard.pdf.

  python pipeline/build_powerbi.py            rebuild the wireframes and the PDF
  python pipeline/build_powerbi.py --force    rebuild the PDF even when nothing changed

The document source is docs/Power-BI-Dashboard.md. It is not in build_docs' DOCS list, so it stays
out of the bundle and out of the master; docs/README points at it. The wireframes are layout only,
with no live numbers, and are written to docs/assets/powerbi/pN.svg.
"""
import sys, hashlib, html, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_docs as B
from weasyprint import HTML

ROOT=B.ROOT; DOCS_DIR=B.DOCS_DIR; PDF_DIR=B.PDF_DIR; CSS=B.CSS
SRC=DOCS_DIR/'Power-BI-Dashboard.md'
OUT=PDF_DIR/'Power-BI-Dashboard.pdf'
WIRE=DOCS_DIR/'assets'/'powerbi'
ACCENT='#1f6fd1'; NAVY='#0f2a4a'; LINE='#c9d4e5'; MUTE='#5b6b82'; SOFT='#eef2f8'; INK='#17263c'
W,H=1600,900

def _t(x,y,s,size=17,fill=MUTE,bold=True,anchor='start',spacing=0):
    return (f'<text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="{size}" fill="{fill}" '
            f'font-weight="{"bold" if bold else "normal"}" text-anchor="{anchor}" '
            f'letter-spacing="{spacing}">{html.escape(s)}</text>')

def _frame(x,y,w,h,label,kind=''):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{LINE}" stroke-width="1.6"/>'
            + (_t(x+18,y+32,label.upper(),16,MUTE,True,spacing=1.4) if label else ''))

def kpi(s,x,y,w,h,label,big=''):
    s.append(_frame(x,y,w,h,label))
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="7" fill="{ACCENT}"/>')
    s.append(f'<rect x="{x+18}" y="{y+h-58}" width="{min(150,w-36)}" height="30" rx="4" fill="{NAVY}" opacity="0.82"/>')
    s.append(f'<rect x="{x+18}" y="{y+h-22}" width="{min(110,w-36)}" height="8" rx="3" fill="{LINE}"/>')

def bars(s,x,y,w,h,label,horiz=True):
    s.append(_frame(x,y,w,h,label))
    n=7; x0=x+24; y0=y+58; aw=w-48; ah=h-84
    if horiz:
        bh=(ah-(n-1)*8)/n
        for i in range(n):
            bw=aw*(0.94-0.11*i); by=y0+i*(bh+8)
            s.append(f'<rect x="{x0}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{ACCENT}" opacity="{0.95-0.09*i:.2f}"/>')
    else:
        bw=(aw-(n-1)*10)/n
        for i in range(n):
            bh=ah*(0.9-0.1*i); bx=x0+i*(bw+10)
            s.append(f'<rect x="{bx:.1f}" y="{y0+ah-bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{ACCENT}" opacity="{0.95-0.09*i:.2f}"/>')
    s.append(f'<line x1="{x0}" y1="{y0+ah+6}" x2="{x0+aw}" y2="{y0+ah+6}" stroke="{LINE}" stroke-width="1.4"/>')

def line(s,x,y,w,h,label):
    s.append(_frame(x,y,w,h,label))
    x0=x+24; y0=y+58; aw=w-48; ah=h-86
    for i in range(4):
        gy=y0+ah*i/3
        s.append(f'<line x1="{x0}" y1="{gy:.1f}" x2="{x0+aw}" y2="{gy:.1f}" stroke="{LINE}" stroke-width="1" opacity="0.7"/>')
    pts=[(0,.55),(.12,.42),(.24,.5),(.36,.34),(.5,.4),(.62,.24),(.75,.3),(.88,.16),(1,.22)]
    poly=' '.join(f'{x0+aw*a:.1f},{y0+ah*(1-b):.1f}' for a,b in pts)
    s.append(f'<polyline points="{poly}" fill="none" stroke="{ACCENT}" stroke-width="3.4" stroke-linejoin="round"/>')
    poly2=' '.join(f'{x0+aw*a:.1f},{y0+ah*(1-b+0.12):.1f}' for a,b in pts)
    s.append(f'<polyline points="{poly2}" fill="none" stroke="#12a38f" stroke-width="2.6" stroke-dasharray="6 4"/>')

def table(s,x,y,w,h,label,rows=None,cols=4):
    s.append(_frame(x,y,w,h,label))
    x0=x+16; y0=y+52; aw=w-32; rows=rows or max(3,int((h-90)//38))
    s.append(f'<rect x="{x0}" y="{y0}" width="{aw}" height="26" fill="{NAVY}"/>')
    for c in range(cols):
        s.append(f'<rect x="{x0+8+c*(aw/cols)}" y="{y0+9}" width="{aw/cols*0.42}" height="8" rx="2" fill="#ffffff" opacity="0.75"/>')
    for r in range(rows):
        ry=y0+26+r*38
        if ry+34>y+h-8: break
        s.append(f'<rect x="{x0}" y="{ry}" width="{aw}" height="34" fill="{SOFT if r%2==0 else "#ffffff"}"/>')
        for c in range(cols):
            ww=aw/cols*(0.62 if c==0 else 0.4)
            s.append(f'<rect x="{x0+8+c*(aw/cols)}" y="{ry+13}" width="{ww}" height="8" rx="2" fill="{LINE}"/>')

def matrix(s,x,y,w,h,label):
    s.append(_frame(x,y,w,h,label))
    x0=x+20; y0=y+56; cols=9; rows=6; aw=w-40; ah=h-80
    cw=aw/cols; ch=ah/rows
    for r in range(rows):
        for c in range(cols):
            v=((r*7+c*3)%5)/5
            s.append(f'<rect x="{x0+c*cw+1:.1f}" y="{y0+r*ch+1:.1f}" width="{cw-2:.1f}" height="{ch-2:.1f}" '
                     f'fill="{ACCENT}" opacity="{0.08+0.7*v:.2f}"/>')

def scatter(s,x,y,w,h,label):
    s.append(_frame(x,y,w,h,label))
    x0=x+40; y0=y+56; aw=w-70; ah=h-96
    s.append(f'<line x1="{x0}" y1="{y0+ah}" x2="{x0+aw}" y2="{y0+ah}" stroke="{LINE}" stroke-width="1.4"/>')
    s.append(f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0+ah}" stroke="{LINE}" stroke-width="1.4"/>')
    s.append(f'<line x1="{x0+aw*0.18}" y1="{y0}" x2="{x0+aw*0.18}" y2="{y0+ah}" stroke="{MUTE}" stroke-width="1" stroke-dasharray="5 5"/>')
    s.append(f'<line x1="{x0}" y1="{y0+ah*0.72}" x2="{x0+aw}" y2="{y0+ah*0.72}" stroke="{MUTE}" stroke-width="1" stroke-dasharray="5 5"/>')
    pts=[(.05,.85),(.09,.7),(.13,.78),(.18,.55),(.22,.62),(.28,.45),(.33,.5),(.4,.3),(.46,.38),(.52,.22),
         (.6,.28),(.66,.14),(.74,.2),(.82,.1),(.9,.16),(.35,.72),(.48,.6),(.55,.66),(.7,.52),(.78,.44)]
    for i,(a,b) in enumerate(pts):
        s.append(f'<circle cx="{x0+aw*a:.1f}" cy="{y0+ah*(1-b):.1f}" r="{7 if i%3 else 9}" fill="{ACCENT}" opacity="0.75"/>')

def stack(s,x,y,w,h,label):
    s.append(_frame(x,y,w,h,label))
    x0=x+24; y0=y+58; aw=w-48; rows=4
    for r in range(rows):
        ry=y0+r*((h-80)/rows)
        left=x0
        for c,frac in enumerate([.28,.22,.18,.14,.1,.08]):
            seg=aw*frac*(1-0.03*r)
            s.append(f'<rect x="{left:.1f}" y="{ry:.1f}" width="{seg-2:.1f}" height="{((h-80)/rows)-10:.1f}" '
                     f'fill="{ACCENT}" opacity="{0.9-0.13*c:.2f}"/>')
            left+=seg

def note(s,x,y,w,h,label,lines=4):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fbfcfe" stroke="{MUTE}" stroke-width="1.4" stroke-dasharray="7 5"/>')
    s.append(_t(x+18,y+32,label.upper(),16,MUTE,True,spacing=1.4))
    for i in range(lines):
        s.append(f'<rect x="{x+18}" y="{y+58+i*26}" width="{(w-36)*(0.92-0.13*i):.1f}" height="8" rx="2" fill="{LINE}"/>')

def listing(s,x,y,w,h,label):
    s.append(_frame(x,y,w,h,label))
    for i in range(4):
        ly=y+58+i*28
        s.append(f'<rect x="{x+18}" y="{ly}" width="9" height="9" rx="2" fill="{ACCENT}"/>')
        s.append(f'<rect x="{x+36}" y="{ly}" width="{(w-60)*(0.9-0.14*i):.1f}" height="9" rx="2" fill="{LINE}"/>')

DRAW=dict(kpi=kpi,bars=bars,line=line,table=table,matrix=matrix,scatter=scatter,stack=stack,note=note,list=listing)

LAYOUTS={
 1:[('kpi',40,150,296,110,'Current postings'),('kpi',346,150,296,110,'Free courses'),('kpi',652,150,296,110,'Skills tracked'),
    ('kpi',958,150,296,110,'Role families'),('kpi',1264,150,296,110,'Skills with no course'),
    ('bars',40,275,745,290,'Postings by source'),('bars',815,275,745,290,'Courses by provider'),
    ('note',40,585,745,285,'Limits of the sample'),('table',815,585,745,285,'Source credit and links')],
 2:[('bars',40,150,900,420,'Postings per family, unfiltered feed'),('table',960,150,600,420,'Family share and top skills'),
    ('stack',40,590,1520,280,'Family mix inside each source')],
 3:[('bars',40,150,620,420,'Demand share by skill'),('matrix',680,150,880,420,'Family by skill'),
    ('table',40,590,1520,280,'Salary where stated, USD only, n at least 10')],
 4:[('bars',40,150,745,300,'Courses by provider'),('bars',815,150,745,300,'Courses by skill family'),
    ('table',40,470,745,400,'Oversupplied skills'),('table',815,470,745,400,'Course links')],
 5:[('scatter',40,150,880,430,'Supply against demand'),('bars',940,150,620,430,'Ranked gap index'),
    ('table',40,600,500,270,'Oversupplied'),('table',560,600,500,270,'Thin coverage by family'),
    ('note',1080,600,480,270,'30 postings to rank',2)],
 6:[('kpi',40,150,460,150,'Coverage of the top 12'),('list',520,150,500,150,'Required skills no course adds'),
    ('kpi',1040,150,520,150,'Total listed hours'),('table',40,320,1520,550,'Path steps: step, course, provider, hours, skills added, link',8,6)],
 7:[('line',40,150,980,300,'Postings by posting date'),('line',1040,150,520,300,'Skill share history'),
    ('bars',40,470,745,190,'Rows per source per run',False),('table',815,470,745,190,'Gate results',3),
    ('kpi',40,680,360,190,'Hours since last pull'),('kpi',420,680,360,190,'Gate pass rate'),
    ('note',800,680,760,190,'Weeks under 20 postings hidden',3)],
}
TITLES={1:'Market overview',2:'Role families',3:'Skill demand and pay',4:'Course supply',5:'Gap analysis',
        6:'Learning paths per family',7:'Trends and pipeline health'}
SLICERS=['Source','Role family','Skill family','Soft skills','Posting dates']

def wireframe(n):
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="DejaVu Sans">']
    s.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    s.append(f'<rect x="0" y="0" width="{W}" height="96" fill="{NAVY}"/>')
    s.append(_t(40,60,f'Page {n}: {TITLES[n]}',32,'#ffffff'))
    s.append(_t(W-40,60,'Power BI report, seven pages',20,'#9dc4ee',False,'end'))
    x=40
    for lab in SLICERS:
        w=150 if lab!='Posting dates' else 210
        s.append(f'<rect x="{x}" y="108" width="{w}" height="30" rx="4" fill="{SOFT}" stroke="{LINE}" stroke-width="1.2"/>')
        s.append(_t(x+12,128,lab,15,MUTE,False))
        s.append(f'<path d="M{x+w-22} 119 l6 8 l6 -8" fill="none" stroke="{MUTE}" stroke-width="1.6"/>')
        x+=w+12
    s.append(_t(W-40,128,'synced across all seven pages',15,MUTE,False,'end'))
    for b in LAYOUTS[n]:
        DRAW[b[0]](s,*b[1:])
    s.append('</svg>')
    return ''.join(s)

def build_wireframes():
    WIRE.mkdir(parents=True, exist_ok=True)
    out=[]
    for n in range(1,8):
        p=WIRE/f'p{n}.svg'; p.write_text(wireframe(n),encoding='utf-8'); out.append(p.name)
    return out

def fill_rows(text):
    """Replaces {{rows:table|fallback}} with the row count of data/exports/table.csv, so the table of
    loaded files follows the last run instead of ageing in the markdown."""
    ex=ROOT/'data'/'exports'
    def sub(m):
        f=ex/f'{m.group(1)}.csv'
        if not f.exists(): return m.group(2)
        with open(f,encoding='utf-8') as fh: return f'{sum(1 for _ in fh)-1:,}'
    return re.sub(r'\{\{rows:([a-z_]+)\|([^}]*)\}\}',sub,text)

def build_pdf(force=False):
    text,title,purpose,body,heads=B.parse(SRC)
    body=fill_rows(body)
    if B.refresh_md_toc(SRC,text,heads):
        text,title,purpose,body,heads=B.parse(SRC); body=fill_rows(body)
    doc=dict(group='master',title=title,purpose=purpose,body=body,heads=heads)
    h=hashlib.sha256((body+title+purpose).encode()).hexdigest()[:12]
    style=hashlib.sha256(CSS.read_bytes()+Path(__file__).read_bytes()).hexdigest()[:12]
    kw=f'powerbi:{h} style:{style}'
    if not force and OUT.exists() and kw.encode() in OUT.read_bytes():
        print('Power-BI-Dashboard.pdf up to date'); return
    sec,_pc=B.section(1,doc,'Power-BI-Dashboard.md','',label='Build guide',color=ACCENT)
    page=B.page_html([sec],[],kw)
    PDF_DIR.mkdir(parents=True,exist_ok=True)
    HTML(string=page,base_url=str(DOCS_DIR)).write_pdf(OUT)
    print('built',OUT.name)

if __name__=='__main__':
    print('wireframes:',', '.join(build_wireframes()))
    build_pdf('--force' in sys.argv)
