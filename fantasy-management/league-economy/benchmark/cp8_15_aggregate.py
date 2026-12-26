import os,json,statistics as st,glob,hashlib
M=['S0-50','A-50','A-50-cut','A-50-pen']; P=['base','swap','skill','active','both']; S=[11,29,47,83,101]
def mean(v):
 v=list(v);return round(st.mean(v),3) if v else None
def load(path):
 try:return json.load(open(path))
 except (ValueError,FileNotFoundError):return None
runs={(s,m,p):v for s in S for m in M for p in P if (v:=load(f'runs/{s}_{m}_{p}.json'))}
aware50={s:v for s in S if (v:=load(f'aware50/{s}.json'))}
aware={s:v for s in S if (v:=load(f'aware/{s}.json'))}
sensitivity={s:v for s in S if (v:=load(f'sensitivity/{s}.json'))}
def yr(a):return [r for r in a['rows'] if r['weekly'] is not None]
def rel(r):return r['weekly'][5]['ppg']-st.mean(x['ppg'] for x in r['weekly'][:5])
def sumDebt(r,k):return sum(x[k] for x in r['carry'])
def eco(a):
 rows=[r for x in a for r in yr(x)]
 # Entire league counts per season, all team-level ratios equally weighted.
 return dict(paths=len(a),full=sum(x['legal'] for x in a),playedSeasons=len(rows),failures=[{'seed':x['seed'],'profile':x['profile'],'year':x['rows'][-1]['year'],'teams':[dict(t,excess=t['used']-x['rows'][-1]['cap']) for t in x['rows'][-1]['deadline'] if not t['legal']]} for x in a if not x['legal']],
 roster=mean(n for r in rows for n in r['rosters']),ppg=mean(x['ppg'] for r in rows for x in r['weekly']),
 cutDebtPct=mean(100*x['cut']/r['cap'] for r in rows for x in r['carry']),penDebtPct=mean(100*x['pen']/r['cap'] for r in rows for x in r['carry']),
 deadlineDebtPct=mean(100*x['dead']/r['cap'] for r in rows for x in r['deadline']),
 peakPayrollPct=mean(100*x['peak'] for r in rows for x in r['weekly']),peakTotalPct=mean(100*x['peakTotal'] for r in rows for x in r['weekly']),
 capCuts=mean(sum(c['reason']=='cap' for c in r['cuts']) for r in rows),capacityCuts=mean(sum(c['reason']=='capacity' for c in r['cuts']) for r in rows),weeklyCuts=mean(sum(c['reason']=='weekly' for c in r['cuts']) for r in rows),trades=mean(len(r['trades']) for r in rows),
 weeklyAdds=mean(x['adds'] for r in rows for x in r['weekly']),weeklyRevisions=mean(x['revisions'] for r in rows for x in r['weekly']),
 rookieKept={str(g):round(100*sum(c['kept'] for r in rows for c in r['cohorts'] if c['age']==g)/sum(c['n'] for r in rows for c in r['cohorts'] if c['age']==g),2) if sum(c['n'] for r in rows for c in r['cohorts'] if c['age']==g) else None for g in [1,2,3]})
def effects(m):
 per=[]
 for s in S:
  if not all((s,m,p) in runs for p in P):continue
  group={p:runs[s,m,p] for p in P};t={p:{r['year']:r for r in yr(x)} for p,x in group.items()}
  years=sorted(set.intersection(*(set(x) for x in t.values())))
  # Identical exogenous careers: no future info in weekly decisions; hash excludes draft salary and owner.
  for y in years:
   assert len(set(t[p][y]['careerHash'] for p in P))==1,(s,m,y,'career hash')
  series=[]
  for y in years:
   a,b,c,d,e=[t[p][y] for p in P]
   score=lambda r,i:r['weekly'][i]['ppg']
   series.append(dict(year=y,start=((score(a,0)-score(b,0))+(score(b,5)-score(a,5)))/2,skillLow=rel(c)-rel(a),skillHigh=rel(e)-rel(d),activityAvg=rel(d)-rel(a),activityHigh=rel(e)-rel(c),weeklyAddsBase=a['weekly'][5]['adds'],weeklyAddsActive=d['weekly'][5]['adds'],weeklyAddsSkill=c['weekly'][5]['adds'],weeklyAddsBoth=e['weekly'][5]['adds']))
  rec=dict(seed=s,full=all(x['legal'] for x in group.values()),commonYears=len(years),series=series)
  for label,l,h in [('early',2027,2031),('late',2032,2036)]:
   seq=[v for v in series if l<=v['year']<=h];rec[label]={k:mean(x[k] for x in seq) if len(seq)==5 else None for k in ['start','skillLow','skillHigh','activityAvg','activityHigh','weeklyAddsBase','weeklyAddsActive','weeklyAddsSkill','weeklyAddsBoth']}
  per.append(rec)
 totals={}
 for stage in ['early','late']:
  totals[stage]={k:{'mean':mean(a[stage][k] for a in per if a[stage][k] is not None),'n':sum(a[stage][k] is not None for a in per),'positive':sum(a[stage][k] is not None and a[stage][k]>0 for a in per)} for k in ['start','skillLow','skillHigh','activityAvg','activityHigh','weeklyAddsBase','weeklyAddsActive','weeklyAddsSkill','weeklyAddsBoth']}
 return {'seeds':per,'windows':totals}
data=dict(schema='cp8.15-integrated-summary-v1',expectedPaths=100,completedPaths=len(runs),sensitivityExpected=5,sensitivityCompleted=len(sensitivity),base={m:eco([x for (s,m0,p),x in runs.items() if m0==m and p=='base']) for m in M},profiles={m:{p:eco([x for (s,m0,p0),x in runs.items() if m0==m and p0==p]) for p in P} for m in M},effects={m:effects(m) for m in M},draftSensitivity=eco(list(sensitivity.values())),draftSensitivityPaired={str(s):{'main':eco([runs[s,'A-50-pen','base']]),'draftExempt':eco([x])} for s,x in sensitivity.items() if (s,'A-50-pen','base') in runs},stress=next(iter(runs.values()))['stress'] if runs else [])
# compact per-path/year audit sufficient to locate failures and check carry; full reproducible raw stdout not committed.
data['halfPenaltySensitivity']=eco(list(aware50.values()))
data['halfPenaltyPaired']={str(s):{'aware100':eco([aware[s]]),'aware50':eco([x])} for s,x in aware50.items() if s in aware}
data['awareSensitivity']=eco(list(aware.values()))
data['awareSensitivityPaired']={str(s):{'main':eco([runs[s,'A-50-pen','base']]),'awareFA':eco([x])} for s,x in aware.items() if (s,'A-50-pen','base') in runs}
# Paired base comparison on complete ten-year sets across all models.
complete=[s for s in S if all((s,m,'base') in runs and runs[s,m,'base']['legal'] for m in M)]
data['pairedCompleteBase']={'seeds':complete,'economy':{m:eco([runs[s,m,'base'] for s in complete]) for m in M}}
data['audit']=[dict(seed=s,model=m,profile=p,legal=x['legal'],years=[dict(year=r['year'],careerHash=r['careerHash'],cap=r['cap'],legal=r['legal'],carry=r['carry'],brought=r['brought'],deadlineUsed=[t['used'] for t in r['deadline']],deadlineDebt=[t['dead'] for t in r['deadline']],rosters=r['rosters'],focusPPG=r['weekly'][5]['ppg'] if r['weekly'] else None) for r in x['rows']]) for (s,m,p),x in sorted(runs.items())]
# same career hash per seed/year across paths, where comparable
for s in S:
 for year in range(2027,2037):
  h={r['careerHash'] for (s0,m,p),x in runs.items() if s0==s for r in yr(x) if r['year']==year};assert len(h)<=1,(s,year,h)
with open('aggregate.json','w') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'))
print('completed',len(runs),'sensitivity',len(sensitivity))
for k,v in data['base'].items():print(k,{key:v[key] for key in ['paths','full','roster','ppg','cutDebtPct','penDebtPct','deadlineDebtPct','peakPayrollPct','capCuts','capacityCuts','weeklyCuts','trades','rookieKept']})
for m,e in data['effects'].items():print(m,e['windows'])
print('sensitivity',data['draftSensitivity']);print('aware',data['awareSensitivity']);print('aware50',data['halfPenaltySensitivity'])
