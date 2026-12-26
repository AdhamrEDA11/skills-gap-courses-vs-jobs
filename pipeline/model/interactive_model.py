import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json,math,heapq,html,collections
from pathlib import Path
M=json.load((Path(__file__).resolve().parents[2]/'dashboard/model.bim').open())['model'];T=M['tables'];R=M['relationships'];I={t['name']:i for i,t in enumerate(T)}
links={(I[r['toTable']],I[r['fromTable']]):r for r in R}
assert len(links)==len(R)==51 and all(r['fromCardinality']=='many' and r['toCardinality']=='one' and r.get('isActive',True) and r['crossFilteringBehavior']=='oneDirection' for r in R)
rect={}
for c,v in enumerate([{1:27,2:4,4:5,7:1,8:2},dict(enumerate([10,9,17,16,19,25,14,13,15])),{2:34,4:33,6:35},dict(enumerate([21,22,11,12,23,24,28,20,18])),{0:32,3:6,5:7,7:3,8:8},{1:29,2:30,3:31,5:0,6:26}]):
 for row,i in v.items():rect[i]=(10+c*33,9+row*17,22,12)
assert len(rect)==36
W,H=204,164
col={33:'#3567c3',5:'#8147bb',4:'#078374',6:'#bd6111',1:'#0078a2',27:'#b74772',0:'#527139',2:'#428261',7:'#428261',3:'#686c7a',8:'#686c7a'}
def cx(i):return rect[i][0]+11
def cy(i):return rect[i][1]+6
ports={}
for i,(x,y,w,h) in rect.items():
 sides=collections.defaultdict(list)
 for a,b in links:
  if i not in (a,b):continue
  o=b if a==i else a
  side=('R' if cx(o)>cx(i) else 'L') if cx(i)!=cx(o) else ('B' if cy(o)>cy(i) else 'T')
  if i==10 and o==4:side='T'
  if i==1 and o==20:side='L'
  if i==20 and o==1:side='B'
  if i in (21,22) and o in (4,5):side='T'
  if i==32 and o==5:side='T'
  if i==4 and o in (21,22):side='L'
  if i==5 and o in (22,32):side='L'
  if i==6 and o==32:side='T'
  if i==18 and o==3:side='R'
  if i==3 and o==18:side='L'
  sides[side].append(o)
 for side,os in sides.items():
  os.sort(key=lambda o:(cy(o),cx(o)))
  if i==5 and side=='L':os=[22,32]
  if i==22 and side=='T':os=[4,5]
  for j,o in enumerate(os):
   v=round((j+1)*(h if side in 'LR' else w)/(len(os)+1))
   ports[i,o]={'R':(x+w,y+v,1,0),'L':(x,y+v,-1,0),'B':(x+v,y+h,0,1),'T':(x+v,y,0,-1)}[side]
block=set()
for x,y,w,h in rect.values():
 block.update((a,b) for a in range(x-1,x+w+2) for b in range(y-1,y+h+2))
def tip(key,n):
 x,y,u,v=ports[key]
 return x+n*u,y+n*v
for k in ports:
 block.add(tip(k,2))
dirs=[(1,0),(0,1),(-1,0),(0,-1)]
def route(k,occupied):
 a,b=k; start=tip(k,2);end=tip((b,a),2);d=dirs.index(ports[k][2:]);d2=dirs.index(ports[b,a][2:])^2
 q=[(0,0,(*start,d))];prev={(*start,d):None};dist={(*start,d):0}
 while q:
  _,cost,pt=heapq.heappop(q)
  if dist[pt]!=cost:continue
  x,y,d=pt
  if (x,y)==end:
   p=[]
   while pt:p.append(pt[:2]);pt=prev[pt]
   return [tip(k,0),tip(k,1)]+p[::-1]+[tip((b,a),1),tip((b,a),0)]
  for e in [d,(d+1)%4,(d+3)%4]:
   u,v=dirs[e];xx,yy=x+u,y+v
   if not (1<=xx<W and 1<=yy<H):continue
   n=(xx,yy)
   if n in block and n!=end:continue
   if (x,y) in occupied and e!=d:continue
   if n in occupied and occupied[n]!=1-e%2:continue
   if n==end and e==(d2^2):continue
   cc=cost+1+(6 if e!=d else 0)+(48 if n in occupied else 0)+(6 if n==end and e!=d2 else 0)
   st=(*n,e)
   if cc>=dist.get(st,999999):continue
   prev[st]=x,y,d;dist[st]=cc;heapq.heappush(q,(cc+abs(xx-end[0])+abs(yy-end[1]),cc,st))
 raise ValueError(k)
def occupancy(paths):
 occ={}
 for p in paths.values():
  for l,a,r in zip(p,p[1:],p[2:]):
   occ[a]=2 if a in occ or (l[0]!=r[0] and l[1]!=r[1]) else int(l[0]==r[0])
 return occ
def length(k):return abs(cx(k[0])-cx(k[1]))+abs(cy(k[0])-cy(k[1]))
paths={}
for k,u in [((5,32),2),((5,22),3),((4,22),4),((4,21),5)]:
 a,b=k; x,y=tip(k,0);xx,yy=tip((b,a),0)
 bends=[(x,y),(u,y),(u,u)]
 if b==22:
  t=106 if a==4 else 134
  bends.extend([(t,u),(t,24),(xx,24)])
 else:bends.append((xx,u))
 bends.append((xx,yy));path=[bends[0]]
 for (x,y),(xx,yy) in zip(bends,bends[1:]):
  n=abs(x-xx)+abs(y-yy)
  path.extend([(x+(xx-x)*i//n,y+(yy-y)*i//n) for i in range(1,n+1)])
 paths[k]=path
fixed=set(paths)
for k in sorted(set(links)-fixed,key=lambda k:(k[0]!=33,length(k))):paths[k]=route(k,occupancy(paths))
for turn in range(2):
 for k in sorted(set(links)-fixed,key=length,reverse=True):
  paths.pop(k);paths[k]=route(k,occupancy(paths))
cross=0
for k,p in paths.items():
 for l,q in paths.items():
  if k>=l:continue
  overlap=set(p)&set(q)
  if overlap:print(k,l,overlap);cross+=len(overlap)
print('crossings',cross)
import itertools
for k,p in paths.items():
 for x,y in p[1:-1]:
  assert not any(i<=x<=i+w and j<=y<=j+h for i,j,w,h in rect.values())
for k,l in itertools.combinations(paths,2):
 a,b=paths[k],paths[l]
 assert not (set(zip(a,a[1:]))&(set(zip(b,b[1:]))|set(zip(b[1:],b))))
def txt(x,y,s,size=21,weight=500,color='#223344',anchor='start'):
 return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(s))}</text>'
def box(x,y,w,h,fill,r=0,stroke='none'):
 return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>'
def table(i):
 a,b,w,h=rect[i];x=a*20;y=b*20;w*=20;h*=20;t=T[i]
 color=col.get(i,'#455e72' if i not in [34,35] else '#80633d')
 z=box(x,y,w,h,'white',10,'#c2cdd5')+box(x+3,y+2,w-6,7,color,3)+box(x+18,y+23,27,23,color,3)+f'<path d="M{x+19} {y+30}h25m-25 8h25m-17 -8v16m9 -16v16" stroke="white" stroke-width="2"/>'
 z+=txt(x+56,y+43,t['name'],24,700)+txt(x+415,y+40,'···',24,700,anchor='end')+box(x+1,y+61,w-2,1,'#dce2e9')
 keys=[r['toColumn'] for (a,b),r in links.items() if a==i]+[r['fromColumn'] for (a,b),r in links.items() if b==i]
 names=[c['name'] for c in t['columns']]
 if i==34:names=[m['name'] for m in t['measures']]
 names=list(dict.fromkeys(keys+names))
 for j,c in enumerate(names[:5]):
  ty=y+91+j*29
  z+=txt(x+22,ty,'ƒx' if i==34 else ('◆' if c in keys else '▪'),16,650,color if c in keys else '#7c8a99')+txt(x+57,ty,c,20,600 if c in keys else 400)
 if len(names)>5:z+=txt(x+422,y+226,'+'+str(len(names)-5)+' more',16,550,'#536d82','end')
 return f'<g class="n n{i}"><title>{html.escape(t["name"])} · {len(names)} fields</title>'+z+'</g>'
def edge(k):
 a,b=k; p=paths[k];c=col[a]; r=links[k];lab=f'{T[a]["name"]}.{r["toColumn"]} → {T[b]["name"]}.{r["fromColumn"]}'
 d=f'M{p[0][0]*20} {p[0][1]*20}'
 for i,pt in enumerate(p[1:-1],1):
  u,v=p[i-1],p[i+1];x,y=pt
  if u[0]!=v[0] and u[1]!=v[1]:
   d+=f'L{x*20} {y*20}'
  elif u[0]==v[0] and any(pt in q for l,q in paths.items() if l!=k):
   f=v[1]-y;d+=f'L{x*20} {y*20-f*8}q14 {8*f} 0 {16*f}'
 d+=f'L{p[-1][0]*20} {p[-1][1]*20}'
 z=f'<path d="{d}" stroke="#f2f4f7" stroke-width="10" fill="none"/><path d="{d}" stroke="{c}" stroke-width="3.5" fill="none"/>'
 for index,label in [(1,'1'),(-2,'∗')]:
  x,y=p[index];z+=box(x*20-10,y*20-9,20,18,'#ffffff',5,c)+txt(x*20,y*20+6,label,16,750,c,'middle')
 for j in sorted(range(2,len(p)-2),key=lambda j:abs(len(p)/2-j)):
  if p[j-1][0]!=p[j+1][0] and p[j-1][1]!=p[j+1][1]:continue
  if any(p[j] in q for l,q in paths.items() if k!=l):continue
  x,y=p[j];xx,yy=p[j+1];angle=math.degrees(math.atan2(yy-y,xx-x))
  z+=f'<path transform="translate({x*20} {y*20}) rotate({angle})" d="M-7 -8L8 0 -7 8Z" fill="{c}"/>';break
 return f'<g class="e f{a} f{b}"><title>{html.escape(lab)}</title>{z}</g>'
style=''.join(f'svg:has(.n{i}:hover) .f{i},svg:has(.n{i}:hover) .n{i}{{opacity:1}}' for i in rect)
def render(day):
 z=box(0,0,4080,3500,'#f2f4f7')+box(0,0,4080,114,'#fff')+box(38,28,50,53,'#ffcb3d',9)+txt(63,67,'▥',34,700,'#45361a','middle')+txt(115,71,'Skills Gap   /   Model view',40,700)+txt(4020,69,f'36 tables • 51 active relationships • {sum(len(t.get("measures", [])) for t in T)} measures / {day}' ,30,600,'#3c5268','end')
 z+='<g transform="translate(0 136)">'+''.join(edge(k) for k in paths)+''.join(table(i) for i in rect)+'</g>'
 z+=box(0,3400,4080,100,'white')+txt(65,3460,'Model view · Selected fields',26,600)+txt(4020,3460,'1  →  ∗    Single direction       /       ◆  Join key       /       Line color follows the one side',25,500,'#405a76','end')
 return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4080 3500" width="100%" style="display:block;font-family:Inter,Arial,sans-serif"><style>.n{{cursor:crosshair}}svg:has(.n:hover) .e{{opacity:.06}}svg:has(.n:hover) .n{{opacity:.38}}.e:hover{{stroke-width:6}}{style}</style>'+z+'</svg>'
