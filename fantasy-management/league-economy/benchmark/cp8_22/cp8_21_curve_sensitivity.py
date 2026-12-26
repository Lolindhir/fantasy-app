#!/usr/bin/env python3
"""Read-only CP8.20 sensitivity; frozen historical roster world. No new rule decisions.
Run from this directory: python cp8_21_targeted_local.py > cp8_21_targeted_local.json
"""
import sys,json
from pathlib import Path
import gzip
BASE=Path(__file__).resolve().parent
OLD=BASE.parent/"cp8_20"
sys.argv=['cp8_20_real_model.py',str(OLD/'workspace_input.json')]
ns={}
exec((OLD/'cp8_20_real_model.py').read_text().split('# Input parity')[0],ns)
D,P,ANCH,old_dpct=ns['D'],ns['P'],ns['ANCH'],ns['dpct']
def curve(r,n,maximum=.02,exponent=3.5,low=.003,undrafted=.0025):
    return undrafted if r is None else low+(maximum-low)*max(0,1-(r-1)/(n-1))**exponent
def world(year,maximum,exponent,factor):
    ns['dpct']=lambda r,n:curve(r,n,maximum,exponent)
    p=ns['priced_players'](year); pm={i:r['price'] for i,r in p.items()}; pu={i:r['upper'] for i,r in p.items()}
    cap=ns['market'](pm,factor); assert cap==ns['market'](pu,factor)
    tr=[]
    for t in D['teams']:
        rows=[{**a,**p[a['id']]} for a in t['roster']]
        a=ns['deadline'](rows,cap); stress=ns['deadline'](rows,cap,pen=ns['rnd'](cap*.1))
        tr.append({'team':t['team'],'payroll':sum(r['price'] for r in rows),'rosterSize':len(rows),'space':cap-a['initialPayroll'],'regular':sum(not r['reserve'] for r in rows),'ir':sum(r['reserve'] for r in rows),'cuts':a['cuts'],'afterSpace':a['afterResetSpace'],'kept':a['kept'],'stress10Cuts':len(stress['cuts']),'currentSpace':D['cap']-t['officialCurrent'],'legacyProjectedSpace':D['capProjected']-t['officialProjected']})
    ranked=sorted(pm.values(),reverse=True)
    top={n:sum(ranked[:6*n])/6 for n in (13,16,18,20)}
    return {'cap':cap,'topN':top,'teams':tr,'max':maximum,'exponent':exponent,'factor':factor},p
sc={}; examples={}; draft={}; selected=['Jeremiyah Love','Carnell Tate','Ashton Jeanty','Colston Loveland','Tyler Warren','Chris Bell','Antonio Williams','Jaxson Dart','Jacory Croskey-Merritt','Omarion Hampton','Harrison Wallace III','Germie Bernard',"De'Zhaun Stribling"]
for maximum,exponent,label in [(.035,3.5,'original'),(.027,3.5,'moderate_2_7_pct'),(.0222,3.5,'strong_2_22_pct'),(.019,3.5,'half_1_9_pct'),(.02,3.5,'two_pct'),(.02,1,'linear_compare')]:
    for yr in (2026,2027,2028):
        for factor in ([.9,.95,1,1.05,1.1] if label!='linear_compare' else [1]):
            s,p=world(yr,maximum,exponent,factor)
            sc[f'{label}_{yr}_{factor}']=s
            if factor==1:
                examples[f'{label}_{yr}']=[{'name':q['name'],'fantasy':q['fantasy'],'draft':q['draft'],**p[q['id']]} for q in P if q['name'] in selected]
                if yr==2026:
                    picked=[q for q in P if q['fantasy'] and q['fantasy']['year']==2026]
                    per_rd=[sum(p[q['id']]['base'] for q in picked if q['fantasy']['round']==r)/6 for r in range(1,6)]
                    extra=sum(ANCH[2025]*(.65*curve(i,42,maximum,exponent)+.35*.0025) for i in range(31,43))/6
                    draft[label]={'5roundAvg':sum(per_rd),'roundAvg':per_rd,'last2UndraftedNFL':extra,'7roundAvg':sum(per_rd)+extra,'anchor':ANCH[2025],'7round_fraction':(sum(per_rd)+extra)/ANCH[2025]}
# Baseline parity against existing model.
baseline=json.load(gzip.open(OLD/'model_results.json.gz','rt'))['scenarios']['2027_retro_cut_42']; actual=sc['original_2027_0.9'];assert baseline['cap']==actual['cap']
assert all(a['newFull']==b['payroll'] and a['newSpace']==b['space'] and [r['id'] for r in a['outlook']['cuts']]==[r['id'] for r in b['cuts']] for a,b in zip(baseline['teams'],actual['teams']))
# All 42 curves, hypothetical NFL undrafted and NFL first position endpoints; historical 2026 cap as reference.
grid=[{'pick':i,'round':(i-1)//6+1,'oldPct':curve(i,42,.035),'newPct':curve(i,42),'linearPct':curve(i,42,.02,1),'newFantasyPrice':ANCH[2026]*curve(i,42),'newStartUDFA':ANCH[2026]*(.65*curve(i,42)+.35*.0025),'newStartNFL1':ANCH[2026]*(.65*curve(i,42)+.35*.02)} for i in range(1,43)]
assert abs(grid[0]['newPct']-.02)<1e-12 and grid[-1]['newPct']==.003 and all(a['newPct']>b['newPct'] for a,b in zip(grid,grid[1:]))
out={'source':{k:D[k] for k in ('asOf','week','currentWeek','cap','capProjected','main','anchors')},'scenarios':sc,'draft':draft,'examples':examples,'curve':grid}
print(json.dumps(out,ensure_ascii=False,indent=2))
