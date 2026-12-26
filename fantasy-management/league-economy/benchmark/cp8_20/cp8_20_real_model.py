#!/usr/bin/env python3
"""CP8.20 targeted frozen snapshot, research-only. python cp8_20_real_model.py INPUT OUTPUT.
No prediction, no active rules, no historical debt assigned; scenarios separately labelled.
CP8.4 curve/criticality parameters preserved; 42 picks horizontal stretch, no price reconstruction from projections.
"""
import json, sys, math
from collections import Counter
from pathlib import Path
D=json.load(open(sys.argv[1])); P=D['players']; by={p['id']:p for p in P}; C=D['cap']; CP=D['capProjected']; ANCH={int(y):v for y,v in D['anchors'].items()}
CURVES={'QB':[7.78,6.28,4.99,4.48,4.08,3.27,2.7,2.08,1.7,1.54,1.12,.58], 'RB':[11.56,7.95,7.23,6.77,5.67,5.12,4.3,3.94,3.42,3.07,2.76,2.61,2.29,2.15,1.9,1.39,.99,.94,.66,.41,.1,.01], 'WR':[10.61,8.85,6.64,6,5.32,4.65,3.76,3.48,3.01,2.81,2.75,2.58,2.4,2.35,2.07,1.77,1.51,1.37,1.23,1.19,1.02,.62,.56,.45,.41,.29,.12,.05,.05,.04], 'TE':[6.79,4.75,4.41,3.28,2.88,2.52,1.76,1.57,1.26,.92,.58,.37], 'K':[2.1,1.35,1.11,.69,.24,.11]}
TERMS=[3,3,3,4,4,5,5]; STAFF=[1,1.25,1.5,1.75,2]; RATES=[.50,.30,.15,.05]; CAPFACTOR=.9
rnd=lambda x:int(x+.5)
def pct_min(y): return .0025 if y<=1 else .003 if y==2 else .0035 if y==3 else .004 if y==4 else .0045 if y<=7 else .005
def dpct(r,n): return .0025 if r is None else .003+.032*max(0,1-(r-1)/(n-1))**3.5
def p3(h):
 h=[sum(x)/2 for x in h]; m=max([0]+h); b=len(h)-1-h[::-1].index(m); floor=m*[.17,.33,.5][b]; return sum(max(0,z,floor) for z in h)/3
def v1(h):
 q=p3(h)/20; return 0 if all(sum(x)==0 for x in h[-2:]) else round(50e6*(q*q if q<=1 else 1+2*(q-1)))
def market(price,factor=.9):return round(sum(sorted(price.values(),reverse=True)[:120])*factor/6)
def priced_players(year, retro=True, known_cut=True, historical_grid=False):
 # 2026 uses completed 2023–25 seasons. 2027/28 freeze 2024–26 W15 (2028 sensitivity only, no 2027 data).
 h={p['id']:p3(p['history'][:3] if year==2026 else p['history'][1:]) for p in P}; critical={}
 for pos,curve in CURVES.items():
  ps=sorted((p for p in P if p['pos']==pos),key=lambda p:(-h[p['id']],p['id']))
  for i,p in enumerate(ps):critical[p['id']]=.75+.5*min((curve[i] if i<len(curve) else 0)/8.4417,1)
 anchor=ANCH.get(year-1,C) # 2028 shadow freezes observed 2026 anchor rather than pretend 2027 exists
 rows={}
 for p in P:
  i=p['id']; q=h[i]*critical[i]/20; raw=rnd(50e6*(q**1.5 if q<=1 else 1+1.5*(q-1)))
  def perf(y):return max(raw,rnd(anchor*pct_min(y)+.5*raw))
  age=p['year27']+year-2027 if p['year27'] is not None else None
  f=p['fantasy']; d=p['draft']; # only 2025/26 qualify in transition (2024 founding FA draft not rookie draft)
  def calc(age):
   nonlocal f,d
   perfprice=perf(age); cls=year-age+1; floor=None; fixed=False; base=None; term=None; reason='Performance'
   if retro and cls in (2025,2026) and age>=1:
    term=TERMS[f['round']-1] if f and f['year']==cls else 3
    if age<=term:
     fp=dpct(f['pick'],f['n'] if historical_grid else 42) if f and f['year']==cls else None
     np=dpct(d['nflRank'] or None,d['nNfl']) if d and d['year']==cls else dpct(None,80)
     base=ANCH[cls-1]*(.65*fp+.35*np if fp is not None else np)
     floor=rnd(base*STAFF[age-1]); fixed=fp is not None and (not known_cut or not p['cutSinceDraft'])
     reason='Festvertrag' if fixed else 'Performance + Cut-Floor' if fp is not None else 'Performance + NFL-Floor'
   price=floor if fixed else max(perfprice,floor or 0)
   return {'price':price,'performance':perfprice,'floor':floor,'base':rnd(base) if base is not None else None,'term':term,'fixed':fixed,'reason':reason,'age':age}
  if age is None:
   # Unknown experience applies only to unowned players. Bound all admissible experience ages, constrained by prior nonzero performance.
   lowAge=1
   for idx,hh in enumerate(p['history']):
    if sum(hh)>0: lowAge=max(lowAge,year-(2023+idx)+1)
   cand=[calc(a) for a in range(max(1,lowAge),max(9,lowAge+1)+1)]; row=min(cand,key=lambda r:r['price']).copy(); row['age']=None; row['upper']=max(r['price'] for r in cand); row['reason']='Erfahrung nicht belegt (Preisintervall)'
  else:
   row=calc(age); row['upper']=row['price']
  row.update(p3=h[i],critical=critical[i]);rows[i]=row
 return rows

def debt_add(before,after,cap):return max(0,max(0,after-cap)-max(0,before-cap))
def deadline(rows,cap,dead=0,pen=0,topn=None):
 kept=sorted(rows,key=lambda r:(-r['price'],r['id'])); cuts=[]
 def used():return sum(r['price'] for r in (kept[:topn] if topn else kept))
 start=used()
 while used()+dead+pen>cap and kept:
  ix=5 if len(kept)>5 else 0
  if topn and len(kept)<=5: break # existing S0 fallback stops at five
  before=used(); r=kept.pop(ix); after=used(); cuts.append({'id':r['id'],'name':r['name'],'salary':r['price'],'fee':0,'relief':before-after,'remainingPayroll':after,'remainingBurden':after+dead+pen,'protectedFive':ix==0})
 return {'cuts':cuts,'initialPayroll':start,'dead':dead,'pen':pen,'remainingPayroll':used(),'remainingBurden':used()+dead+pen,'residual':max(0,used()+dead+pen-cap),'afterResetSpace':cap-used(),'kept':len(kept),'protectedFiveAffected':any(c['protectedFive'] for c in cuts),'maxRelief':start}

def scenario(year, retro, known_cut, historical_grid=False):
 price=priced_players(year,retro,known_cut,historical_grid); lo=market({i:r['price'] for i,r in price.items()}); hi=market({i:r['upper'] for i,r in price.items()});
 # Unknown experience ranges must not affect market cap; if they do, keep interval explicit and avoid a falsely exact cap.
 cap=lo; ts=[]
 for t in D['teams']:
  rows=[]; top20=set(r['id'] for r in sorted(t['roster'],key=lambda p:(-p['salary'],p['id']))[:20]);
  assert all(price[p['id']]['age'] is not None for p in t['roster'])
  for p in t['roster']:
   pp=by[p['id']]; r={**p,**price[p['id']], 'fantasy':pp['fantasy'], 'nfl':pp['draft'],'cutSinceDraft':pp['cutSinceDraft'],'countedCurrent':p['salary'] if p['id'] in top20 else 0};r['deltaCurrent']=r['price']-r['salary'];r['deltaProjected']=r['price']-r['projected']; r['cutFee']=rnd(r['price']*RATES[min(3,r['tenure'])]); rows.append(r)
  rows.sort(key=lambda r:(-r['price'],r['id'])); full=sum(p['salary'] for p in rows); fullProj=sum(p['projected'] for p in rows); used=sum(p['price'] for p in rows); nIR=sum(p['reserve'] for p in rows); regular=len(rows)-nIR; topProj=sum(sorted([p['projected'] for p in rows],reverse=True)[:20]);
  a=deadline(rows,cap); stress=deadline(rows,cap,pen=rnd(cap*.10)); extremes=deadline(rows,cap,pen=rnd(cap*1.05)); assert extremes['kept']==0 and extremes['residual']>0
  # Show a legal standalone voluntary cut with net relief versus exact auto-cut choice, not a normative recommendation.
  voluntary=[]; for_candidates=sorted(rows,key=lambda r:(-r['price']+r['cutFee'],r['id']))
  for r in [rows[0], for_candidates[0], min(rows,key=lambda r:r['price'])]:
   if r['id'] in [v['id'] for v in voluntary]:continue
   voluntary.append({'id':r['id'],'name':r['name'],'gross':r['price'],'fee':r['cutFee'],'net':r['price']-r['cutFee'],'remainingBurden':used-r['price']+r['cutFee'],'space':cap-used+r['price']-r['cutFee'],'regularFreed':not r['reserve']})
  # Market price and space if one mid-priced unowned player is acquired (use exact age/price or no scenario).
  ts.append({'id':t['id'],'team':t['team'],'roster':rows,'n':len(rows),'regular':regular,'IR':nIR,'formerTaxi':sum(p['taxi'] for p in rows),'roomSlots':50-regular,'currentTop20':t['officialCurrent'],'currentFull':full,'currentSpace':C-t['officialCurrent'],'projectedTop20':t['officialProjected'],'projectedFull':fullProj,'projectedSpace':CP-t['officialProjected'],'newFull':used,'newSpace':cap-used,'priceEffectCurrent':used-full,'countingEffectCurrent':full-t['officialCurrent'],'capEffectCurrent':cap-C,'priceEffectProjected':used-fullProj,'countingEffectProjected':fullProj-topProj,'capEffectProjected':cap-CP,'outlook':a,'stress10':stress,'extreme105':extremes,'voluntary':voluntary})
 return {'year':year,'retro':retro,'historicPreStartCutsTerminate':known_cut,'historicalGrid':historical_grid,'cap':cap,'capUpper':hi,'marketTop120':sorted(price,key=lambda i:(-price[i]['price'],i))[:120],'marketCutoff':sorted([r['price'] for r in price.values()],reverse=True)[119],'market':[{**{k:p[k] for k in ('id','name','pos','fantasy','draft')},**price[p['id']]} for p in P],'teams':ts}

# Input parity and ownership/slot invariants.
assert len(P)==len(by)==D['valuationCount']; assert len({p['id'] for t in D['teams'] for p in t['roster']})==206
for t in D['teams']:
 for p in t['roster']: assert p['salary']==by[p['id']]['salary'] and p['projected']==by[p['id']]['projected']
 assert sum(sorted((p['salary'] for p in t['roster']),reverse=True)[:20])==t['officialCurrent']
 assert sum(sorted((p['projected'] for p in t['roster']),reverse=True)[:20])==t['officialProjected']
for p in P:
 assert abs(v1(p['history'][:3])-p['salary'])<=2; assert abs(v1(p['history'][1:])-p['projected'])<=2
assert market({p['id']:p['salary'] for p in P})==C and market({p['id']:p['projected'] for p in P})==CP
curve=[{'pick':i,'round':(i-1)//6+1,'oldPct':dpct(i,30) if i<=30 else None,'pct':dpct(i,42),'fantasyComponent':rnd(C*dpct(i,42)),'maxStartSalary':rnd(C*(.65*dpct(i,42)+.35*dpct(1,80))),'minStartSalary':rnd(C*(.65*dpct(i,42)+.35*dpct(None,80))),'term':TERMS[(i-1)//6]} for i in range(1,43)]
assert abs(curve[0]['pct']-.035)<1e-12 and curve[-1]['pct']==.003 and all(a['pct']>b['pct'] for a,b in zip(curve,curve[1:]))
ledger=[]; high=0; debt=0; maxdebt=0
for before,after in [(90,120),(120,105),(105,115),(115,115),(115,90),(90,110)]:
 delta=debt_add(before,after,100); debt+=delta; high=max(high,max(0,after-100)); ledger.append({'before':before,'after':after,'newDebt':delta,'totalDebt':debt,'historicHighWater':high})
assert [r['newDebt'] for r in ledger]==[20,0,10,0,0,10] and debt==40
# Variants tested transparently; main selection can be changed after Commissioner review.
scenarios={f'{y}_{label}':scenario(y,retro,cuts,grid) for y in (2026,2027,2028) for label,retro,cuts,grid in [('retro_cut_42',True,True,False),('retro_intact_42',True,False,False),('retro_cut_30',True,True,True),('new_only',False,True,False)]}
# S0 and minimal reform: same prices/cap, only roster room differs. Relevant legacy deadline order with Top20.
s0=[]
for t in D['teams']:
 rr=[{**p,'price':p['salary']} for p in t['roster']];a=deadline(rr,C,topn=20); assert [r['id'] for r in a['cuts']]==t['officialC'];s0.append({'id':t['id'],'team':t['team'],'current':a,'projected':deadline([{**p,'price':p['projected']} for p in t['roster']],CP,topn=20)})
 assert [r['id'] for r in s0[-1]['projected']['cuts']]==t['officialP']
# Actual transaction bundle examples under frozen hypothetical prices (not history replay).
trade_examples=[]; histcuts=[]; sc=scenarios['2027_retro_cut_42']; price={p['id']:p['price'] for p in sc['market']}; cap=sc['cap']; used={t['id']:t['newFull'] for t in sc['teams']}; allowned={p['id']:t['id'] for t in sc['teams'] for p in t['roster']}
for t in D['transactions']:
 if t['season']!='2026':continue
 if t['type']=='trade':
  sides=[]
  for i in sorted(set(t['adds'].values())|set(t['drops'].values())):
   adds=[p for p,a in t['adds'].items() if a==i];drops=[p for p,a in t['drops'].items() if a==i];
   if not all(p in price for p in adds+drops):continue
   change=sum(price[p] for p in adds)-sum(price[p] for p in drops);sides.append({'team':i,'adds':[by[p]['name'] for p in adds],'drops':[by[p]['name'] for p in drops],'change':change,'rosterDelta':len(adds)-len(drops),'illustrativeNewOverDebtIfDeltaAppliedToSnapshot':debt_add(used[i],used[i]+change,cap)})
  if len(sides)>=2:trade_examples.append({'id':t['id'],'week':t['week'],'sides':sides,'picks':len(t['picks'])})
# two hypothetical trades per team from today's ownership, exact positions and payer–seller bundle, no market consent.
trade_options=[]
for a in sc['teams']:
 # choose actual buyer with most headroom; one illustrative player affordable by buyer at zero debts and open slot.
 for b in sorted((t for t in sc['teams'] if t['id']!=a['id']),key=lambda t:-t['newSpace']):
  cand=[p for p in a['roster'] if p['price']<=max(0,b['newSpace']) and b['roomSlots']>0 and not p['reserve']]
  if not cand:continue
  p=max(cand,key=lambda p:p['price']);trade_options.append({'seller':a['id'],'buyer':b['id'],'player':p['name'],'price':p['price'],'sellerSpaceAfter':a['newSpace']+p['price'],'buyerSpaceAfter':b['newSpace']-p['price'],'sellerDelta':-p['price'],'buyerDelta':p['price'],'newDebt':0,'slotsSeller':a['roomSlots']+1,'slotsBuyer':b['roomSlots']-1});break
 # if no affordable buyer, no fake deal; two-way possibilities in paper only conditional.
# Historical cuts repriced on frozen 2026 price world (partial coverage; first rookie cut uses intact salary).
# The historical events remain hypothetical; no retrospective obligations.
historic=[]
if len(sys.argv)>3:
 old=json.load(open(sys.argv[3])); cutprice={p['id']:p for p in scenarios['2026_retro_cut_42']['market']}; intactprice={p['id']:p for p in scenarios['2026_retro_intact_42']['market']}
 earliest={}
 for t in D['transactions']:
  if t['type']=='trade':continue
  for i in t['drops']:
   f=by.get(i,{}).get('fantasy')
   if f and t['at']>=f['at']:earliest[i]=min(earliest.get(i,t['at']),t['at'])
 for c in old['cuts']:
  pid=c['pid']; r=(intactprice if earliest.get(pid,c['at'])>=c['at'] else cutprice).get(pid)
  historic.append({**c,'newPriceLower':r['price'] if r else None,'newPriceUpper':r['upper'] if r else None,'newDeadLower':rnd(r['price']*c['rate']) if r else None,'newDeadUpper':rnd(r['upper']*c['rate']) if r else None})
output={'schema':'cp8.20-real-model-v1','source':{k:D[k] for k in ('main','asOf','week','currentWeek','cap','capProjected','sourceRefs','anchors')},'validation':{'salaryV1Current':len(P),'salaryV1Projected':len(P),'s0ExactCurrentProjectedTeamTotalsAndAutoCutIDs':6,'uniqueOwned':206,'curveEndpoints':True,'ledger':True,'extremeAllCut':True},'curve':curve,'ledger':ledger,'scenarios':scenarios,'s0':s0,'tradeExamples':trade_examples,'tradeOptions':trade_options,'historicReprice':historic}
json.dump(output,open(sys.argv[2],'w'),ensure_ascii=False,separators=(',',':'))
for k,v in scenarios.items():print(k,round(v['cap']/1e6,3),round(v['capUpper']/1e6,3),[(t['team'],round(t['newSpace']/1e6,1),len(t['outlook']['cuts'])) for t in v['teams']])
