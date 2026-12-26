#!/usr/bin/env python3
"""CP8.19: frozen real-roster deadline outlook; not a new league rule.
Usage: python cp8_19_auto_cut_outlook.py snapshot.json > results.json
No production data writer. All monetary values in fantasy dollars."""
import json,sys,math
from collections import Counter
s=json.load(open(sys.argv[1]))
rate=[50,30,15,5]
def charge(p,key): return (p[key]*rate[min(p['tenure'],3)]+50)//100
def simulate(team,key,cap,topn=None,debt=0,auto_fee=True,allow_final5=True):
    ids=team['roster'][:]
    def used():return sum(sorted((p[key] for p in ids),reverse=True)[:topn])
    auto=0;rows=[];before0=used();initial=before0+debt
    while ids and used()+debt+auto>cap:
        if len(ids)<6 and not allow_final5:break
        rank=6 if len(ids)>=6 else 1
        p=sorted(ids,key=lambda x:-x[key])[rank-1]
        before=used()+debt+auto;grossbefore=used()
        ids.remove(p);fee=charge(p,key) if auto_fee is True else ((charge(p,key)+1)//2 if auto_fee=='half' else 0);auto+=fee
        after=used()+debt+auto
        net=before-after
        rows.append(dict(id=p['id'],name=p['name'],rank=rank,salary=p[key],tenure=p['tenure'],rate=rate[min(p['tenure'],3)],newDead=fee,voluntaryFee=charge(p,key),grossRelief=grossbefore-used(),netRelief=net,before=before,after=after))
        assert net==grossbefore-used()-fee and (topn is not None or net>=0)
    final=used()+debt+auto
    return dict(cap=cap,initialPayroll=before0,preDebt=debt,initialUsed=initial,initialGap=max(0,initial-cap),cutCount=len(rows),cuts=rows,autoDebt=auto,remainingPayroll=used(),remainingRoster=len(ids),protectedFiveTouched=any(x['rank']==1 for x in rows),finalUsed=final,finalGap=max(0,final-cap),legalBeforeReset=final<=cap,resetDebt=debt+auto,waivedSameSet=sum(x['voluntaryFee'] for x in rows) if not auto_fee else 0)
out={'schema':'cp8.19-real-roster-auto-cut-v1','source':s['main'],'week':s['week'],'caps':{k:s[k] for k in ('cap','capProjected','priorA')},'teams':[]}
for t in s['teams']:
    a=simulate(t,'salary',s['cap'],topn=20,auto_fee=False,allow_final5=False)
    b=simulate(t,'projected',s['capProjected'],topn=20,auto_fee=False,allow_final5=False)
    assert a['initialPayroll']==t['officialCurrent'] and b['initialPayroll']==t['officialProjected']
    assert [r['id'] for r in a['cuts']]==t['officialC'] and [r['id'] for r in b['cuts']]==t['officialP']
    r={'team':t['team'],'id':t['id'],'held':len(t['roster']),'actualCurrent':a,'actualProjected':b,'worlds':{}}
    for name,key,cap,debts in [('currentFull','salary',s['cap'],{'zero':0}),('projectedFull','projected',s['capProjected'],{'zero':0,'historical':t['historicDebt']}),('oldPriceProxy','oldA',s['priorA'],{'zero':0,'historical':t['historicDebt'],'historicalPlus10':t['historicDebt']+round(s['priorA']*.1),'historicalPlus25':t['historicDebt']+round(s['priorA']*.25),'debtOnly105':round(s['priorA']*1.05)})]:
        r['worlds'][name]={label:{'ordinary':simulate(t,key,cap,debt=debt,auto_fee=True),'exempt':simulate(t,key,cap,debt=debt,auto_fee=False),'half':simulate(t,key,cap,debt=debt,auto_fee='half')} for label,debt in debts.items()}
    out['teams'].append(r)
print(json.dumps(out,ensure_ascii=False,separators=(',',':')))
