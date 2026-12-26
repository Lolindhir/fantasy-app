#!/usr/bin/env node
// CP8.18: 7-round draft, floor pricing and contract termination; derived from CP8.17. Frozen CP8.1/CP7e kernel, actual weekly roster/debt carried to next pre-draft deadline.
// Source hashes verified by cp8_mechanics.read; CP8.1 untouched. No live writer.
import {SOURCES,read,buildKernel,patchCore,VARIANTS} from './cp8_mechanics.mjs';
import {createHash} from 'node:crypto';
const assert=(x,m)=>{if(!x)throw Error(m)};
const mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
const hash=(...args)=>{let h=2166136261;for(const c of args.join('|'))h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;return (h+.5)/4294967296};
const gauss=(...a)=>Math.sqrt(-2*Math.log(hash(...a,1)))*Math.cos(2*Math.PI*hash(...a,2));
const FIX={QB:2,RB:2,WR:2,TE:2,K:1},flex=['RB','WR','TE'];
const rate=n=>[.5,.3,.15,.05][Math.min(n,3)];
const excess=(pay,cut,cap)=>Math.max(0,pay+cut-cap);
function penalty(pay,cut,cap,high){const e=excess(pay,cut,cap);return {delta:Math.max(0,e-high),high:Math.max(high,e)}}
const configs=Object.fromEntries([
 ['C5',[3,3,3,4,5],false,true],
 ['N5',[3,3,3,4,5],true,true],
 ['N7',[3,3,3,4,4,5,5],true,true],
 ['N7free',[3,3,3,4,4,5,5],true,false]
].map(([id,terms,floorMode,pen])=>[id,{...VARIANTS['A-50'],factor:.9,cut:true,pen,awareFA:true,terms,uTerm:3,floorMode}]));
const profiles={base:{q:false,activity:false,patience:0},patient:{q:false,activity:false,patience:1},mixed:{q:false,activity:false,patience:1,mixed:true},mixedActive:{q:false,activity:true,patience:1,mixed:true},swap:{q:false,activity:false,patience:1},skill:{q:true,activity:false,patience:1},active:{q:false,activity:true,patience:1},both:{q:true,activity:true,patience:1}};
const option=(p,scout,known)=>p.year<=3?.4*(4-p.year)*Math.max(0,scout-.5*known):0;
const patience=(t,profile)=>profile.patience*(profile.mixed?[.35,.35,1,1,1.65,1.65][t.id]:1);
function selects(ids,w,metric){const out=[],used=new Set();for(const [p,n] of Object.entries(FIX)){for(const id of ids.filter(id=>w.get(id).pos===p&&metric(id)>0).sort((a,b)=>metric(b)-metric(a)||a.localeCompare(b)).slice(0,n)){out.push(id);used.add(id)}}out.push(...ids.filter(id=>flex.includes(w.get(id).pos)&&!used.has(id)&&metric(id)>0).sort((a,b)=>metric(b)-metric(a)||a.localeCompare(b)).slice(0,4));return out}
function weekly(ctx){
 const {w,nw,ts,seed,Y,cap,cfg,profile,salaryFor,used,tenure,drop,sign,book,debts}=ctx;
 const W=14,ids=[...w.values()].filter(p=>p.active).map(p=>p.id),obs=new Map(ids.map(id=>[id,0])),inj=new Map(ids.map(id=>[id,false]));
 const out=ts.map(t=>({team:t.id,pts:0,adds:0,cuts:0,revisions:0,added:new Set(),peak:Math.max(0,used(t.players)/cap-1),peakTotal:0}));
 const available=new Map(),weeklyPoints=new Map(),owner=new Map(ts.flatMap(t=>t.players.map(id=>[id,t.id])));
 const check=(t,wk)=>t.id===5&&profile.activity?wk>=2&&wk<=13:[4,8,12].includes(wk);
 for(let wk=1;wk<=W;wk++){
  for(const id of ids){const p=w.get(id),actual=nw.get(id)?.realized??0;const hurt=inj.get(id)?hash(seed,Y,id,wk,'continue')<.65:hash(seed,Y,id,wk,'hurt')<.05;inj.set(id,hurt);const ok=!hurt&&wk!==5+Math.floor(hash(seed,Y,id,'bye')*8);available.set(id,ok);weeklyPoints.set(id,ok?Math.max(0,actual+(.45*actual+2.5)*gauss(seed,Y,id,wk,'points')):0)}
  for(const t of [...ts].sort((a,b)=>out[a.id].pts-out[b.id].pts||a.id-b.id)){
   const r=out[t.id],sigma=t.id===5&&profile.q?.75:3;
   const estimate=id=>(4*w.get(id).known+obs.get(id))/(4+wk-1);
   const v=new Map(ids.map(id=>[id,Math.max(0,estimate(id)+sigma*gauss(seed,Y,t.id,id,wk,'estimate'))]));
   if(check(t,wk)){
    const open=ids.filter(id=>!owner.has(id)&&available.get(id)).sort((a,b)=>v.get(b)-v.get(a)||a.localeCompare(b)).slice(0,40);
    let best=null;const before=used(t.players),old=debts(t.id),hw=ctx.high[t.id];
    for(const id of open){
     const outgoing=t.players.length<50?[null,...t.players.filter(x=>w.get(x).pos===w.get(id).pos)]:t.players.filter(x=>w.get(x).pos===w.get(id).pos);
     for(const x of outgoing){if(!x&&t.players.length>=50)continue;const next=t.players.filter(a=>a!==x).concat(id),p=used(next),d=x&&cfg.cut?Math.round(salaryFor(x)*rate(tenure.get(x)??0)):0;
      const newPenalty=cfg.pen?Math.round((cfg.penScale??1)*penalty(p,old.cut+d,cap,hw).delta):0;
      // Forward-looking but deliberately simple agent preference: a salary dollar and a debt dollar
      // have separate marginal utility costs. This heuristic does not determine future roster performance.
      const cost=.08*(p-before)/1e6+.20*(d+newPenalty)/1e6;
      const opt=id=>option(w.get(id),Math.max(0,w.get(id).scout+sigma*gauss(seed,Y,t.id,id,'option')),v.get(id));
      const gain=v.get(id)-(x?v.get(x):6)-.65-cost+patience(t,profile)*(opt(id)-(x?opt(x):0));
      if(gain>0&&(!best||gain>best.gain))best={id,x,gain};
     }
    }
    if(best){if(best.x){if(r.added.has(best.x))r.revisions++;drop(t,best.x,'weekly',ctx.events,cap);owner.delete(best.x);r.cuts++;ctx.replacements.push({team:t.id,out:best.x,in:best.id})}t.players.push(best.id);sign(best.id,t);owner.set(best.id,t.id);r.adds++;r.added.add(best.id);book(t,cap,'weekly');ctx.waiverAdds.push({team:t.id,id:best.id,price:salaryFor(best.id),round:w.get(best.id).draftRound??0,age:w.get(best.id).year});ctx.waiverOrigin.set(best.id,{team:t.id,year:Y,price:salaryFor(best.id)});}
   }
   const actualIds=selects(t.players,w,id=>available.get(id)?v.get(id):0);
   r.pts+=actualIds.reduce((s,id)=>s+weeklyPoints.get(id),0);
   const d=debts(t.id);r.peak=Math.max(r.peak,used(t.players)/cap-1);r.peakTotal=Math.max(r.peakTotal,(used(t.players)+d.cut+d.pen)/cap-1);
  }
  for(const id of ids)obs.set(id,obs.get(id)+weeklyPoints.get(id));
 }
 return out.map(({added,pts,...r})=>({...r,ppg:pts/W}));
}
function integrate(sources,cfg,profileName){
 const profile=profiles[profileName];let s=buildKernel(sources.cp7e,cfg)(cfg,profileName==='swap',Infinity,true).toString();
 const rep=(a,b)=>{assert(s.split(a).length===2,'anchor '+a);s=s.replace(a,b)};
 rep('const draftOrigin=new Map(),cohort=', 'let post=false;const firstExit=new Map(),waiverOrigin=new Map();let contractCuts=[];const tenure=new Map(ts.flatMap(t=>t.players.map(id=>[id,0]))),high=Array(6).fill(0);const draftOrigin=new Map(),cohort=');
 rep('const obligation=(t,y=Y)=>debt.filter(d=>d.owner===t.id&&d.year===y).reduce((a,d)=>a+d.amount,0);','const obligation=(t,y=Y)=>debt.filter(d=>d.owner===t.id&&d.year===(y===Y&&post?Y+1:y)).reduce((a,d)=>a+d.amount,0);const debts=owner=>({cut:debt.filter(d=>d.owner===owner&&d.year===Y+1&&d.reason!=="penalty").reduce((s,d)=>s+d.amount,0),pen:debt.filter(d=>d.owner===owner&&d.year===Y+1&&d.reason==="penalty").reduce((s,d)=>s+d.amount,0)});function book(t,cap,reason){if(!post||!CFG.pen)return;const d=debts(t.id),q=PEN(used(t.players),d.cut,cap,high[t.id]);high[t.id]=q.high;if(q.delta&&!(CFG.draftGrace&&reason==="draft"))debt.push({owner:t.id,id:null,year:Y+1,amount:Math.round((CFG.penScale??1)*q.delta),reason:"penalty"}); }');
 rep('cohort.set(id,{owner:t.id,since:Y});};','cohort.set(id,{owner:t.id,since:Y});tenure.set(id,0);};');
 rep('if(s0||CFG.dead==="none"||(CFG.dead==="rookie"&&c.kind!=="rookie"))return {annual:a,now:0,futureDebt:0,dead:{},activeAfterCut:null};','if(CFG.cut){const amount=Math.round(a*RATE(tenure.get(id)??0));return {annual:a,now:amount,futureDebt:0,dead:{[post?Y+1:Y]:amount},activeAfterCut:null};}return {annual:a,now:0,futureDebt:0,dead:{},activeAfterCut:null};');
 // The legacy quote body becomes unreachable, intentionally preserved as provenance.
 rep('ledger.delete(id);cohort.delete(id);for(const [y,v]','ledger.delete(id);cohort.delete(id);tenure.delete(id);for(const [y,v]');
 rep('Y=2027+k;perceived=new Map();','Y=2027+k;post=false;perceived=new Map();');
 rep('const events=[],trades=[],fa=[],draftEvents=[];','const events=[],trades=[],fa=[],draftEvents=[];const brought=ts.map(t=>({cut:debt.filter(d=>d.owner===t.id&&d.year===Y&&d.reason!=="penalty").reduce((s,d)=>s+d.amount,0),pen:debt.filter(d=>d.owner===t.id&&d.year===Y&&d.reason==="penalty").reduce((s,d)=>s+d.amount,0)}));');
 // No future rookie prices enter the frozen market cap. Deadline before draft.
 const start=s.indexOf('const rook=newRookies('),end=s.indexOf('const cap=worldCap(w,',start),stop=s.indexOf('\nconst opening=',end);
 assert(start>=0&&end>start&&stop>end,'draft block');let draft=s.slice(start,end),capLine=s.slice(end,stop);
 // prior ranking used post-deadline both for rookie draft + FA; unchanged order.
 const rankStart=draft.indexOf('const sorted=');const rankStop=draft.indexOf('const order=',rankStart);
 const rank=draft.slice(rankStart,rankStop);draft=draft.slice(0,rankStart)+draft.slice(rankStop);
 draft=draft.replace('trim(t,prevCap,events);}','trim(t,cap,events);book(t,cap,"draft");}');
 s=s.slice(0,start)+rank+capLine+s.slice(stop);
 rep('cohort.set(id,{owner:t.id,since:Y});}assert(sb','cohort.set(id,{owner:t.id,since:Y});tenure.set(id,0);}assert(sb');
 rep('if(legal){ // optional common five-round FA window, reverse prior index as proxy (real S0 uses All-Time order).','if(legal){post=true;debt=debt.filter(d=>d.year>Y);high.fill(0);for(const t of ts)for(const id of t.players)tenure.set(id,(tenure.get(id)??0)+1);\n'+draft+' // optional common five-round FA window: reverse prior index proxy.');
 rep('if(!s0&&after>cap)continue;','');
 rep('fa.push({team:t.id,id:best.p.id,before,after:due(t),burden:due(t)-before,cap});','book(t,cap,"fa");fa.push({team:t.id,id:best.p.id,before,after:due(t),burden:due(t)-before,cap});');
 rep(`return c.kind==='rookie'?Math.max(annual(c,y,.25),rnd(prevCap*pct(w.get(id).year+y-Y))):annual(c,y,.25);`,'return c.kind==="rookie"&&w.get(id).initial?Math.max(annual(c,y,.25),rnd(prevCap*pct(w.get(id).year+y-Y))):annual(c,y,.25);');
 rep('const rook=newRookies(w,seed,k+1,30,prevCap);','const rook=newRookies(w,seed,k+1,60,prevCap);for(const id of [...rook.draftable,...rook.undrafted]){const p=w.get(id);if(CFG.floorMode)p.price=Math.max(rnd(prevCap*pct(1)),rnd(prevCap*dpct(p.nflRank,80)));p.rookieBase=p.price;p.rookieTerm=CFG.uTerm;p.terminated=false;p.floorMode=CFG.floorMode;p.performancePrice=rnd(pct(1)*prevCap);}');
 rep('pool=new Set(rook.draftable);','pool=new Set([...rook.draftable,...rook.undrafted]);');
 rep('for(let rd=0;rd<5;rd++)for(const [pi,ti] of order.entries())','for(let rd=0;rd<CFG.terms.length;rd++)for(const [pi,ti] of order.entries())');

 rep('p.draftRound=rd+1;p.draftOverall=overall;','p.draftRound=rd+1;p.draftOverall=overall;p.rookieTerm=CFG.terms[rd];');
 rep('const rookie=p.year<=3&&p.rookieBase!=null;','const rookie=p.year<=(p.rookieTerm??3)&&p.rookieBase!=null&&(!CFG.floorMode||p.initial||(p.draftRound!=null&&!p.terminated));');
 rep('c.draftRound=p.draftRound??null;if(!fixed&&!rookie)c.end=Y;','c.draftRound=p.draftRound??null;if(rookie&&!p.initial)c.end=c.start+p.rookieTerm-1;if(!fixed&&!rookie)c.end=Y;');
 rep('draftOrigin.set(p.id,{owner:t.id,year:Y});','draftOrigin.set(p.id,{owner:t.id,year:Y,round:rd+1,salary:salaryFor(p.id)});');
 rep('const val=(ids,t)=>','const opt=(id,t)=>OPT(w.get(id),view(t).get(id).scout,view(t).get(id).known)*PATIENCE(t,PROFILE);const val=(ids,t)=>');
 rep('-wt[2]*used(ids)/1e6;','-wt[2]*used(ids)/1e6+ids.reduce((sum,id)=>sum+opt(id,t),0);');
 rep('const loss=Math.max(0,l0-pline(rest,t).score);','const loss=Math.max(0,l0-pline(rest,t).score)+opt(id,t);');
 rep('const loss=Math.max(0,l0-pline(ids,t).score),score=','const loss=Math.max(0,l0-pline(ids,t).score)+Math.max(0,opt(id,t)-opt(p.id,t)),score=');
 rep('const events=[],trades=[],fa=[],draftEvents=[];','const events=[],trades=[],fa=[],draftEvents=[],replacements=[],waiverAdds=[],waiverSales=[];contractCuts=[];');
 rep('function drop(t,id,reason,events,cap){','function drop(t,id,reason,events,cap){markExit(id,t.id,reason.startsWith("NFL-exit")?"NFL-exit":reason);waiverOrigin.delete(id);');
 rep('netRelief:before-due(t),cap});}','netRelief:before-due(t),cap});const p=w.get(id);if(CFG.floorMode&&!p.initial&&p.active&&p.draftRound!=null&&!p.terminated&&p.year<=p.rookieTerm){p.terminated=true;const floor=Math.round(p.rookieBase*(1+.25*(p.year-1)));p.price=Math.max(floor,p.performancePrice??floor);assert(p.price>=q.annual&&p.price>=floor,"cut floor");contractCuts.push({id,team:t.id,round:p.draftRound,age:p.year,term:p.rookieTerm,before:q.annual,after:p.price,floor,shadow:p.performancePrice});}}');
 rep('if(c.end<Y){t.players=t.players.filter(x=>x!==id);','if(c.end<Y){markExit(id,t.id,"NFL-exit");t.players=t.players.filter(x=>x!==id);');
 rep('seller.players=sx;buyer.players=bx;','for(const [id,t] of [[a,seller],[b,buyer]]){const o=waiverOrigin.get(id);if(o&&o.team===t.id){waiverSales.push({id,seller:t.id,acquired:o.year,acquisitionPrice:o.price,tradeSalary:salaryFor(id),round:w.get(id).draftRound??0});waiverOrigin.delete(id)}}markExit(a,seller.id,"trade");markExit(b,buyer.id,"trade");seller.players=sx;buyer.players=bx;');
 rep('let Y=2027;','let Y=2027;function markExit(id,team,reason){const o=draftOrigin.get(id);if(o&&o.owner===team&&!firstExit.has(id))firstExit.set(id,reason)}');

 rep('seasonalDevelopment(nextWorld,seed,k+1);','seasonalDevelopment(nextWorld,seed,k+1);\nconst weekly=legal?WEEKLY({w,nw:nextWorld,ts,seed,Y,cap,cfg:CFG,profile:PROFILE,salaryFor,used,tenure,drop,sign,book,debts,high,events,replacements,waiverOrigin,waiverAdds}):null;');
 rep('years.push({nw:KEEPWORLD?nextWorld:undefined,year:Y,careerHash,','years.push({year:Y,careerHash,brought,weekly,replacements,waiverAdds,waiverSales,contractCuts,rookieRows:(()=>{return [...draftOrigin].filter(([id,o])=>Y-o.year<6).map(([id,o])=>({id,round:o.round,age:Y-o.year+1,owner:o.owner,held:owners().get(id)===o.owner&&!firstExit.has(id),active:nextWorld.get(id).active,exit:firstExit.get(id)??null,price:salaryFor(id),salary:o.salary,term:w.get(id).rookieTerm}))})(),marketRows:(()=>{const o=owners();return [...w.values()].filter(p=>!p.initial&&p.year<=6&&p.active).map(p=>{const held=o.has(p.id),price=salaryFor(p.id);const floor=p.year<=p.rookieTerm?Math.round(p.rookieBase*(1+.25*(p.year-1))):null;const fixed=floor!=null&&(!CFG.floorMode||p.draftRound!=null&&!p.terminated);if(fixed)assert(Math.abs(price-floor)<=1,"fixed rookie price "+p.id);else if(floor!=null)assert(Math.abs(price-Math.max(floor,p.performancePrice??0))<=1,"performance floor "+p.id);if(held&&fixed)assert(ledger.get(p.id).end===Y-p.year+p.rookieTerm,"contract vintage "+p.id);if(held&&!fixed)assert(ledger.get(p.id).kind==="veteran","performance contract "+p.id);return {id:p.id,round:p.draftRound??0,age:p.year,term:p.rookieTerm,fixed,floor,terminated:p.terminated,price,shadow:p.performancePrice??null,known:p.known,prior:p.h.at(-1),held,owner:o.get(p.id)??null}})})(),payroll:ts.map(t=>used(t.players)),carry:ts.map(t=>debts(t.id)),cohorts:[1,2,3].map(age=>{const es=[...draftOrigin].filter(([id,o])=>Y-o.year===age);return {age,n:es.length,kept:es.filter(([id,o])=>cohort.get(id)?.owner===o.owner&&cohort.get(id)?.since===o.year).length}}),');
 // Avoid misleading "end index": sports use actual weekly score; end stock is next-year ex-post only.
 rep('prevRanks=end.map(t=>t.index);','prevRanks=weekly?weekly.map(t=>t.ppg):end.map(t=>t.index);');
 if(cfg.awareFA)rep('const gain=val(ids,t)-oldVal;','const gain=val(ids,t)-oldVal-(CFG.pen?.20*Math.round((CFG.penScale??1)*PEN(used(ids),debts(t.id).cut,cap,high[t.id]).delta)/1e6:0);');
 const evaluator=new Function('CFG','SWAP','SKILLEND','KEEPWORLD','RATE','PEN','WEEKLY','PROFILE','OPT','PATIENCE','return ('+s+')')(cfg,profileName==='swap',Infinity,false,rate,penalty,weekly,profile,option,patience);
 return evaluator;
}
function stress(){
 const samples=[];for(const peak of [100,110,150,210]){let h=0,pen=0;for(const pay of [90,peak,90,Math.min(peak,110)]){const a=penalty(pay,0,100,h);pen+=a.delta;h=a.high;}samples.push({peak,pen,afterResale:90+pen,requiredPayrollAtDeadline:100-pen,debtOnlyImpossible:pen>100})}
 assert(samples[2].pen===50&&samples[3].debtOnlyImpossible,'stress');assert(rate(0)===.5&&rate(3)===.05,'tenure');
 return samples;
}
function run(seed,years,id,profile){const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)])),cfg=configs[id];assert(cfg&&profiles[profile],'config');
 const f=integrate(sources,cfg,profile);let core=patchCore(sources.core,cfg);
 // Freeze generated contracts at signing minimum; initial archive remains legacy proxy.
 const patch=(a,b)=>{assert(core.split(a).length===2,'core anchor '+a);core=core.replace(a,b)};
 patch('if(p.year<=3&&p.rookieBase!=null){\n   p.price=Math.max(min,rnd(p.rookieBase*({1:1,2:1.25,3:1.5}[p.year])));\n  }else{','{');
 patch('p.price=Math.max(P,rnd(min+.5*P));','p.performancePrice=Math.max(P,rnd(min+.5*P));p.price=p.year<=(p.rookieTerm??3)&&p.rookieBase!=null?(p.initial?Math.max(min,rnd(p.rookieBase*(1+.25*(p.year-1)))):Math.max(Math.round(p.rookieBase*(1+.25*(p.year-1))),p.floorMode&&(p.draftRound==null||p.terminated)?p.performancePrice:0)):p.performancePrice;');
 patch("return c.kind==='rookie'?[1,1.25,1.5][age]:1+slope*age;","return c.kind==='rookie'?1+.25*age:1+slope*age;");
 const a=f(core,sources.csv,sources.probe,seed,years,30,50,[id],profiles[profile].q?5:-1,profiles[profile].q?'joint':'control')[0];
 for(let i=1;i<a.years.length;i++){const p=a.years[i-1],y=a.years[i];assert(JSON.stringify(p.carry)===JSON.stringify(y.brought),'carry mismatch '+y.year)}
 return {schema:'cp8.18-draft-floor-v1',id,profile,seed,years,legal:a.legal,initial:a.initialState.map(t=>t.index),stress:stress(),rows:a.years.map(y=>({year:y.year,careerHash:y.careerHash,cap:y.cap,legal:y.legal,deadline:y.deadline.map(t=>({team:t.team,used:t.used,dead:t.dead,roster:t.roster,legal:t.legal})),brought:y.brought,carry:y.carry,weekly:y.weekly,cohorts:y.cohorts,rookieRows:y.rookieRows,marketRows:y.marketRows,waiverAdds:y.waiverAdds,waiverSales:y.waiverSales,contractCuts:y.contractCuts,replacements:y.replacements,payroll:y.payroll,rosters:y.end.map(t=>t.roster),stock:y.end.map(t=>t.outcome.score),retention:y.retention,trades:y.trades,cuts:y.events.filter(e=>e.deadNow!==undefined).map(e=>({team:e.team,id:e.id,reason:e.reason,salary:e.salary,deadNow:e.deadNow,netRelief:e.netRelief})),fa:y.fa.length}))};
}
const [seed='11',years='10',id='N7',profile='mixed']=process.argv.slice(2);
console.log(JSON.stringify(run(+seed,+years,id,profile)));
