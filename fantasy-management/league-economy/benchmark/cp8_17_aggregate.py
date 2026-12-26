#!/usr/bin/env python3
"""Compare CP8.17 paths, 0.9 full-salary economics fixed. Run from benchmark."""
import collections as C,json,pathlib,statistics as st,sys
root=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'runs')
runs=[json.loads(p.read_text()) for p in sorted(root.glob('*.json'))]
assert runs
def avg(x):return round(st.mean(x),5) if x else None
def med(x):return round(st.median(x),5) if x else None
def pct(x,y):return round(x*100/y,4) if y else None
def retention(rows):
    a=[p for y in rows for p in y['rookieRows']]
    out={}
    for age in range(1,7):
        out[age]={}
        for rd in (1,2,3,4,5,'late'):
            x=[p for p in a if p['age']==age and (p['round']==rd or rd=='late' and p['round']>=4)]
            active=[p for p in x if p['active']]
            out[age][rd]={'n':len(x),'held':sum(p['held'] for p in x),'pct':pct(sum(p['held'] for p in x),len(x)),'activeN':len(active),'activePct':pct(sum(p['held'] for p in active),len(active)),'firstExit':dict(C.Counter(p['exit'] or 'not-released' for p in x))}
    return out
def metrics(rows):
    if not rows:return {}
    w=[p for y in rows for p in y['weekly']]
    tr=[t for y in rows for t in y['trades']]
    c=[t for y in rows for t in y['cuts']]
    return {'years':len(rows),'roster':avg([v for y in rows for v in y['rosters']]),'ppg':avg([p['ppg'] for p in w]),
    'spread':avg([max(p['ppg'] for p in y['weekly'])-min(p['ppg'] for p in y['weekly']) for y in rows]),
    'payrollPeak':avg([100*p['peak'] for p in w]),'cap':avg([y['cap'] for y in rows]),'payrollPct':avg([p*100/y['cap'] for y in rows for p in y['payroll']]),
    'cutDebtPct':avg([t['cut']*100/y['cap'] for y in rows for t in y['carry']]),'penDebtPct':avg([t['pen']*100/y['cap'] for y in rows for t in y['carry']]),'deadlineDebtPct':avg([t['dead']*100/y['cap'] for y in rows for t in y['deadline']]),
    'capCuts':avg([sum(c['reason']=='cap' for c in y['cuts']) for y in rows]),'weeklyCuts':avg([sum(c['reason']=='weekly' for c in y['cuts']) for y in rows]),'trades':len(tr)/len(rows),
    'tradeRelief':avg([t['sellerRelief'] for t in tr]),'buyerBurden':avg([t['buyerBurden'] for t in tr]),'grossCut':avg([t['salary'] for t in c]),'cutDebt':avg([t['deadNow'] for t in c]),'netCut':avg([t['netRelief'] for t in c]),
    'heldUndrafted1to3':avg([sum(p['held'] and p['round']==0 and p['age']<=3 for p in y['marketRows'])/6 for y in rows]),'heldLong4to5':avg([sum(p['held'] and p['round']>=4 and 4<=p['age']<=5 for p in y['marketRows'])/6 for y in rows]),
    'weeklyUndraftedReplacements':avg([sum(any(p['id']==r['in'] and p['round']==0 and p['age']<=3 for p in y['marketRows']) for r in y['replacements']) for y in rows]),'retention':retention(rows)}
def market(rows):
    a=[p for y in rows for p in y['marketRows'] if p['shadow'] is not None]
    out={}
    for rd in (0,4,5):
        out[rd]={}
        for age in (2,3,4,5,6):
            out[rd][age]={}
            for th in [0,8,10]:
                x=[p for p in a if p['age']==age and p['round']==rd and p['prior']>=th]
                held=[p for p in x if p['held']]
                def group(v):
                    return {'n':len(v),'medianSalary':med([p['price'] for p in v]),'medianShadow':med([p['shadow'] for p in v]),'medianRatio':med([p['price']/p['shadow'] for p in v if p['shadow']>0]),'medianDiscount':med([p['shadow']-p['price'] for p in v]),'meanKnown':avg([p['known'] for p in v])}
                out[rd][age][th]={'all':group(x),'held':group(held),'heldPct':pct(len(held),len(x))}
    return out
audit=C.Counter(); hashes={}; by=C.defaultdict(list); fail=[]
for r in runs:
    assert r['schema']=='cp8.17-terms-v1'
    by[r['id']].append(r);rows=r['rows']
    assert r['legal']==(len(rows)==10 and all(y['legal'] for y in rows))
    for i,y in enumerate(rows):
        audit['years']+=1
        assert hashes.setdefault((r['seed'],y['year']),y['careerHash'])==y['careerHash']
        if i:assert rows[i-1]['carry']==y['brought'];audit['teamCarry']+=6
        assert y['legal']==all(t['legal'] for t in y['deadline'])
        for t in y['deadline']:
            assert not t['legal'] or t['used']<=y['cap'];audit['deadline']+=1
        for c in y['cuts']:
            assert c['salary']-c['deadNow']==c['netRelief'];audit['cuts']+=1
        for t in y['trades']:
            assert t['sellerRelief']==t['buyerBurden'];audit['trades']+=1
        for p in y['rookieRows']:
            if p['held'] and p['active'] and p['age']<=p['term']:
                assert abs(p['price']-p['salary']*(1+.25*(p['age']-1)))<=1;audit['draftSalary']+=1
        for p in y['marketRows']:
            if p['age']>p['term']:
                assert p['price']==p['shadow'],(r['id'],p);audit['expiredMarketPrice']+=1
            if p['age']<=p['term']:audit['fixedMarketPriceInNode']+=1
        if not y['legal']:fail.append({'id':r['id'],'seed':r['seed'],'year':y['year'],'cap':y['cap'],'teams':[t for t in y['deadline'] if not t['legal']]})
groups={}; seeds=[]
for k,rs in sorted(by.items()):
    rows=[y for r in rs for y in r['rows'] if y['legal']]
    groups[k]={'n':len(rs),'full':sum(r['legal'] for r in rs),'metrics':metrics(rows),'market':market(rows)}
    for r in rs:
        valid=[y for y in r['rows'] if y['legal']]
        a={'id':k,'seed':r['seed'],'legal':r['legal']}
        for win,rr in [('early',valid[:5]),('all',valid),('late',valid[5:])]:
            m=metrics(rr)
            if not m:continue
            a[win]={x:m[x] for x in ('years','roster','ppg','spread','capCuts','weeklyCuts','deadlineDebtPct','heldUndrafted1to3','heldLong4to5','weeklyUndraftedReplacements')}
            for age in [3,4,5,6]:
                for rd in [4,5]:
                    a[win][f'r{rd}y{age}']=m['retention'][age][rd]['pct']
        seeds.append(a)
paired={}
for left,right in [('L33345-U3','B33333-U3'),('L33344-U3','B33333-U3'),('L33345-U3','L33344-U3'),('B33333-U1','B33333-U3'),('L33345-U1','L33345-U3')]:
    a={r['seed']:r for r in seeds if r['id']==left};b={r['seed']:r for r in seeds if r['id']==right}
    both=sorted(a.keys()&b.keys());paired[left+' minus '+right]={}
    for win in ('early','all','late'):
        d={}
        for metric in ('roster','ppg','spread','capCuts','deadlineDebtPct','heldUndrafted1to3','r4y4','r5y4','r5y5','r5y6'):
            vals=[]
            for i in both:
                if win not in a[i] or win not in b[i] or (win!='early' and not(a[i]['legal'] and b[i]['legal'])):continue
                x,y=a[i][win][metric],b[i][win][metric]
                if x is not None and y is not None:vals.append(x-y)
            d[metric]={'n':len(vals),'mean':avg(vals),'positive':sum(v>0 for v in vals),'negative':sum(v<0 for v in vals)}
        paired[left+' minus '+right][win]=d
print(json.dumps({'schema':'cp8.17-aggregate-v1','paths':len(runs),'full':sum(r['legal'] for r in runs),'audit':dict(audit),'groups':groups,'paired':paired,'failures':fail,'seeds':seeds},separators=(',',':')))
