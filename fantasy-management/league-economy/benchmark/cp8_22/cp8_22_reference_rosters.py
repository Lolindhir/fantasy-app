#!/usr/bin/env python3
"""Same-cap archetype comparison; no roster prescription or dynamic equilibrium."""
import sys,json,statistics,collections
from pathlib import Path
BASE=Path(__file__).resolve().parent; OLD=BASE.parent/'cp8_20'
sys.argv=['s',str(OLD/'workspace_input.json')]; ns={};exec((OLD/'cp8_20_real_model.py').read_text().split('# Input parity')[0],ns);D,P,A=ns['D'],ns['P'],ns['ANCH'];ns['dpct']=lambda r,n:.0025 if r is None else .003+.017*max(0,1-(r-1)/(n-1))**3.5
p=ns['priced_players'](2027); price={i:r['price'] for i,r in p.items()}; cap20=ns['market']({i:r['performance'] for i,r in p.items()},1);cap25=round(sum(sorted((r['performance'] for r in p.values()),reverse=True)[:150])/6)
top=set(sorted(price,key=lambda i:(-price[i],i))[:120]); owned={q['id'] for t in D['teams'] for q in t['roster']}
reserve=[price[q['id']] for q in P if q['id'] in owned-top and p[q['id']]['base'] is None and p[q['id']]['age'] is not None and p[q['id']]['age']>=4 and q['pos']!='K']
rds=collections.defaultdict(list)
for q in P:
 f=q['fantasy'];d=q['draft']
 if f and f['year'] in (2025,2026):
  fp=ns['dpct'](f['pick'],42);np=ns['dpct'](d['nflRank'] or None,d['nNfl']) if d and d['year']==f['year'] else .0025
  rds[f['round']].append(.65*fp+.35*np)
for rd in (6,7):rds[rd]=[.65*ns['dpct'](i,42)+.35*.0025 for i in range((rd-1)*6+1,rd*6+1)]
rds[0]=[.0025]
pct={r:statistics.mean(x) for r,x in rds.items()}; high=[(1,1),(1,2),(1,3)]; solid=[(2,1),(2,3),(3,1),(3,2),(3,3)]; late=[(4,1),(4,3),(5,2),(5,4),(6,3),(7,4),(0,1),(0,2)]; late10=late+[(4,4),(7,5)]; late5=[late[i] for i in [0,2,4,5,6]]
veterans=sum(sorted((price[q['id']] for q in P if q['pos']!='K' and p[q['id']]['age'] is not None and p[q['id']]['age']>=4 and p[q['id']]['base'] is None),reverse=True)[:102])/6
kickers=sum(sorted((price[q['id']] for q in P if q['pos']=='K'),reverse=True)[:6])/6
result={'referenceVeterans':veterans,'kicker':kickers,'reserveMean':statistics.mean(reserve),'reserveCount':len(reserve),'roundMeans':pct,'scenarios':{}}
for cap in (cap25,cap20*1.15):
 rows=[]
 for n,h,l,b in [(30,high[:2],late5,0),(35,high,late,1),(40,high,late10,4),(45,high,late10,9)]:
  r=sum(pct[rd]*ns['STAFF'][age-1] for rd,age in h+solid+l)
  rookie=cap*r;other=b*statistics.mean(reserve);core=cap-rookie-other-kickers
  rows.append({'n':n,'veterans':17,'kicker':1,'high':h,'solid':solid,'late':l,'reserve':b,'rookieBudget':rookie,'reserveBudget':other,'coreBudget':core,'coreMean':core/17,'spaceIfReferenceCore':core-veterans})
 result['scenarios'][str(cap)]=rows
print(json.dumps(result,indent=2))
