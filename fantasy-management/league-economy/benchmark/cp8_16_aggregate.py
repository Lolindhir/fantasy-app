#!/usr/bin/env python3
"""Aggregate CP8.16 raw Node paths; from benchmark: python cp8_16_aggregate.py ../runs > aggregate.json.
All retention denominators are completed-season observations, not survival extrapolation.
"""
import json,sys,statistics as st,collections as C,pathlib
root=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'runs')
runs=[json.loads(p.read_text()) for p in sorted(root.glob('*.json'))]
assert runs, 'no paths'
careers=json.loads(pathlib.Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else None
def avg(a):return round(st.mean(a),5) if a else None
def ratio(a,b):return round(a/b*100,4) if b else None
def counts(rs):
    active=[r for r in rs if r['active']]
    return dict(n=len(rs),held=sum(r['held'] for r in rs),pct=ratio(sum(r['held'] for r in rs),len(rs)),activeN=len(active),activeHeld=sum(r['held'] for r in active),activePct=ratio(sum(r['held'] for r in active),len(active)),firstExits=dict(C.Counter(r['exit'] or 'not-released' for r in rs)))
def summary(rows):
    if not rows:return {}
    rook=[r for y in rows for r in y['rookieRows']]
    # age 1=end of draft season, age 3=end of third season, age4=one season after contract.
    ret={str(a):{str(rd):counts([r for r in rook if r['age']==a and (r['round']==rd or rd=='all' or rd=='late' and r['round']>=3)]) for rd in [1,2,3,4,5,'late','all']} for a in range(1,5)}
    byTeam=[]
    for t in range(6):
        rt=[r for r in rook if r['owner']==t and r['age']==3 and r['round']>=3]
        byTeam.append(dict(team=t,roster=avg([y['rosters'][t] for y in rows]),ppg=avg([y['weekly'][t]['ppg'] for y in rows]),late3=counts(rt),payrollPct=avg([100*y['payroll'][t]/y['cap'] for y in rows]),penPct=avg([100*y['carry'][t]['pen']/y['cap'] for y in rows])))
    cuts=[c for y in rows for c in y['cuts']]
    trades=[t for y in rows for t in y['trades']]
    weeks=[w for y in rows for w in y['weekly']]
    replacements=[p for y in rows for p in y['replacements']]
    rookieRepl=[p for y in rows for p in y['replacements'] if any(r['id']==p['out'] and r['age']<=3 for r in y['rookieRows'])]
    roster=[r for y in rows for r in y['rosters']]
    d=[(t,y['cap']) for y in rows for t in y['deadline']]
    return dict(years=len(rows),roster=avg(roster),rosterMin=min(roster),rosterMax=max(roster),full50Pct=ratio(roster.count(50),len(roster)),ppg=avg([w['ppg'] for w in weeks]),spread=avg([max(w['ppg'] for w in y['weekly'])-min(w['ppg'] for w in y['weekly']) for y in rows]),
       capCuts=avg([sum(c['reason']=='cap' for c in y['cuts']) for y in rows]),capacityCuts=avg([sum(c['reason']=='capacity' for c in y['cuts']) for y in rows]),weeklyCuts=avg([sum(c['reason']=='weekly' for c in y['cuts']) for y in rows]),
       adds=avg([w['adds'] for w in weeks]),fa=avg([y['fa'] for y in rows]),trades=avg([len(y['trades']) for y in rows]),weeklyRookieReplacement=len(rookieRepl),weeklyReplacement=len(replacements),weeklyRookieReplacementPerYear=round(len(rookieRepl)/len(rows),4),
       cap=avg([y['cap'] for y in rows]),payrollPct=avg([100*p/y['cap'] for y in rows for p in y['payroll']]),payrollPeak=avg([100*w['peak'] for w in weeks]),
       deadlineDebtPct=avg([100*t['dead']/cap for t,cap in d]),cutPct=avg([100*t['cut']/y['cap'] for y in rows for t in y['carry']]),penPct=avg([100*t['pen']/y['cap'] for y in rows for t in y['carry']]),
       draftedSalaryShare=avg([100*sum(r['price'] for r in y['rookieRows'] if r['age']<=3 and r['owner']==t and r['held'])/y['payroll'][t] for y in rows for t in range(6) if y['payroll'][t]>0]),
       sellerTradeRelief=avg([t['sellerRelief'] for t in trades]),buyerTradeBurden=avg([t['buyerBurden'] for t in trades]),cutGross=avg([c['salary'] for c in cuts]),cutDebt=avg([c['deadNow'] for c in cuts]),cutNet=avg([c['netRelief'] for c in cuts]),byTeam=byTeam,retention=ret)
audit=C.Counter();hashes={};fail=[];groups=C.defaultdict(list);seeds=[];quality=C.defaultdict(lambda:C.defaultdict(list))
for r in runs:
    assert r['schema']=='cp8.16-rookie-v1'
    groups[(r['id'],r['profile'])].append(r)
    rr=r['rows'];assert r['legal']==(len(rr)==r['years'] and all(y['legal'] for y in rr))
    for i,y in enumerate(rr):
        audit['years']+=1
        key=(r['seed'],y['year'])
        assert hashes.setdefault(key,y['careerHash'])==y['careerHash'],('career',key)
        if careers is not None:
            c=careers[str(r['seed'])+'-'+str(y['year'])]
            assert c['hash']==y['careerHash'];audit['independentCareerReplayChecks']+=1
            if y['legal']:
                for rd in [3,4,5]:
                    cohort=sorted([o for o in y['rookieRows'] if o['age']==3 and o['round']==rd],key=lambda o:(-c['rookies'][o['id']]['realized'],o['id']))
                    if not cohort:continue
                    assert len(cohort)==6
                    for ix,o in enumerate(cohort):
                        quality[r['id']+'-'+r['profile']][['top','middle','bottom'][ix//2]].append(o)

        if i:
            assert rr[i-1]['carry']==y['brought'];audit['carryPairs']+=6
        for t in y['deadline']:
            assert not t['legal'] or t['used']<=y['cap'];assert t['dead']>=0;audit['deadlineChecks']+=1
        assert y['legal']==all(t['legal'] for t in y['deadline'])
        assert all(0<=n<=50 for n in y['rosters']);assert all(p>=0 for p in y['payroll'])
        assert all(d['cut']>=0 and d['pen']>=0 for d in y['carry'])
        for c in y['cuts']:
            if r['id']!='S0':
                assert c['salary']-c['deadNow']==c['netRelief'],(key,c)
                audit['cutIdentities']+=1
        for t in y['trades']:
            if r['id']!='S0':
                assert t['sellerRelief']==t['buyerBurden'];audit['tradeIdentities']+=1
        ids=set()
        for o in y['rookieRows']:
            assert o['id'] not in ids;ids.add(o['id'])
            if r['id']!='S0' and o['held'] and o['active'] and o['age']<=3:
                # dollar rounding half-up; compare within one dollar against original contract
                assert abs(o['price']-o['salary']*[1,1.25,1.5][o['age']-1])<=1,(key,o)
                audit['fixedRookieSalaryChecks']+=1
        if not y['legal']:
            fail.append(dict(id=r['id'],profile=r['profile'],seed=r['seed'],year=y['year'],cap=y['cap'],teams=[t for t in y['deadline'] if not t['legal']],brought=y['brought']))
    valid=[y for y in rr if y['legal']]
    seeds.append(dict(id=r['id'],profile=r['profile'],seed=r['seed'],legal=r['legal'],years=len(valid),early=summary(valid[:5]),late=summary(valid[5:]),all=summary(valid)))
# Full paths and common paired seed windows separately to expose survivor bias.
out={}
for (m,p),rs in sorted(groups.items()):
    rows=[y for r in rs for y in r['rows'] if y['legal']]
    out[m+'-'+p]=dict(paths=len(rs),full=sum(r['legal'] for r in rs),all=summary(rows),early=summary([y for y in rows if y['year']<=2031]),late=summary([y for y in rows if y['year']>2031]))
# Per-seed digest (avoids giant redundant full-profile data)
compact=[]
for x in seeds:
    v={k:x[k] for k in ['id','profile','seed','legal','years']}
    for win in ['early','late','all']:
        s=x[win]
        if s:v[win]={k:s[k] for k in ['years','roster','ppg','spread','capCuts','weeklyCuts','weeklyRookieReplacementPerYear','payrollPeak','deadlineDebtPct','penPct','draftedSalaryShare']};v[win]['late3']=s['retention']['3']['late'];v[win]['all4']=s['retention']['4']['all']
    compact.append(v)
paired={}
for left,right in [('P0.9-base','S0-base'),('P0.9-patient','S0-patient'),('P0.9-patient','P0.9-base'),('P0.95-patient','P0.9-patient'),('P1-patient','P0.95-patient'),('P0.95-base','P0.9-base'),('P1-base','P0.95-base'),('P0.95-mixed','P0.9-mixed'),('P1-mixed','P0.95-mixed')]:
    a={r['seed']:r for r in compact if r['id']+'-'+r['profile']==left}
    b={r['seed']:r for r in compact if r['id']+'-'+r['profile']==right}
    both=sorted(a.keys()&b.keys())
    if not both:continue
    paired[left+' minus '+right]={}
    for win in ['early','late','all']:
        # only fully observed paths for late or 10y, disclose matching count
        matched=[i for i in both if win in a[i] and win in b[i] and (a[i]['legal'] and b[i]['legal'] if win!='early' else a[i][win]['years']==b[i][win]['years']==5)]
        d={}
        for metric in ['roster','ppg','spread','capCuts','weeklyRookieReplacementPerYear','deadlineDebtPct','late3','all4']:
            vals=[]
            for i in matched:
                av,bv=a[i][win][metric],b[i][win][metric]
                if isinstance(av,dict):av,bv=av['pct'],bv['pct']
                if av is not None and bv is not None:vals.append(av-bv)
            d[metric]=dict(n=len(vals),mean=avg(vals),positive=sum(v>0 for v in vals),negative=sum(v<0 for v in vals),min=min(vals) if vals else None,max=max(vals) if vals else None)
        paired[left+' minus '+right][win]=d
if len(sys.argv)>3:
    pathlib.Path(sys.argv[3]).write_text(json.dumps(compact,separators=(',',':'))+'\n')
    compact=None
print(json.dumps(dict(schema='cp8.16-aggregate-v1',paths=len(runs),full=sum(r['legal'] for r in runs),audit=dict(audit),groups=out,failures=fail,seedDigest=compact,paired=paired,exPostQuality={k:{g:counts(rs) for g,rs in x.items()} for k,x in quality.items()}),separators=(',',':')))
