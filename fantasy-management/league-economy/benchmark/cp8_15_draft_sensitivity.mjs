#!/usr/bin/env node
// CP8.15 calibration sensitivity: draft exemption OR penalty-aware voluntary FA draft choice, one factor at a time. Frozen CP8.1/CP7e kernel, actual weekly roster/debt carried to next pre-draft deadline.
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
const configs={
 'S0-50':{...VARIANTS.S0,slots:50,taxi:false,cut:false,pen:false},
 'A-50':{...VARIANTS['A-50'],cut:false,pen:false},
 'A-50-cut':{...VARIANTS['A-50'],cut:true,pen:false},
 'A-50-pen':{...VARIANTS['A-50'],cut:true,pen:true,draftGrace:true}, 'A-50-pen-aware':{...VARIANTS['A-50'],cut:true,pen:true,awareFA:true}, 'A-50-pen-aware50':{...VARIANTS['A-50'],cut:true,pen:true,awareFA:true,penScale:.5}
};
const profiles={base:{q:false,activity:false},swap:{q:false,activity:false},skill:{q:true,activity:false},active:{q:false,activity:true},both:{q:true,activity:true}};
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
      const gain=v.get(id)-(x?v.get(x):6)-.65-cost;
      if(gain>0&&(!best||gain>best.gain))best={id,x,gain};
     }
    }
    if(best){if(best.x){if(r.added.has(best.x))r.revisions++;drop(t,best.x,'weekly',ctx.events,cap);owner.delete(best.x);r.cuts++}t.players.push(best.id);sign(best.id,t);owner.set(best.id,t.id);r.adds++;r.added.add(best.id);book(t,cap,'weekly');}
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
 rep('const draftOrigin=new Map(),cohort=', 'let post=false;const tenure=new Map(ts.flatMap(t=>t.players.map(id=>[id,0]))),high=Array(6).fill(0);const draftOrigin=new Map(),cohort=');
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
 rep('seasonalDevelopment(nextWorld,seed,k+1);','seasonalDevelopment(nextWorld,seed,k+1);\nconst weekly=legal?WEEKLY({w,nw:nextWorld,ts,seed,Y,cap,cfg:CFG,profile:PROFILE,salaryFor,used,tenure,drop,sign,book,debts,high,events}):null;');
 rep('years.push({nw:KEEPWORLD?nextWorld:undefined,year:Y,careerHash,','years.push({year:Y,careerHash,brought,weekly,carry:ts.map(t=>debts(t.id)),cohorts:[1,2,3].map(age=>{const es=[...draftOrigin].filter(([id,o])=>Y-o.year===age);return {age,n:es.length,kept:es.filter(([id,o])=>cohort.get(id)?.owner===o.owner&&cohort.get(id)?.since===o.year).length}}),');
 // Avoid misleading "end index": sports use actual weekly score; end stock is next-year ex-post only.
 rep('prevRanks=end.map(t=>t.index);','prevRanks=weekly?weekly.map(t=>t.ppg):end.map(t=>t.index);');
 if(cfg.awareFA)rep('const gain=val(ids,t)-oldVal;','const gain=val(ids,t)-oldVal-.20*Math.round((CFG.penScale??1)*PEN(used(ids),debts(t.id).cut,cap,high[t.id]).delta)/1e6;');
 const evaluator=new Function('CFG','SWAP','SKILLEND','KEEPWORLD','RATE','PEN','WEEKLY','PROFILE','return ('+s+')')(cfg,profileName==='swap',Infinity,false,rate,penalty,weekly,profile);
 return evaluator;
}
function stress(){
 const samples=[];for(const peak of [100,110,150,210]){let h=0,pen=0;for(const pay of [90,peak,90,Math.min(peak,110)]){const a=penalty(pay,0,100,h);pen+=a.delta;h=a.high;}samples.push({peak,pen,afterResale:90+pen,requiredPayrollAtDeadline:100-pen,debtOnlyImpossible:pen>100})}
 assert(samples[2].pen===50&&samples[3].debtOnlyImpossible,'stress');assert(rate(0)===.5&&rate(3)===.05,'tenure');
 return samples;
}
function run(seed,years,id,profile){const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)])),cfg=configs[id];assert(cfg&&profiles[profile],'config');
 const f=integrate(sources,cfg,profile);const a=f(patchCore(sources.core,cfg),sources.csv,sources.probe,seed,years,30,50,[id],profiles[profile].q?5:-1,profiles[profile].q?'joint':'control')[0];
 for(let i=1;i<a.years.length;i++){const p=a.years[i-1],y=a.years[i];assert(JSON.stringify(p.carry)===JSON.stringify(y.brought),'carry mismatch '+y.year)}
 return {schema:'cp8.15-integrated-v1',id,profile,seed,years,legal:a.legal,initial:a.initialState.map(t=>t.index),stress:stress(),rows:a.years.map(y=>({year:y.year,careerHash:y.careerHash,cap:y.cap,legal:y.legal,deadline:y.deadline.map(t=>({team:t.team,used:t.used,dead:t.dead,roster:t.roster,legal:t.legal})),brought:y.brought,carry:y.carry,weekly:y.weekly,cohorts:y.cohorts,rosters:y.end.map(t=>t.roster),stock:y.end.map(t=>t.outcome.score),retention:y.retention,trades:y.trades,cuts:y.events.filter(e=>e.deadNow!==undefined).map(e=>({team:e.team,reason:e.reason,salary:e.salary,deadNow:e.deadNow,netRelief:e.netRelief})),fa:y.fa.length}))};
}
const [seed='11',years='10',id='A-50-pen',profile='base']=process.argv.slice(2);
console.log(JSON.stringify(run(+seed,+years,id,profile)));
