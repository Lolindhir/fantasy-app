#!/usr/bin/env python3
"""Frozen W1-15 participation replay; pre-2026 performance prices / test rookie contracts.
Independent synthetic portfolios, not simultaneous legal league allocation or predictions.
"""
import json,sys,random,statistics as st,collections as C,math
from pathlib import Path
import gzip
BASE=Path(__file__).resolve().parent
OLD=BASE.parent/"cp8_20"
sys.argv=['s',str(OLD/'workspace_input.json')]; ns={};exec((OLD/'cp8_20_real_model.py').read_text().split('# Input parity')[0],ns);D,P,by=ns['D'],ns['P'],ns['by'];ns['dpct']=lambda r,n:.0025 if r is None else .003+.017*max(0,1-(r-1)/(n-1))**3.5
p=ns['priced_players'](2026); price={i:r['price'] for i,r in p.items()}; perf={i:r['performance'] for i,r in p.items()}; rank=sorted(p,key=lambda i:(-perf[i],i)); top150=set(rank[:150]);top120=set(rank[:120]); cap=round(sum(perf[i] for i in rank[:150])/6); cap20=round(sum(perf[i] for i in rank[:120])/6)
base=BASE; inputs=json.load(gzip.open(BASE/'weekly_inputs.json.gz','rt')); schedule=inputs['schedule']; game={w:set(t for ww,a,b in schedule if w==ww for t in (a,b)) for w in range(1,16)}
weeks=inputs['weeks']; assert all(not d['err'] and all(k in d for k in ('snaps','rosters','inj','points')) for d in weeks)
# mapping & participation. Nonzero scores demonstrate participation even if snaps missing. A bye must be established by week roster / last known team; unknown is separate.
player_week={}
for q in P:
 i=q['id'];cid=q['canon'];pos=q['pos'];v=[]
 for d in weeks:
  w=d['w']; sn=[s for s in d['snaps'] if s[0]==cid]; rr=[r for r in d['rosters'] if r[0]==cid]; inj=[x for x in d['inj'] if x[0]==cid]; pt=[x for x in d['points'] if x[0]==cid]
  point=pt[0][2] if pt and pt[0][1]=='final' else None; proj=pt[0][3] if pt and pt[0][4]=='available' else None
  playing=any((s[2] or 0)>0 if pos!='K' else sum(x or 0 for x in s[2:])>0 for s in sn) or (point is not None and point!=0)
  teams={r[1] for r in rr if r[2] not in ('CUT','RET') and r[1]} or {s[1] for s in sn if s[1]} or {x[1] for x in inj if x[1]}
  # Weekly NFL roster data omits bye teams. Infer a bye only from same unique
  # prior and later observed team, and schedule proof that the team did not play.
  if not teams:
   def team_on(dd):
    return {r[1] for r in dd['rosters'] if r[0]==cid and r[2] not in ('CUT','RET') and r[1]} or {r[1] for r in dd['snaps'] if r[0]==cid and r[1]}
   prev=next((tt for dd in reversed(weeks[:w-1]) if len(tt:=team_on(dd))==1),set())
   nxt=next((tt for dd in weeks[w:] if len(tt:=team_on(dd))==1),set())
   if prev==nxt and len(prev)==1 and not (prev&game[w]):teams=prev
  bye=bool(teams) and not any(t in game[w] for t in teams)
  injury=any(x[2]=='Out' and x[3] and 'not injury' not in x[3].lower() and 'rest' not in x[3].lower() for x in inj)
  reserve=any(r[2]=='RES' and r[3]=='R01' for r in rr)
  state='played' if playing else 'bye' if bye else 'injury_report' if injury else 'reserve_R01' if reserve else 'other_absent' if teams else 'unknown'
  if playing: assert point is not None,(q['name'],w,sn,pt)
  v.append((state,point if point is not None else 0,proj))
 player_week[i]=v
print('top150 state counts',C.Counter(x[0] for i in sorted(top150) for x in player_week[i]),file=sys.stderr)
# Sample independently from rank pools, without conditioning on results. All roster positions fixed ex ante.
poslist=['QB','RB','WR','TE','K']
rng=random.Random(1344)
def pool(ids):return {pos:[i for i in rank if i in ids and by[i]['pos']==pos] for pos in poslist}
# Week-one NFL participation eligibility: exclude known retired / no current roster.
# Keep injured/reserve and exempt players; no future injury/point selection.
start_eligible={i for i in rank if any(x[0]==by[i]['canon'] and x[2] in ('ACT','INA','RES','DEV','EXE') for x in weeks[0]['rosters'])}
p150=pool(top150&start_eligible);p120=pool(top120&start_eligible)
# Candidates for depth: known experience, not top150, nonzero historical performance or a 2025/26 rookie mechanism,
# and affordable <=9M. Excludes purely unobserved, zero-history non-rookies.
depth=set(i for i in rank[150:] if p[i]['age'] is not None and 0<price[i]<=9e6 and (p[i]['base'] is not None or p[i]['p3']>0))
dp=pool(depth&start_eligible)
def sample_pos(pl,quota):return [i for pos,k in zip(poslist,quota) for i in rng.sample(pl[pos],k)]
def weighted_sample(pl,quota):
 out=[]
 for pos,k in zip(poslist,quota):
  cand=pl[pos]
  # higher ex-ante performance or rookie mechanism improves odds; expensive players are not automatically favored.
  w=[max(1e6,perf[i])**.6*(1.35 if p[i]['base'] is not None else 1) for i in cand]
  for _ in range(k):
   ix=rng.choices(range(len(cand)),weights=w,k=1)[0];out.append(cand[ix]); w[ix]=0
 return out
# evaluate max filled slots; best ball picks highest scorers among actual participants.
def lineup(rows,w,mode):
 per={pos:[] for pos in poslist}
 for i in rows:
  s,pt,pr=player_week[i][w]
  if s=='played':per[by[i]['pos']].append((pt,pr if pr is not None else -1e6,i))
 key=0 if mode=='best' else 1
 for pos in poslist:per[pos].sort(key=lambda x:(-x[key],x[2]))
 selected=[]; missing=0;miss_k=0
 for pos,n in zip(poslist,(2,2,2,2,1)):
  a=per[pos][:n];selected+=a;per[pos]=per[pos][n:]
  if pos=='K':miss_k=n-len(a)
  else:missing+=n-len(a)
 flex=sorted(per['RB']+per['WR']+per['TE'],key=lambda x:(-x[key],x[2]))[:4];selected+=flex;missing+=4-len(flex)
 return missing,miss_k,sum(x[0] for x in selected)
def calc(rows):
 misses=[];km=[];pts=[];preg=[];act=[];aus=C.Counter()
 for w in range(15):
  a,b,s=lineup(rows,w,'best');misses.append(a);km.append(b);pts.append(s);preg.append(lineup(rows,w,'projection')[2])
  states=C.Counter(player_week[i][w][0] for i in rows);aus.update(states);act.append(states['played'])
 return {'capUsed':sum(price[i] for i in rows),'players':len(rows),'rookie':sum(p[i]['base'] is not None for i in rows),'weeksMissing':sum(a+b>0 for a,b in zip(misses,km)),'weeksMissingNonK':sum(a>0 for a in misses),'weeksKM':sum(km),'missingSlots':sum(misses)+sum(km),'missingNonK':sum(misses),'hasNonKGap':any(misses),'hasGap':any(a+b>0 for a,b in zip(misses,km)),'minActive':min(act),'avgActive':st.mean(act),'best':st.mean(pts),'projection':st.mean(preg),'states':dict(aus),'weeklyBest':pts,'weeklyMissNonK':misses,'weeklyMissingK':km,'rows':rows}
variants=[
 ('25_top_1K',p150,(5,6,9,4,1),None,0,.99),
 ('25_top_2K',p150,(4,6,9,4,2),None,0,.99),
 ('30_20core_3pct',p120,(4,5,8,2,1),(1,2,3,3,1),.03,.94),
 ('35_20core_3pct',p120,(4,5,8,2,1),(1,4,5,4,1),.03,.94),
 ('35_20core_5pct',p120,(4,5,8,2,1),(1,4,5,4,1),.05,.92),
]
result={}
for label,pl,quota,dq,res,low in variants:
 out=[]; seen=set(); attempts=0
 while len(out)<500 and attempts<200000:
  attempts+=1;rows=sample_pos(pl,quota)
  if dq:rows+=weighted_sample(dp,dq)
  key=tuple(sorted(rows));used=sum(price[i] for i in rows)
  if key in seen or used>cap*(1-res) or used<cap*low:continue
  seen.add(key);out.append(calc(rows))
 print(label,'accepted',len(out),'attempts',attempts,file=sys.stderr)
 if not out:continue
 # Roster-week frequencies and mean weekly points. Best ball is oracle, projection still conditional on observed participation.
 avg=lambda k:st.mean(x[k] for x in out)
 d={k:avg(k) for k in ('capUsed','players','rookie','weeksMissing','weeksMissingNonK','weeksKM','missingSlots','missingNonK','hasNonKGap','hasGap','minActive','avgActive','best','projection')}
 d.update(n=len(out),attempts=attempts,headroom=cap-d['capUsed'],best_p10=st.quantiles([x['best'] for x in out],n=10)[0],best_p90=st.quantiles([x['best'] for x in out],n=10)[-1],
    aggregateStates=dict(sum((C.Counter(x['states']) for x in out),C.Counter())),
    weeklyGapNonK=[st.mean(x['weeklyMissNonK'][w]>0 for x in out) for w in range(15)],
    weeklyGapK=[st.mean(x['weeklyMissingK'][w]>0 for x in out) for w in range(15)],
    weeklyPoints=[st.mean(x['weeklyBest'][w] for x in out) for w in range(15)],
    portfolioBest=[x['best'] for x in out],portfolioProjection=[x['projection'] for x in out])
 # median-scoring sample, exact actual names and payroll for illustrative examples.
 ex=sorted(out,key=lambda a:a['best'])[len(out)//2];d['example']={k:v for k,v in ex.items() if k!='rows'};d['example']['players']=[{'name':by[i]['name'],'pos':by[i]['pos'],'salary':price[i]} for i in ex['rows']]
 result[label]=d
out={'cap25':cap,'cap20':cap20,'top150pos':dict(C.Counter(by[i]['pos'] for i in sorted(top150))),'top150states':dict(C.Counter(x[0] for i in sorted(top150) for x in player_week[i])),'top120pos':dict(C.Counter(by[i]['pos'] for i in sorted(top120))), 'results':result}
json.dump(out,open(base/'weekly_result.json','w'),indent=2)
