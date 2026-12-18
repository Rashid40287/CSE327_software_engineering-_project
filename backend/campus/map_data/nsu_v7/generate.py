from math import hypot,dist
from pathlib import Path
import json,csv,xml.etree.ElementTree as ET
from collections import defaultdict
from itertools import combinations
from heapq import heappush,heappop
A=json.load(open('anchors.json'))['anchors']
N={}; E=[]; doors=[]; coords={}; obstacles=[]; multi=[]; links=defaultdict(list)
def el(p,t,**k):return ET.SubElement(p,t,{a.replace('_','-'):str(v) for a,v in k.items()})
ink='#18344a';teal='#087970';orange='#ac461a';grey='#dfe8ec'
def line(g,a,b,c=ink,w=1,**k):return el(g,'path',d=f'M{a[0]} {a[1]} L{b[0]} {b[1]}',stroke=c,stroke_width=w,fill='none',**k)
def label(x,y,z,size=11,c=ink,ang=0,weight=600):
 for j,s in enumerate(z.split('|')):
  t=el(l,'text',x=x,y=y+size*(.33+(j-z.count('|')*.5)*1.16),font_family='DejaVu Sans',font_size=size,font_weight=weight,text_anchor='middle',fill=c,transform=f'rotate({ang} {x} {y})');t.text=s
def rect(g,x,y,w,h,c,**k):return el(g,'rect',x=x,y=y,width=w,height=h,fill=c,**k)
def node(i,p,t,**k):
 assert i not in N,i
 N[i]=dict(id=i,floor=f'floor{f}',x=p[0],y=p[1],type=t,**k);coords[i]=p;return i
def edge(a,b,kind='walk',weight=None):
 E.append(dict(source=a,target=b,weight=weight or round(dist(coords[a],coords[b]),4),type=kind,step_free=kind!='stair' and all(N[j].get('step_free',True) for j in (a,b))))
def H(y,x,X):roads.append(((x,y),(X,y)))
def V(x,y,Y):roads.append(((x,y),(x,Y)))
def intersect(a,b,c,d):
 def cross(p,q,u):return (q[0]-p[0])*(u[1]-p[1])-(q[1]-p[1])*(u[0]-p[0])
 return cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0 and all(max(min(a[i],b[i]),min(c[i],d[i]))<=min(max(a[i],b[i]),max(c[i],d[i])) for i in (0,1))
def wall(P):return list(zip(P,P[1:]+P[:1]))
def block(i,P):
 obstacles.append((f,i,P));walls.extend((i,a,b) for a,b in wall(P))
via={'F1-NAC-WC-2':'F1-FEMALE-LOUNGE','F1-PRAYER-NAC':'F1-FEMALE-LOUNGE',
     'F1-SAC-WC-2':'F1-MALE-LOUNGE','F1-PRAYER-SAC':'F1-MALE-LOUNGE'}
def door(i,k,p,side,style='single',proof='estimated',flip=False,free=True):
 di='DOOR-'+i+('' if k==1 else '-'+str(k))
 nx,ny={'E':(1,0),'W':(-1,0),'N':(0,-1),'S':(0,1),'NE':(3,-2),'NW':(-3,-2)}[side]
 m=hypot(nx,ny);nx/=m;ny/=m
 u,v=-ny,nx
 width={'gallery':40,'single':8,'double':16,'sliding':12,'open':13}[style]
 def pt(s,t=0):return tuple(round(a,4) for a in (p[0]+s*u-t*nx,p[1]+s*v-t*ny))
 g=el(d,'g',id=di,data_room=i,data_x=p[0],data_y=p[1],data_side=side,data_width=width,data_evidence=proof,data_style=style,data_swing='assumed' if style in ['single','double'] else 'none')
 el(g,'title').text=f'{di} • {style} • {proof}'
 color=teal if proof.startswith('plan') else orange
 r=width/2
 line(g,pt(-r),pt(r),'white',2.4)
 for a in [-r,r]:line(g,pt(a,-1.25),pt(a,1.25),ink,1)
 if style=='sliding':
  line(g,pt(-r,1),pt(0,1),teal,1.4);line(g,pt(0,-1),pt(r,-1),teal,1.4)
 elif style not in ('open','gallery'):
  for sign in ([-1,1] if style=='double' else [1 if flip else -1]):
   R=8;h=sign*r;end=pt(h,R);start=pt(h-sign*R)
   startleaf=pt(h)
   el(g,'line',x1=startleaf[0],y1=startleaf[1],x2=end[0],y2=end[1],stroke=color,stroke_width=1.15)
   el(g,'path',d='M%s %s A8 8 0 0 %s %s %s'%(*start,int(sign<0),*end),fill='none',stroke=color,stroke_width=.85)
 node(di,p,'door',room=i,step_free=free,side=side,style=style,evidence=proof)
 if i in N:edge(i,di,'threshold')
 doors.append([f,di,i,*p,side,style,proof,g.get('data-swing')])
 if i in via:
  N[i]['access_via']=via[i];N[di]['access_via']=via[i]
  g.set('data-access-via',via[i]);rooms[-1].set('data-access-via',via[i])
 elif i in N:pending.append((di,(nx,ny)))
def R(i,t,x,y,w,h,s,c='#d2e8f3',sz=10,ang=0,kind='',poly=None,center=None):
 i=pre+i
 g=st if i==pre+'ADMIN' else vert if kind else rooms
 a=dict(id=i,stroke=ink,stroke_width=1.45)
 if kind:a.update(data_step_free=str(kind=='lift').lower(),data_kind=kind)
 P=poly or [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
 if poly:el(g,'polygon',points=' '.join('%s,%s'%q for q in P),fill=c,**a)
 else:rect(g,x,y,w,h,c,**a)
 block(i,P)
 mid=center or (x+w/2,y+h/2)
 node(i,mid,kind or 'room',name=t.replace('|',' '),kind=kind or 'room',step_free=kind!='stair' and i!='F1-GYM')
 if kind:links[i[3:]].append(i)
 if isinstance(s,str):s=[(s,None)]
 if len(s)>1 or any('double' in z for z in s):multi.append([i,t.replace('|',' '),' / '.join(z[0] for z in s)])
 for k,(side,q,*opts) in enumerate(s,1):
  # Keep classroom and toilet thresholds near a usable jamb on the hall side.
  if f>1 and not kind and (t.isdigit() or '-WC-' in i):
   if side in ('W','E') and q is None:q=y+7
   if side=='S' and q is None:q=x+8
   opts=['single','estimated',side in ('E','S')]
  p=q if isinstance(q,tuple) else {'N':(q or mid[0],y),'S':(q or mid[0],y+h),'W':(x,q or mid[1]),'E':(x+w,q or mid[1])}[side]
  door(i,k,p,side,*opts,free=N[i]['step_free'])
 if t:
  tx,ty=(x+w/2,y+h/2) if kind else mid
  if f>1 and '-LIFT-1' in i:
   ty=mid[1]
  if 'CLUB-OFFICE' in i:
   tx+=(-4 if s[0][0]=='E' else 4)
   ty+=(2 if s[0][1]<ty else -2)
  elif w<=25 and not kind:
   if s[0][0]=='N':ty+=3
   if s[0][0] in ('E','W'):ty+=5
  if i=='F1-ADMIN-EAST':ty+=10
  if 'AUDITORIUM' in i:ty-=12
  if i=='F2-NAC-GROUND-STAIR':sz=7.5
  if f>1 and side=='S' and t.isdigit():tx+=2
  if kind and w>25:tx+= -3 if s[0][0]=='E' else 3
  if kind and f>1 and w<=25:ty+=4
  if i=='F1-SECURITY':tx+=3
  label(tx,ty,t,sz,ink,ang)
def row(prefix,nums,x,y,w,bottom,side):
 nums=list(nums);h=(bottom-y)/len(nums)
 for j,n in enumerate(nums):
  a=round(y+j*h,3);b=round(y+(j+1)*h,3)
  R(f'{prefix}-{n}',str(n),x,a,w,b-a,[(side,a+8,'single','estimated',side=='W')] if w<26 else side,sz=8.6)
def setup():
 global root,st,rooms,vert,d,gates,l,pre,roads,pending,walls,markers
 markers={}
 pre=f'F{f}-';roads=[];pending=[];walls=[]
 root=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',id='floor'+str(f),viewBox='0 0 1000 1200',width='1000',height='1200')
 el(root,'title').text='NSU • '+['','Ground floor','Plaza floor','Third floor'][f]
 st,rooms,vert,d,gates,l=[el(root,'g',id='layer-'+z) for z in ('structure','rooms','vertical','doors','gates','labels')]
 l.set('pointer-events','none')
 rect(st,0,0,1000,1200,'#f8fafb')
 for key,a in A.items():
  x,y,w,h=a['svg'];rect(st,x,y,w,h,'none',id=pre+key+('' if 'CORE' in key else '-REFERENCE'),data_anchor=key)
 rect(st,315,344,360,522,'#ffffff')
 if f==1:rect(st,320,866,354,179,'#edf2f5',id=pre+'ADMIN')
 label(495,23,'N O R T H   S O U T H   U N I V E R S I T Y',11,teal)
 label(495,49,['','01   /   Ground floor','02   /   Plaza floor','03   /   Third floor'][f],21)
 label(256,448,'NAC',23);label(737,448,'SAC',23)
 label(256,470,'Left wing',11);label(737,470,'Right wing',11)
 for wing,x,side in [('NAC',315,'E'),('SAC',624,'W')]:
  for n in [1,2]:
   key=wing+'-CORE-'+str(n);x,y,w,h=A[key]['svg']
   order=['A','B','S'] if n==1 else ['S','A','B']
   for j,tag in enumerate(order):
    t=y+round(j*h/3);b=y+round((j+1)*h/3)
    y1,y2=t,b
    width=w
    # Only the stair enclosures extend past the common landing on Floor 2.
    if f==2 and tag=='S' and wing=='NAC':
     if n==1:y2=543
     else:y1=607
    at=(x+w/2,(t+b)/2)
    if tag=='S':
     R(f'{wing}-STAIR-{n}',f'Stair {n}',x,y1,width,y2-y1,side,'#ffdbb7',7.8,0,'stair',center=at)
    else:
     R(f'{wing}-LIFT-{n}{tag}',f'Lift {n}{tag}',x,y1,width,y2-y1,[(side,None,'sliding')],'#a8e1d6',7.7,0,'lift',center=at)
    vert[-1].set('data-core',pre+key)
 label(494,1145,'Door survey   /   '+('Teal arcs mark visible gaps or symbols. Brown arcs show estimated openings.' if f==1 else 'Brown arcs show estimated door positions.'),11)
 label(494,1168,'Swing directions require confirmation. Parallel lines indicate sliding lift doors.' if f==1 else 'A and B mark separate lifts. Parallel lines indicate sliding doors.',11)
def marker(key,x,y,branch=False):
 i=pre+key
 g=el(gates,'g',id=i,data_x=x,data_y=y,data_kind='passage' if branch else 'entry')
 if branch:
  markers[(x,y)]=i
  for a in [-1,1]:
   line(g,(x-3,y+a*7),(x+3,y+a*7),teal,2)
  line(g,(x-6,y),(x+6,y),teal,1.2)
  for a in [-1,1]:
   line(g,(x+a*6,y),(x+a*3,y-2),teal,1)
   line(g,(x+a*6,y),(x+a*3,y+2),teal,1)
 else:
  line(g,(x-9,y-3),(x+9,y-3),teal,1.6)
 return g
def finish():
 # Split the hallway axes at every crossing and perpendicular door approach.
 points=[set(r) for r in roads]
 for j,(a,b) in enumerate(roads):
  for k,(c,e) in enumerate(roads):
   if a[0]==b[0] and c[1]==e[1] and intersect(a,b,c,e):
    pt=(a[0],c[1]);points[j].add(pt);points[k].add(pt)
 def clear(a,b,skip=''):
  return not any(i!=skip and intersect(a,b,c,e) for i,c,e in walls)
 attach=[]
 for di,(nx,ny) in pending:
  x,y=coords[di];choices=[]
  for j,(a,b) in enumerate(roads):
   q=(min(max(x,a[0]),b[0]),min(max(y,a[1]),b[1]))
   if (q[0]-x)*nx+(q[1]-y)*ny>0 and clear((x,y),q,N[di]['room']):choices.append((dist(q,(x,y)),j,q))
  assert choices,di
  _,j,q=min(choices);points[j].add(q);attach.append((di,q))
 for q in markers:
  for j,(a,b) in enumerate(roads):
   if intersect(q,q,a,b):points[j].add(q)
 ids={q:node(markers.get(q,pre+'H'+str(j)),q,'hallway') for j,q in enumerate(sorted(set.union(*points)))}
 for p in points:
  z=sorted(p)
  for a,b in zip(z,z[1:]):
   assert clear(a,b),(f,a,b,[i for i,c,e in walls if intersect(a,b,c,e)])
   if f==1 and a[1]<866<b[1] and a[0] in (440,550) and b[0]==a[0]:
    portal='DOOR-F1-ADMIN'+('' if a[0]==440 else '-2')
    edge(ids[a],portal);edge(portal,ids[b])
   else:edge(ids[a],ids[b])
 for di,q in attach:edge(di,ids[q])
 ET.indent(root);ET.ElementTree(root).write(("NSU-Floor2-aligned.svg" if f==2 else f"floor{f}.svg"),encoding='utf-8',xml_declaration=True)
f=1;setup()
for j,x in enumerate([440,550],1):marker('ADMIN-DOOR-'+str(j),x,866)
el(gates,'circle',id='F1-GATE-8-ENTRY',cx=149,cy=197,r=1.1,fill=teal,data_x=149,data_y=197)
obs='plan symbol';gold='#ffe5af';green='#c2e8db'
def pair(side,q):return (side,q,'double',obs)
H(68,194,355);V(355,68,322);H(322,158,648);V(482,144,254)
R('BOOKSTORE','Bookstore',181,80,92,45,'N',gold)
R('PHARMACY','Pharmacy',273,80,45,45,'N',gold,8)
R('EXHIBITION','Exhibition',181,125,136,108,[pair('W',197),pair('S',226)],green,14)
V(158,197,322);V(226,251,322);H(251,194,355)
R('GATE-8','Gate 8',122,175,27,44,'E',grey,7,90)

R('CLUBS','Clubs',318,130,29,104,'E',sz=9,ang=-90)
R('EXHIBITION-SERVICES','Exhibition wing',240,262,74,38,'S',grey,8)
R('GYM','Gym|4.65 m below',363,74,107,181,[('E',194,'open')],green,12)
R('LIBRARY','Library building',470,74,203,49,[('S',482,'double')],sz=12)
R('HEALTH-CLUB','Health club',493,130,89,119,[('S',501,'single',obs)],green,11)
R('SPORTS-SERVICES','Sports|facilities',582,130,91,119,'S',grey)
H(254,482,664);V(531,254,322)
for i,t,x,w in [('WC-NORTH-1','WC',362,40),('POOL-TABLE','Pool',402,27),('CLUB-ROOMS','Clubs',429,44),('WC-NORTH-2','WC',473,50),('NORTH-SERVICES','Services',540,130)]:
 R(i,t,x,260,w,41,'S',grey,9)
V(341,322,418);V(384,322,724);V(518,322,540);H(540,384,617);V(600,540,724)
for j in range(6):
 for k,x in enumerate([316,346]):
  side='W' if k else 'E'
  if k:side='E'
  y0,y1=[327,343,358,374,392,407,423][j:j+2]
  sty='double' if k and j==3 else 'single'
  yy=(y0+y1)/2 if sty=='double' else (y0+6 if j%2 else y1-6)
  R('CLUB-OFFICE-%02d'%(2*j+k+1),str(2*j+k+1),x,y0,19,y1-y0,[(side,yy,sty,'estimated',yy>y0+8)],sz=5.6)
label(269,385,'Club offices',10)
R('NAC-WC-1','WC',315,423,50,43,'E',grey)
for j in range(4):
 for k,y in enumerate([342,370]):
  n=4*k+j+1
  R('STALL-'+str(n),str(n),402+j*24,y,24,18,[('N',([415,435,459,484],[421,444,466,480])[k][j],'single','plan gap',True)],gold,7)
H(365,384,518)
rect(st,402,342,96,46,'none',id='F1-FOOD-STALLS')
R('CAFETERIA-2','Cafeteria 2',402,388,98,131,[pair('W',397),pair('W',494),pair('E',397),pair('E',493)],gold,11)
R('CAFETERIA-1','Cafeteria 1',537,337,136,132,[pair('W',395),pair('W',450)],gold,13,poly=[(537,337),(673,337),(673,439),(617,439),(617,469),(537,469)])
R('BASIN-ROOM','Basin',537,469,46,49,'W',gold,9)
R('WASH','Wash',583,469,27,49,'S',grey,8)
R('SAC-WC-1','WC',624,439,51,45,'W',grey)
V(617,477,540)
for wing,x in [('NAC',315),('SAC',624)]:
 base=683 if wing=='NAC' else 703
 R(wing+'-WC-2',('Female|Washroom' if wing=='NAC' else 'Male|Washroom'),x,base,51,748-base,[('S',355 if x==315 else 635,'single','lounge access')],grey,7.4)
 R(wing+'-ENTRANCE',wing+' entry',x,511 if wing=='NAC' else 529,51,127 if wing=='NAC' else 129,[('E' if x==315 else 'W',598,'open')],grey,11,-90)
rect(st,413,561,162,172,green,id='F1-PLAZA')
label(494,620,'Up to plaza  /  2',9)
label(494,653,'Central plaza|Assembly area',13)
H(752,418,573);V(440,724,875);V(550,724,875)
for k,P,mid,side,p in [('FEMALE',[(315,748),(366,748),(366,735),(390,735),(418,777),(418,866),(315,866)],(366,819),'NE',(404,756)),('MALE',[(573,777),(601,735),(624,735),(624,748),(675,748),(675,866),(573,866)],(624,819),'NW',(587,756))]:
 R(k+'-LOUNGE',k.title()+'|lounge',0,0,0,0,[pair(side,p)],poly=P,center=mid,sz=12)
# A short approach on the public side of each chamfer.
H(724,384,600);H(742,412,578)
H(875,401,550);V(401,875,950);V(550,875,935)
for a,b in [(388,432),(448,542),(558,587)]:
 line(st,(a,866),(b,866),ink,1.45)
for j,x in enumerate([440,550],1):door('F1-ADMIN',j,(x,866),'N','double',obs)
multi.append(['F1-ADMIN','Administration','N / N'])

R('PRAYER-NAC','Prayer hall',320,866,68,44,[pair('N',377)],sz=9)
R('PRAYER-SAC','Prayer hall',587,866,87,44,[pair('N',615)],sz=10)
for private,lounge in via.items():
 edge(lounge,'DOOR-'+private,'interior')
R('SECURITY','Security',561,866,26,44,'W',grey,8,-90)
H(919,550,639)
R('INFO-DESK','Information desk',430,888,110,28,[('S',488,'open')],gold,10)
H(930,401,550)
R('ADMIN-WEST','Admin',361,920,29,43,'E',grey,8,-90)
R('ADMIN-EAST','Admin',596,929,35,35,'W',grey,8)
R('ADMIN-WC-NAC','WC',361,963,51,38,'E',grey)
R('ADMIN-WC-SAC','WC',580,964,51,37,'W',grey)
V(422,930,986);V(565,935,986);H(935,550,565);H(986,422,565)
label(494,959,'Administration',13)
R('MAIN-ENTRANCE','Main entrance',434,1020,122,38,[pair('N',495)],grey,11)
V(495,986,1007)
def steps(x,y,w,h,down):
 # Two runs separated by a landing. Direction is relative to the drawn page.
 for j in range(1,15 if h>30 else 8):
  if h>30 and j in (7,8):continue
  yy=y+j*h/(15 if h>30 else 8)
  line(l,(x+1,yy),(x+w-1,yy),'#ad7143',.65)
 a=x+w/2;b=y+(h-3 if down else 3);c=1 if down else -1
 line(l,(a,y+h/2-c*h*.32),(a,b),ink,1.3)
 for sign in [-1,1]:line(l,(a,b),(a+sign*3,b-4*c),ink,1.3)
def plaza():
 g=el(vert,'g',id=pre+'PLAZA-STAIR',data_step_free='false')
 for x,n in [(426,'NAC'),(538,'SAC')]:
  w=24 if f==1 else 18
  x=(454 if n=='NAC' else 518) if f==2 else x+(24-w)//2
  R('PLAZA-STAIR-'+n,'',x,581,w,24,[('N',None,'open')],'#ffdbb7',9,0,'stair')
  g.append(vert[-1]);vert.remove(vert[-1])
  N[pre+'PLAZA-STAIR-'+n]['name']=n+' side · Ground ↔ Plaza'
  steps(x,581,w,24,f==2)
plaza()
finish()

def gallery(num,x,w,side):
 # A broad unhinged opening faces the upper plaza. The rear wall stays solid.
 y=240
 R('AUDITORIUM-'+str(num),'Gallery '+str(num)+'|Tiered seating',x,y,w,104,[(side,284,'gallery','photo')],'#ffebca',9)
 for k in range(5):
  a=x+6+k*2
  line(l,(a,313+5*k),(x+w-6-k*2,313+5*k),'#bf864a',2.2)
 for cx in [x+7,x+w-7]:
  for cy in [248,336]:el(l,'circle',cx=cx,cy=cy,r=2.2,fill='#9e6431')
 rooms[-1].set('data-access','upper-plaza-only')
 rooms[-1].set('data-alias','Auditorium '+str(num))
def garden_stairs():
 for x,k in [(455,'NAC'),(517,'SAC')]:
  at=(x+9,597)
  if f==2:
   x=474 if k=='NAC' else 501
   at=(x+7.5,597)
  width=15 if f==2 else 18
  R(k+'-PLAZA-STAIR','',x,566,width,62,[('N' if f==2 else 'S',x+width/2,'open','photo')],'#ffdbb7',8,0,'stair',center=at)
  N[pre+k+'-PLAZA-STAIR']['name']=k+' side · Plaza ↔ Garden'
  steps(x,566,width,62,f==2)
def garden():
 el(st,'polygon',points='453,344 537,344 537,566 517,566 517,628 473,628 473,566 453,566',fill='#e4ebef',id='F3-PLAZA-VOID',stroke='#8097a1',stroke_dasharray='4 4')
 label(495,461,'Open above plaza',11,ink,-90)
 rect(st,402,628,186,46,'#d5f0e8',id='F3-BRIDGE')
 rect(st,453,674,84,168,'#e0f3eb',id='F3-GARDEN')
 for x,k in [(425,'NAC'),(565,'SAC')]:
  marker(k+'-ENTRANCE',x,650,True).set('data-access','garden')
  label(x,637,k,8,teal)
  label(x,665,'Garden entry',6.5,teal)
 label(495,643,'Garden',11,teal)
 label(495,658,'landing',8,teal)
 label(495,597,'Down to|plaza',7.8)
 for x in [464,526]:
  for y in [699,746,793]:
   rect(st,x-8,y-19,16,38,'#a4d3bd',rx=5)
   block('PLANTER-'+str(x)+'-'+str(y),[(x-8,y-19),(x+8,y-19),(x+8,y+19),(x-8,y+19)])
   for j in [-9,0,9]:
    el(st,'circle',cx=x,cy=y+j,r=6.6,fill='#5fa489' if j==0 else '#387f67')
    el(st,'circle',cx=x-1,cy=y+j-1,r=3.6,fill='#8ac398')
  xx=x+12 if x<495 else x-12
  for yy in [701,746,793]:
   rect(st,xx-1.8,yy-8,3.6,16,'#946a43',rx=1)
   line(st,(xx-3,yy-7),(xx-3,yy+7),'#765836',.7)
 label(495,747,'Garden walk',10,teal,-90)
 label(495,826,'Seating',8,teal)
 H(650,384,605);V(495,650,852)
 markers[(495,747)]='F3-GARDEN'
 markers[(495,650)]='F3-BRIDGE'
def sac_cap():
 # Two transverse rooms and a third returning along the outer wall.
 a=f*100
 R(f'SAC-{a+1}',str(a+1),537,344,44,52,'S')
 R(f'SAC-{a+2}',str(a+2),581,344,43,52,'S')
 R(f'SAC-{a+3}',str(a+3),624,344,51,78,[('W',414)])
 R('SAC-WC-1','WC 1',624,422,51,62,'W',grey)
 line(st,(537,396),(537,430),ink,1.45)
 walls.append(('SAC-END',(537,396),(537,430)))
 H(408,545,615)
for f in [2,3]:
 setup()
 west,east=(375,615) if f==2 else (384,605)
 V(west,395 if f==2 else 409,852);V(east,407,852)
 H(852,west,east)
 R('ADMIN','Administration',320,866,354,179,[('N',384,'double'),('N',605,'double')],grey,16)
 for j,x in enumerate([384,605],1):
  marker('ADMIN-DOOR-'+str(j),x,866).set('data-door','DOOR-'+pre+'ADMIN'+('' if j==1 else '-2'))
  label(x,892,'Door '+str(j),9,teal)
 sac_cap()
 if f==2:R('NAC-WC-1','WC 1',315,390,51,76,'E',grey)
 else:R('NAC-WC-1','WC 1',315,400,51,66,'E',grey)
 if f==2:
  rect(st,315,182,360,162,'#e4f2f0')
  rect(st,453,344,84,222,'#e4f2f0',id='F2-UPPER-PLAZA')
  rect(st,402,440,51,53,'#e4f2f0')
  rect(st,537,469,51,24,'#e4f2f0')
  label(495,275,'Upper|plaza',13,teal)
  label(495,319,'Plaza access',8,teal)
  line(l,(461,305),(529,305),teal,1)
  for xx,sign in [(461,1),(529,-1)]:
   for slope in [-3,3]:line(l,(xx,305),(xx+sign*4,305+slope),teal,1)
  gallery(2,366,87,'E');gallery(1,537,138,'W')
  R('STUDENT-AFFAIRS','Student Affairs|Building',315,104,129,78,[('S',380,'double')],green,12)
  R('LIBRARY','NSU Central|Library',545,104,130,78,[('S',607,'double')],green,12)
  H(210,340,607);V(495,210,542)
  markers[(495,284)]='F2-UPPER-PLAZA'
  R('NAC-GROUND-STAIR','Gate|to ground',315,240,51,104,[('N',340,'open')],'#ffdbb7',7.5,0,'stair')
  marker('NAC-GATE-STAIR',340,240).set('data-door','DOOR-F2-NAC-GROUND-STAIR')
  steps(329,306,23,26,True)
  R('NAC-211','NAC 211   /   Exam hall',315,344,138,46 if f==2 else 56,[('S',376,'double')],gold,10)
  R('NAC-201','201',402,390,51,50,'W')
  R('NAC-213','213',315,543,51,64,'E')
  row('NAC',range(214,217),315,683,51,838,'E')
  row('NAC',range(202,211),413,493,40,838,'W')
  R('SAC-204','204',537,430,51,39,'E')
  row('SAC',range(205,215),537,493,40,838,'E')
  row('SAC',[215,216],624,703,51,838,'W')
  for x,k,y in [(423,'NAC',481),(567,'SAC',481)]:
   marker(k+'-PLAZA-ENTRY',x,y,True)
  label(495,481,'Plaza entries',9,teal)
  H(481,375,615)
  rect(st,453,493,84,345,'#e0f3eb',id='F2-PLAZA')
  label(495,516,'Up to garden',8.5)
  for xx in (463,527):label(xx,550,'To|ground',7)
  label(495,727,'Plaza',15,teal)
  H(542,463,527)
  V(495,542,852)
  markers[(495,727)]='F2-PLAZA'
  plaza()
 else:
  R('NAC-311','NAC 311   /   Exam hall',315,344,138,46 if f==2 else 56,[('S',376,'double')],gold,10)
  rooms[-1].set('data-alias','F3-NA-311')
  row('NAC',[301,302,304,303,305],402,400,51,628,'W')
  row('NAC',[306,307,308],402,674,51,838,'W')
  row('NAC',[313,314,315],315,511,51,638,'E')
  R('NAC-WC-2','WC 2',315,683,51,41,'E',grey)
  row('NAC',[310,309],315,724,51,838,'E')
  row('SAC',range(304,309),537,430,51,628,'E')
  row('SAC',[309,310,312],537,674,51,838,'E')
  row('SAC',[316,315,314],624,529,51,658,'W')
  R('SAC-WC-2','WC 2',624,703,51,42,'W',grey)
  row('SAC',[311,313],624,745,51,838,'W')
  garden()
 garden_stairs()
 finish()
for k,seq in links.items():
 for a,b in zip(seq,seq[1:]):
  if k in ('PLAZA-STAIR-NAC','PLAZA-STAIR-SAC','NAC-PLAZA-STAIR','SAC-PLAZA-STAIR'):
   assert N[a]['kind']==N[b]['kind']=='stair'
  else:assert coords[a]==coords[b]
  edge(a,b,N[a]['kind'],95 if 'LIFT' in k else 58)
from route import adjacency,dijkstra,route
from collections import Counter,deque
for key,name in [('F2-UPPER-PLAZA','Upper plaza'),('F2-PLAZA','Plaza'),('F3-GARDEN','Garden walk'),('F3-BRIDGE','Garden landing')]:
 N[key].update(name=name,destination=True)
for id,n in N.items():
 if n['type']=='lift':
  n['name']=id[3:6]+' '+n['name']
  n['bank']=id[:-1].replace('LIFT','CORE')
 if n['type']=='room' and n['name'].isdigit() and id[3:6] in ['NAC','SAC']:n['name']=id[3:6]+' '+n['name']
G=dict(version=7,aliases={'F3-NA-311':'F3-NAC-311'},directed=False,viewBox=[0,0,1000,1200],units='SVG units with assumed transfer costs per floor: lift 95, stair 58',status='Unverified schematic. Filter on edge.step_free for lift-only mode.',nodes=list(N.values()),edges=E)
report={}
for floor in range(1,4):
 tree=ET.parse(("NSU-Floor2-aligned.svg" if floor==2 else f"floor{floor}.svg"))
 ids=[a.get('id') for a in tree.iter() if a.get('id')]
 assert len(ids)==len(set(ids))
 parsed={a.get('id'):(float(a.get('data-x')),float(a.get('data-y'))) for a in tree.find(".//*[@id='layer-doors']")}
 assert parsed=={i:coords[i] for i,n in N.items() if n['type']=='door' and n['floor']=='floor'+str(floor)}
 report['floor'+str(floor)]=dict(Counter(n['type'] for n in N.values() if n['floor']=='floor'+str(floor)))
def on(p,a,b):return intersect(p,p,a,b)
def inside(p,P):
 x,y=p
 return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0] for a,b in wall(P))%2
for i,n in N.items():
 if n['type']=='door' and n['room']!='F1-ADMIN':
  assert any(j==n['room'] and any(on(coords[i],a,b) for a,b in wall(P)) for _,j,P in obstacles),i
adj=adjacency(G)
for i,n in N.items():
 if n['type']=='room':assert adj[i] and all(i in (N[j].get('room'),N[j].get('access_via')) for j,w in adj[i]),i
 if n['type']=='door':
  assert len(adj[i])==2
  if n.get('access_via'):assert {j for j,w in adj[i]}=={n['room'],n['access_via']}
  else:assert any(N[j]['type']=='hallway' for j,w in adj[i]),i
for e in E:
 a,b=e['source'],e['target'];p,q=coords[a],coords[b]
 assert e['weight']>0,(a,b)
 if N[a]['floor']!=N[b]['floor']:
  assert a[3:]==b[3:] and e['type'] in ('lift','stair')
  assert p==q or (e['type']=='stair' and a[3:] in ('PLAZA-STAIR-NAC','PLAZA-STAIR-SAC','NAC-PLAZA-STAIR','SAC-PLAZA-STAIR'))
  continue
 F=int(N[a]['floor'][-1])
 for floor,i,P in obstacles+[(3,'VOID',[(453,344),(537,344),(537,566),(517,566),(517,628),(473,628),(473,566),(453,566)])]:
  if F!=floor:continue
  if e['type'] in ('threshold','interior') and i==a:
   assert inside(p,P) and inside(((p[0]+q[0])/2,(p[1]+q[1])/2),P),a
  else:
   assert not inside(((p[0]+q[0])/2,(p[1]+q[1])/2),P),(a,b,i)
  for c,z in wall(P):
   if intersect(p,q,c,z):
    assert any(i in (N[j].get('room'),N[j].get('access_via')) and on(coords[j],c,z) for j in [a,b]),(a,b,p,q,i,c,z)
 if F in [2,3]:assert not intersect(p,q,(537,396),(537,430)),(a,b)
 if F==1:
  for x,X in [(388,432),(448,542),(558,587)]:
   assert not intersect(p,q,(x,866),(X,866)),(a,b)
for sf in (False,True):
 adj=adjacency(G,sf)
 targets=[i for i,n in N.items() if (n['type'] in ['room','lift','stair'] or i in ['F3-GARDEN','F3-BRIDGE','F2-PLAZA','F2-UPPER-PLAZA']) and (not sf or n.get('step_free',True))]
 seen={targets[0]};todo=deque(seen)
 while todo:
  for j,_ in adj[todo.popleft()]:
   if j not in seen:seen.add(j);todo.append(j)
 assert seen==set(adj),set(adj)-seen
 assert not set(targets)-seen
 if sf:assert not any(N[j]['type']=='stair' for j in adj)
 for i in targets:
  costs,_=dijkstra(adj,i);assert all(j in costs for j in targets)
 report['lift_only' if sf else 'standard']=dict(destinations=len(targets),pairs=len(targets)*(len(targets)-1)//2,BFS='pass',Dijkstra='pass',example=route(G,'F1-INFO-DESK','F3-NAC-311',sf))
report.update(nodes=len(N),edges=len(E),doorCount=len(doors),wallCrossingsOutsideDoors=0,estimatedOpenings=sum(row[7]=='estimated' for row in doors))
for name,obj in [('nav_graph',G),('validation',report)]:
 json.dump(obj,open(name+'.json','w'),indent=2)
for path,head,data in [('doors','floor id destination x y side style evidence swing',doors),('entrances','id name sides',multi)]:
 with open(path+'.csv','w',newline='') as fp:
  out=csv.writer(fp);out.writerow(head.split());out.writerows(data)
print(report)
