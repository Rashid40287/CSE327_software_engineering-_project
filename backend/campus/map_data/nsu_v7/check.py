from pathlib import Path
import json,xml.etree.ElementTree as ET
from route import route
graph=json.loads(Path('nav_graph.json').read_text())
anchors=json.loads(Path('anchors.json').read_text())['anchors']
nodes={n['id']:n for n in graph['nodes']}
lifts={}
wc_sizes={1:{'NAC':[50,43],'SAC':[51,45]},2:{'NAC':[51,76],'SAC':[51,62]},3:{'NAC':[51,66],'SAC':[51,62]}}
for f in range(1,4):
 root=ET.parse(("NSU-Floor2-aligned.svg" if f==2 else f"floor{f}.svg")).getroot()
 assert root.get('viewBox')=='0 0 1000 1200'
 z={e.get('id'):e for e in root.iter() if e.get('id')}
 for k in 'structure rooms vertical doors gates labels'.split():assert 'layer-'+k in z
 p=f'F{f}-'
 def box(i):return [float(z[p+i].get(k)) for k in ['x','y','width','height']]
 assert box('ADMIN')==anchors['ADMIN']['svg']
 for wing in ('NAC','SAC'):
  assert box(wing+'-WC-1')[2:]==wc_sizes[f][wing]
  assert len([i for i in z if i.startswith(p+wing+'-LIFT-')])==4
  for n in '12':
   key=f'{wing}-CORE-{n}'
   x,y,w,h=box(key)
   assert [x,y,w,h]==anchors[key]['svg']
   for car in ['A','B']:
    i=f'{wing}-LIFT-{n}{car}'
    assert box(i)[2:]==[51,15]
    threshold=z['DOOR-'+p+i]
    pos=tuple(float(threshold.get('data-'+k)) for k in ('x','y'))
    assert pos==(nodes['DOOR-'+p+i]['x'],nodes['DOOR-'+p+i]['y'])
    assert lifts.setdefault(i,(box(i),pos))==(box(i),pos)
    assert nodes[p+i]['type']=='lift' and z['DOOR-'+p+i].get('data-style')=='sliding'
   for t in (f'{wing}-LIFT-{n}A',f'{wing}-LIFT-{n}B',f'{wing}-STAIR-{n}'):
    a,b,c,d=box(t)
    loc=nodes[p+t]
    assert a<loc['x']<a+c and b<loc['y']<b+d
    assert x<loc['x']<x+w and y<loc['y']<y+h
    assert (loc['x'],loc['y'])==(nodes['F1-'+t]['x'],nodes['F1-'+t]['y'])
 if f>1:
  m=f*100
  assert box('NAC-'+str(m+11))==[315,344,138,46 if f==2 else 56]
  assert box('SAC-'+str(m+1))[1]==box('SAC-'+str(m+2))[1]==344
  assert box('SAC-'+str(m+1))[0]+box('SAC-'+str(m+1))[2]==box('SAC-'+str(m+2))[0]
  def continuous(ids,top,bottom,uniform=False):
   boxes=[box(i) for i in ids]
   assert abs(boxes[0][1]-top)<1e-6
   assert abs(boxes[-1][1]+boxes[-1][3]-bottom)<1e-6
   for i,(a,b) in enumerate(zip(boxes,boxes[1:])):
    assert abs(a[1]+a[3]-b[1])<1e-6,(p,ids[i],ids[i+1])
    assert (a[0],a[2])==(b[0],b[2]),(p,ids[i])
   if uniform:assert max(a[3] for a in boxes)-min(a[3] for a in boxes)<0.002
  for w in ['NAC','SAC']:
   middle=[] if f==2 else (['313','314','315'] if w=='NAC' else ['316','315','314'])
   if f==2 and w=='NAC':middle=['213']
   last=(['214','215','216'] if w=='NAC' else ['215','216']) if f==2 else (['WC-2','310','309'] if w=='NAC' else ['WC-2','311','313'])
   first=[] if w=='NAC' else [str(m+3)]
   ids=first+['WC-1','LIFT-1A','LIFT-1B','STAIR-1']+middle+['STAIR-2','LIFT-2A','LIFT-2B']+last
   if f==2 and w=='SAC':
    cut=ids.index('STAIR-2')
    continuous([w+'-'+n for n in ids[:cut]],344,529)
    continuous([w+'-'+n for n in ids[cut:]],658,838)
    assert box('SAC-STAIR-1')[2:]==box('SAC-STAIR-2')[2:]==[51,15]
    assert box('SAC-STAIR-2')[1]-(box('SAC-STAIR-1')[1]+box('SAC-STAIR-1')[3])==129
   else:
    continuous([w+'-'+n for n in ids],(390 if f==2 else 400) if w=='NAC' else 344,838)
  if f==2:
   continuous(['NAC-'+str(i) for i in range(214,217)],683,838,True)
   assert all(abs(box('NAC-'+str(i))[3]-155/3)<0.001 for i in (214,215,216))
   continuous(['SAC-215','SAC-216'],703,838,True)
   continuous(['NAC-'+str(i) for i in range(202,211)],493,838,True)
   continuous(['SAC-'+str(i) for i in range(205,215)],493,838,True)
   left=box('NAC-202')[0]+box('NAC-202')[2];right=box('SAC-205')[0]
   assert left==box('NAC-201')[0]+box('NAC-201')[2]==453
   assert right==box('SAC-204')[0]==537
   assert right-left==84
   for i in range(202,211):assert box('NAC-'+str(i))[0]+box('NAC-'+str(i))[2]==left
   for i in range(205,215):assert box('SAC-'+str(i))[0]==right
   assert (nodes['F2-NAC-PLAZA-ENTRY']['x'],nodes['F2-NAC-PLAZA-ENTRY']['y'])==(423,481)
   assert (nodes['F2-SAC-PLAZA-ENTRY']['x'],nodes['F2-SAC-PLAZA-ENTRY']['y'])==(567,481)
   for key in ['PLAZA-STAIR-NAC','NAC-PLAZA-STAIR','SAC-PLAZA-STAIR','PLAZA-STAIR-SAC']:
    x,y,w,h=box(key)
    assert left<x<x+w<right
    left=x+w
   for w in ['NAC','SAC']:
    path=route(graph,'F2-UPPER-PLAZA','F1-PLAZA-STAIR-'+w)['path']
    assert 'F2-PLAZA-STAIR-'+w in path
    assert route(graph,'F2-UPPER-PLAZA','F1-PLAZA-STAIR-'+w,True) is None
  else:
   continuous(['NAC-310','NAC-309'],724,838,True)
   continuous(['SAC-311','SAC-313'],745,838,True)
   assert box('SAC-WC-1')[1]+box('SAC-WC-1')[3]==box('SAC-LIFT-1A')[1]
print('Passed contiguous rows, outer stacks, stair separation and fixed transfer tests.')
for mode in [False,True]:
 for src,dst in [('F2-NAC-211','F2-AUDITORIUM-2'),('F2-SAC-201','F2-AUDITORIUM-1')]:
  path=route(graph,src,dst,mode)['path']
  assert path[-3]=='F2-UPPER-PLAZA'
 for wing in ['NAC','SAC']:
  path=route(graph,'F3-'+wing+'-305','F3-GARDEN',mode)['path']
  assert 'F3-'+wing+'-ENTRANCE' in path and 'F3-BRIDGE' in path
 path=route(graph,'F2-UPPER-PLAZA','F3-GARDEN',mode)['path']
 assert any('LIFT' in i for i in path) if mode else any('PLAZA-STAIR' in i for i in path)
 assert route(graph,'F3-NA-311','F3-GARDEN',mode)
for wing in ['NAC','SAC']:
 for j in ['1A','1B','2A','2B']:
  ids=[f'F{f}-{wing}-LIFT-{j}' for f in (1,2,3)]
  assert route(graph,ids[0],ids[2],True)['path']==ids
print('Passed anchor, room, lift, gallery access and garden checks.')
from route import adjacency
from collections import deque
for mode in [False,True]:
 adj=adjacency(graph,mode)
 for wing,who in [('NAC','FEMALE'),('SAC','MALE')]:
  lounge='F1-'+who+'-LOUNGE'
  for private in ['F1-'+wing+'-WC-2','F1-PRAYER-'+wing]:
   door='DOOR-'+private
   assert {v for v,_ in adj[door]}=={private,lounge}
   path=route(graph,'F1-INFO-DESK',private,mode)['path']
   assert path[-4:]==['DOOR-'+lounge,lounge,door,private]
   # Remove the public lounge door. Only the lounge and its two en suites remain reachable.
   seen={private};q=deque([private])
   while q:
    for v,_ in adj[q.popleft()]:
     if v!='DOOR-'+lounge and v not in seen:seen.add(v);q.append(v)
   assert len(seen)==5 and lounge in seen
for f in [2,3]:
 tree=ET.parse(("NSU-Floor2-aligned.svg" if f==2 else f"floor{f}.svg"))
 byid={item.get('id'):item for item in tree.iter() if item.get('id')}
 for rid,r in byid.items():
  if rid.startswith(f'F{f}-') and rid.split('-')[1] in ('NAC','SAC') and (rid.split('-')[2].isdigit() or '-WC-' in rid):
   door=byid['DOOR-'+rid];side=door.get('data-side')
   lo,span=('y','height') if side in ('E','W') else ('x','width')
   dist=float(door.get('data-'+lo))-float(r.get(lo))
   if rid not in ('F2-NAC-211','F3-NAC-311'):
    assert 4<min(dist,float(r.get(span))-dist)<=8.001,rid
   else:assert float(door.get('data-x'))==376
print('Passed lounge isolation tests in both modes and upper-floor door offsets.')
