#!/usr/bin/env python3
"""CP8.18 paired economics and waiver diagnostic, no production writer."""
import collections as C,json,pathlib,statistics as st,sys
root=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'runs')
runs=[json.loads(p.read_text()) for p in sorted(root.glob('*.json'))];assert runs
def avg(x):return round(st.mean(x),5) if x else None
def med(x):return round(st.median(x),5) if x else None
def pct(x,y):return round(100*x/y,4) if y else None
def ret(rows):
    a=[p for y in rows for p in y['rookieRows']]
    out={}
    for age in range(1,7):
        out[age]={}
        for rd in range(1,8):
            x=[p for p in a if p['age']==age and p['round']==rd]
            if x:out[age][rd]={'n':len(x),'pct':pct(sum(p['held'] for p in x),len(x)),'firstExit':dict(C.Counter(p['exit'] or 'not-released' for p in x))}
    return out
def metrics(rows):
    if not rows:return {}
    w=[p for y in rows for p in y['weekly']];tr=[t for y in rows for t in y['trades']];c=[t for y in rows for t in y['cuts']]
    adds=[a for y in rows for a in y['waiverAdds']];sales=[a for y in rows for a in y['waiverSales']];contract=[a for y in rows for a in y['contractCuts']]
    r=[v for y in rows for v in y['rosters']]
    return {'years':len(rows),'roster':avg(r),'full50':pct(r.count(50),len(r)),'ppg':avg([p['ppg'] for p in w]),
    'focusPPG':avg([y['weekly'][5]['ppg'] for y in rows]),'focusRelative':avg([y['weekly'][5]['ppg']-st.mean(p['ppg'] for p in y['weekly'][:5]) for y in rows]),
    'focusWaiverAdds':sum(a['team']==5 for a in adds)/len(rows),'focusWaiverSales':sum(a['seller']==5 for a in sales)/len(rows),
    'spread':avg([max(p['ppg'] for p in y['weekly'])-min(p['ppg'] for p in y['weekly']) for y in rows]),
    'payrollPeak':avg([100*p['peak'] for p in w]),'cap':avg([y['cap'] for y in rows]),'payrollPct':avg([100*p/y['cap'] for y in rows for p in y['payroll']]),
    'cutDebtPct':avg([t['cut']*100/y['cap'] for y in rows for t in y['carry']]),'penDebtPct':avg([t['pen']*100/y['cap'] for y in rows for t in y['carry']]),'deadlineDebtPct':avg([t['dead']*100/y['cap'] for y in rows for t in y['deadline']]),
    'capCuts':avg([sum(c['reason']=='cap' for c in y['cuts']) for y in rows]),'capacityCuts':avg([sum(c['reason']=='capacity' for c in y['cuts']) for y in rows]),'weeklyCuts':avg([sum(c['reason']=='weekly' for c in y['cuts']) for y in rows]),
    'trades':len(tr)/len(rows),'tradeRelief':avg([t['sellerRelief'] for t in tr]),'buyerBurden':avg([t['buyerBurden'] for t in tr]),'grossCut':avg([t['salary'] for t in c]),'cutDebt':avg([t['deadNow'] for t in c]),'netCut':avg([t['netRelief'] for t in c]),
    'waiverAdds':len(adds)/len(rows),'udfaWaiverAdds':sum(a['round']==0 and a['age']<=3 for a in adds)/len(rows),'waiverSales':len(sales),'udfaWaiverSales':sum(a['round']==0 for a in sales),'contractCuts':len(contract),'contractCutIncreasedPrice':sum(a['after']>a['before'] for a in contract),'contractCutMedianRaise':med([a['after']-a['before'] for a in contract if a['after']>a['before']]),
    'heldUndrafted1to3':avg([sum(p['held'] and p['round']==0 and p['age']<=3 for p in y['marketRows'])/6 for y in rows]),'heldLong4to5':avg([sum(p['held'] and p['round']>=4 and 4<=p['age']<=5 for p in y['marketRows'])/6 for y in rows]),'retention':ret(rows)}
def market(rows):
    a=[p for y in rows for p in y['marketRows']]
    out={}
    for rd in (0,1,4,5,6,7):
        out[rd]={}
        for age in (1,2,3,4,5):
            out[rd][age]={}
            for th in [0,10]:
                x=[p for p in a if p['age']==age and p['round']==rd and p['prior']>=th]
                held=[p for p in x if p['held']]
                def group(v):
                    return {'n':len(v),'medianSalary':med([p['price'] for p in v]),'medianShadow':med([p['shadow'] for p in v if p['shadow'] is not None]),'medianFloor':med([p['floor'] for p in v if p['floor'] is not None]),'fixed':sum(p['fixed'] for p in v)}
                out[rd][age][th]={'all':group(x),'held':group(held),'heldPct':pct(len(held),len(x))}
    return out
audit=C.Counter();hashes={};by=C.defaultdict(list);fail=[]
for r in runs:
    assert r['schema']=='cp8.18-draft-floor-v1'
    key=r['id']+'-'+r['profile'];by[key].append(r);rows=r['rows']
    assert r['legal']==(len(rows)==10 and all(y['legal'] for y in rows))
    for i,y in enumerate(rows):
        audit['years']+=1
        assert hashes.setdefault((r['seed'],y['year']),y['careerHash'])==y['careerHash']
        if i:assert rows[i-1]['carry']==y['brought'];audit['teamCarry']+=6
        assert y['legal']==all(t['legal'] for t in y['deadline'])
        for t in y['deadline']:
            assert not t['legal'] or t['used']<=y['cap'];audit['deadline']+=1
        assert all(0<=v<=50 for v in y['rosters'])
        for c in y['cuts']:
            assert c['salary']-c['deadNow']==c['netRelief'];audit['cuts']+=1
        for t in y['trades']:
            assert t['sellerRelief']==t['buyerBurden'];audit['trades']+=1
        for p in y['marketRows']:
            if p['fixed']:assert p['price']==p['floor'];audit['fixed']+=1
            elif p['floor'] is not None:assert abs(p['price']-max(p['floor'],p['shadow'] or 0))<=1;audit['floor']+=1
            else:assert p['price']==p['shadow'];audit['performance']+=1
        for p in y['contractCuts']:
            assert p['after']>=p['before'] and p['after']>=p['floor'];audit['contractCuts']+=1
        if not y['legal']:fail.append({'id':key,'seed':r['seed'],'year':y['year'],'cap':y['cap'],'teams':[t for t in y['deadline'] if not t['legal']]})
groups={};seeds=[]
for k,rs in sorted(by.items()):
    rows=[y for r in rs for y in r['rows'] if y['legal']]
    groups[k]={'n':len(rs),'full':sum(r['legal'] for r in rs),'metrics':metrics(rows),'market':market(rows)}
    for r in rs:
        valid=[y for y in r['rows'] if y['legal']];a={'id':k,'seed':r['seed'],'legal':r['legal']}
        for win,rr in [('early',valid[:5]),('all',valid),('late',valid[5:])]:
            m=metrics(rr)
            if not m:continue
            a[win]={x:m[x] for x in ('years','roster','ppg','focusRelative','focusWaiverAdds','focusWaiverSales','capCuts','weeklyCuts','deadlineDebtPct','payrollPeak','waiverAdds','heldUndrafted1to3','waiverSales')}
            for age in [3,4,5]:
                for rd in [3,4,5,6,7]:
                    a[win][f'r{rd}y{age}']=m['retention'][age].get(rd,{}).get('pct')
        seeds.append(a)
paired={}
for left,right in [('N5-mixed','C5-mixed'),('N7-mixed','N5-mixed'),('N7-mixed','N7free-mixed'),('N7-mixedActive','N7-mixed'),('N7free-mixedActive','N7free-mixed'),('C5-mixedActive','C5-mixed')]:
    a={r['seed']:r for r in seeds if r['id']==left};b={r['seed']:r for r in seeds if r['id']==right}
    both=sorted(a.keys()&b.keys());paired[left+' minus '+right]={}
    for win in ('early','all','late'):
        d={}
        for metric in ('roster','ppg','focusRelative','focusWaiverAdds','focusWaiverSales','capCuts','deadlineDebtPct','payrollPeak','waiverAdds','heldUndrafted1to3','waiverSales','r4y4','r5y5','r6y5','r7y5'):
            vals=[]
            for i in both:
                if win not in a[i] or win not in b[i] or (win!='early' and not(a[i]['legal'] and b[i]['legal'])):continue
                x,y=a[i][win][metric],b[i][win][metric]
                if x is not None and y is not None:vals.append(x-y)
            d[metric]={'n':len(vals),'mean':avg(vals),'positive':sum(v>0 for v in vals),'negative':sum(v<0 for v in vals)}
        paired[left+' minus '+right][win]=d
print(json.dumps({'schema':'cp8.18-aggregate-v1','paths':len(runs),'full':sum(r['legal'] for r in runs),'audit':dict(audit),'groups':groups,'paired':paired,'failures':fail,'seeds':seeds},separators=(',',':')))
