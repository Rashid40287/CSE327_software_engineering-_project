"""Run python route.py F1-INFO-DESK F3-NA-311 [--step-free]."""
import json,sys,heapq
from pathlib import Path
from collections import defaultdict
def adjacency(graph,step_free=False):
 adj=defaultdict(list)
 for e in graph['edges']:
  if step_free and not e['step_free']:continue
  a,b=e['source'],e['target']
  adj[a].append((b,e['weight']));adj[b].append((a,e['weight']))
 return adj
def dijkstra(adj,start):
 costs={start:0};prev={};queue=[(0,start)]
 while queue:
  cost,u=heapq.heappop(queue)
  if cost>costs[u]:continue
  for v,w in adj[u]:
   if cost+w<costs.get(v,float('inf')):
    costs[v]=cost+w;prev[v]=u;heapq.heappush(queue,(costs[v],v))
 return costs,prev
def route(graph,start,end,step_free=False):
 aliases=graph.get('aliases',{})
 start,end=aliases.get(start,start),aliases.get(end,end)
 adj=adjacency(graph,step_free)
 if start not in adj or end not in adj:return None
 costs,prev=dijkstra(adj,start)
 if end not in costs:return None
 path=[end]
 while path[-1]!=start:path.append(prev[path[-1]])
 return {'cost':round(costs[end],4),'path':path[::-1]}
if __name__=='__main__':
 g=json.loads(Path(__file__).with_name('nav_graph.json').read_text())
 print(json.dumps(route(g,sys.argv[1],sys.argv[2],'--step-free' in sys.argv),indent=2))
