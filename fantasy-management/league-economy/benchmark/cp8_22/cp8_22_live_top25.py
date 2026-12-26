#!/usr/bin/env python3
"""Read-only live ownership (26.12.2026), frozen completed W15 salary inputs. Research only."""
import sys,json,collections
from pathlib import Path
import gzip
BASE=Path(__file__).resolve().parent
OLD=BASE.parent/"cp8_20"
sys.argv=['s',str(OLD/'workspace_input.json')]; ns={};exec((OLD/'cp8_20_real_model.py').read_text().split('# Input parity')[0],ns);D,P,by=ns['D'],ns['P'],ns['by']; old=ns['dpct']; new=lambda r,n:.0025 if r is None else .003+.017*max(0,1-(r-1)/(n-1))**3.5
L=json.load(open(BASE/'latest_league_20261226.json')); O=json.load(open(BASE/'latest_cap_outlook_20261226.json'))
m=lambda x:round(x/1e6,2)
assert (L['final'],L['cap'],L['capProjected'])==(D['week'],D['cap'],D['capProjected'])
teams=[]
for t,o in zip(L['teams'],O['teams']):
 ids=set(t['roster']+t['reserve']+t['taxi']); assert ids=={x['PlayerID'] for x in o['roster']},(t['team'],ids^{x['PlayerID'] for x in o['roster']})
 rows=[]
 for q in o['roster']:
  i=q['PlayerID'];assert i in by and q['Salary']==by[i]['salary'] and q['SalaryProjected']==by[i]['projected']
  rows.append({'id':i,'name':by[i]['name'],'pos':by[i]['pos'],'salary':q['Salary'],'projected':q['SalaryProjected'],'reserve':i in t['reserve'],'taxi':i in t['taxi']})
 assert sum(sorted((r['salary'] for r in rows),reverse=True)[:20])==o['current']['Usage']
 assert sum(sorted((r['projected'] for r in rows),reverse=True)[:20])==o['projected']['Usage']
 teams.append({'id':t['id'],'team':t['team'],'rows':rows,'oldCurrent':o['current']['Usage'],'oldProjected':o['projected']['Usage'],'oldCurrentCuts':len(o['current']['Cuts']),'oldProjectedCuts':len(o['projected']['Cuts'])})
assert len(set(q['id'] for t in teams for q in t['rows']))==sum(len(t['rows']) for t in teams)==206
out={}
for year in (2026,2027,2028):
 ns['dpct']=new;p=ns['priced_players'](year);raw={i:ns['rnd'](50e6*((r['p3']*r['critical']/20)**1.5 if r['p3']*r['critical']/20<=1 else 1+1.5*(r['p3']*r['critical']/20-1))) for i,r in p.items()};rank=sorted(raw,key=lambda i:(-raw[i],i));assert all(raw[i]==p[i]['performance'] for i in rank[:150]);cap=round(sum(raw[i] for i in rank[:150])/6);cap20=round(sum(raw[i] for i in rank[:120])/6)
 capeff=round(sum(sorted([r['price'] for r in p.values()],reverse=True)[:120])/6)
 ns['dpct']=old;oldp=ns['priced_players'](year);oldcap=ns['market']({i:r['price'] for i,r in oldp.items()})
 ts=[]
 for t in teams:
  rows=[{**a,**p[a['id']]} for a in t['rows']]
  a=ns['deadline'](rows,cap);stress=ns['deadline'](rows,cap,pen=ns['rnd'](cap*.10))
  olda=ns['deadline']([{**q,**oldp[q['id']]} for q in t['rows']],oldcap)
  mid=ns['deadline'](rows,cap20)
  top150=set(rank[:150]);t150=[r for r in rows if r['id'] in top150]
  ts.append({**{k:v for k,v in t.items() if k!='rows'},'n':len(rows),'regular':sum(not r['reserve'] for r in rows),'IR':sum(r['reserve'] for r in rows),'payroll':a['initialPayroll'],'space':cap-a['initialPayroll'],'outlook':a,'stress10':stress,'oldReformSpace':oldcap-olda['initialPayroll'],'oldReformCuts':len(olda['cuts']),'top20PerfCapSpace':cap20-a['initialPayroll'],'top20PerfCapCuts':len(mid['cuts']),'top150Count':len(t150),'top150Salary':sum(r['price'] for r in t150),'otherSalary':sum(r['price'] for r in rows)-sum(r['price'] for r in t150),'fixedCount':sum(r['fixed'] for r in rows),'rows':rows})
 out[str(year)]={'cap':cap,'cap20':cap20,'capEff20':capeff,'oldReformCap':oldcap,'teams':ts}
json.dump({'source':{'leagueBlob':'444f1402cf2b93dd304fcdf31c3275dcf158bd29','outlookBlob':'c25d3c2130ef04c3d4e3f997742ba39f5be58331','finalScoredWeek':15,'valuationSource':D['sourceRefs']['valuation'],'historicalAnchors':D['anchors']},'scenarios':out},open(BASE/'cp8_22_live_top25.json','w'),indent=2,ensure_ascii=False)
for year,s in out.items():
 print('YEAR',year,'cap',m(s['cap']),'top20',m(s['cap20']),'old cap',m(s['oldReformCap']))
 for t in s['teams']:
  print(t['team'],'N',t['n'],'IR',t['IR'],'oldCurrent',m(D['cap']-t['oldCurrent']),'oldProjected',m(D['capProjected']-t['oldProjected']),'oldReformSpace',m(t['oldReformSpace']),'oldReformCuts',t['oldReformCuts'],'top20',m(t['top20PerfCapSpace']),'top20cuts',t['top20PerfCapCuts'],'newfull',m(t['payroll']),'newspace',m(t['space']),'cuts',len(t['outlook']['cuts']),'after',m(t['outlook']['afterResetSpace']),'stress10',len(t['stress10']['cuts']),'top150',t['top150Count'], 'others',m(t['otherSalary']),'fixed',t['fixedCount'])
  if year=='2027':print('  ',[(r['name'],m(r['salary'])) for r in t['outlook']['cuts']])
  if year=='2027':print('  rookie examples',[(r['name'],m(r['projected']),m(r['price']),m(r['performance'])) for r in sorted(t['rows'],key=lambda x:-x['price']) if r['fixed']][:4])
