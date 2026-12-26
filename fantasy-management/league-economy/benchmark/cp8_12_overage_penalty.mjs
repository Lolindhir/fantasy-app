#!/usr/bin/env node
// CP8.12 in-season overage penalty (Issue #1344). Research only, no league rule. Copy of cp8_9_tenure_dead.mjs (frozen)
// with two rules after Robert's question of 2026-12-23 evening:
//  trimd-D  cap 100 %, no in-season limit; dead cap of cuts counts at the next Cap Deadline; payroll plus dead cap above
//           the cap must be cut there (approximated as next-year charge 1.5 x (salary + dead - cap))
//  pen-D    as trimd-D, plus: whenever a claim raises salary plus cut dead cap above the cap beyond the team's previous
//           in-season high-water mark, the new excess is added to dead cap as a penalty (never counted twice)
// Original CP8.9 header follows.
// Copy of cp8_8_softcap_dead.mjs (kept frozen) with two additions after Robert's questions of 2026-12-23:
//  -T   dead cap rate by team tenure of the dropped player (salary concept: 0 -> 50 %, 1 -> 30 %, 2 -> 15 %, 3+ -> 5 %);
//       tenure = season - acquisition season (kernel cohort), players added during the season have tenure 0
//  -max15  no claim may push salary plus dead cap above 150 % of the cap; the carried charge must be absorbed at the
//       next Cap Deadline (offseason compliance), priced with lambda as in CP8.8
// Robert (2026-12-23): a roster decision should bind; dead cap should create that commitment and at the same time let a
// team exceed the cap during the season, with the overage charged to the next season instead of an in-season block.
// Same CP8.2/CP8.7 weekly layer and rosters. Rules (per drop of a player with salary s: dead = max(D*s, F*cap)):
//  deadline  no in-season check (CP8.7)            hard  every claim must keep salary under the cap (CP8.7)
//  ov-D      over the cap allowed; next-year charge = max(0, salary + dead - cap) (only the overage carries)
//  full-D    over the cap allowed; next-year charge = dead + max(0, salary - cap) (dead cap always carries)
//  -max10    additionally no claim may push salary plus dead cap above 110 % of the cap
// In the soft rules managers price next-year charges: lambda = league points per game per salary unit of the rostered
// players; a claim must beat the drop by .5 per remaining week plus 14*lambda*(increase of the next-year charge).
// Next-year effect is approximated as lambda * charge points per game (no second season is simulated).
// Run: node cp8_9_tenure_dead.mjs SEED SEASONS VARIANT
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {SOURCES,read,patchCore,buildKernel,VARIANTS} from './cp8_mechanics.mjs';
const assert=(x,m)=>{if(!x)throw Error(m)};
const WEEKS=14,INJ=.05,INJ_CONT=.65,PRIOR_K=4,QUALITY={high:.75,avg:3};
const ACT={high:[2,3,4,5,6,7,8,9,10,11,12,13],low:[4,8,12],mid:[3,5,7,9,11,13]};
function hash(...a){let h=2166136261;for(const c of a.join('|')){h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;}return h||1;}
function u(...a){let x=hash(...a);x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)+1)/4294967297;}
function gauss(...a){return Math.sqrt(-2*Math.log(u(...a,'a')))*Math.cos(2*Math.PI*u(...a,'b'));}
const SLOTS={QB:2,RB:2,WR:2,TE:2,K:1},FLEX=['RB','WR','TE'];
function lineup(ids,val){
 const used=new Set();const out=[];
 for(const [pos,k] of Object.entries(SLOTS)){for(const x of ids.filter(x=>x.pos===pos&&val(x)>0).sort((a,b)=>val(b)-val(a)||a.id.localeCompare(b.id)).slice(0,k)){used.add(x.id);out.push(x);}}
 for(const x of ids.filter(x=>FLEX.includes(x.pos)&&!used.has(x.id)&&val(x)>0).sort((a,b)=>val(b)-val(a)||a.id.localeCompare(b.id)).slice(0,4))out.push(x);
 return out;
}
// Identical to cp8_management.season except for the salary ledger and the optional hard cap check.
export function season(seed,year,world,rosters,setup,salary,cap,rule,acq){
 const mode=rule.cap;
 const P=[...world.entries()].filter(([,p])=>p.active).map(([id,p])=>({id,pos:p.pos,known:Math.max(0,p.known),mean:Math.max(0,p.realized),bye:5+Math.floor(u(seed,year,id,'bye')*8),nfl:p.year,price:p.price}));
 const byId=new Map(P.map(p=>[p.id,p]));
 const inj=new Map();for(const p of P){let out=0;const o=[];for(let wk=1;wk<=WEEKS;wk++){out=out>0?(u(seed,year,p.id,wk,'c')<INJ_CONT?out:0):(u(seed,year,p.id,wk,'i')<INJ?1:0);o.push(out>0);}inj.set(p.id,o);}
 const pts=(p,wk)=>p.bye===wk||inj.get(p.id)[wk-1]?0:Math.max(0,p.mean+(.45*p.mean+2.5)*gauss(seed,year,p.id,wk,'w'));
 const obs=new Map(P.map(p=>[p.id,{sum:0,n:0}]));
 const est=p=>{const o=obs.get(p.id);return (PRIOR_K*p.known+o.sum)/(PRIOR_K+o.n);};
 const teams=rosters.map((ids,t)=>({t,pen:0,hw:0,ids:ids.filter(id=>byId.has(id)).map(id=>byId.get(id)),score:0,claims:0,claimValue:0,blocked:0,maxOver:0,added:[],dead:0,reversals:0}));
 const sal=new Map();teams.forEach((t,i)=>{for(const p of t.ids)sal.set(p.id,salary[i][p.id]??p.price);});
 const used=t=>t.ids.reduce((s,p)=>s+sal.get(p.id),0);
 const TEN=[.5,.3,.15,.05],since=new Map();teams.forEach((t,i)=>{for(const p of t.ids)since.set(p.id,acq?.[i]?.[p.id]??year);});
 // rule.T==='dl' (Robert, 2026-12-23): tenure = Cap Deadlines survived in the team. Kernel acquisitions happen in the
 //   offseason before the Cap Deadline, so a roster player acquired in season Y has survived one deadline; in-season adds 0.
 const added=new Set();
 const rate=id=>!rule.T?(rule.D??0):TEN[Math.min(3,Math.max(0,added.has(id)?0:year-(since.get(id)??year)+(rule.T==='dl'?1:0)))];
 const deadFor=(s,id)=>rule.cap==='deadline'||rule.cap==='hard'?0:Math.max(rate(id)*s,(rule.F??0)*cap);
 // trim: Robert's variant - in-season dead cap only counts toward the in-season ceiling and expires at the Cap Deadline;
 //       no debt carries, but the payroll above the cap must be cut at the Cap Deadline, which then costs tenure-1 dead cap
 //       (30 %): next-year charge = 1.3 * max(0, salary - cap).
 const charge=(u,dead)=>rule.cap==='trimd'||rule.cap==='pen'?1.5*Math.max(0,u+dead-cap):rule.cap==='ov'?Math.max(0,u+dead-cap):rule.cap==='full'?dead+Math.max(0,u-cap):rule.cap==='trim'?(rule.T==='dl'?1.5:1.3)*Math.max(0,u-cap):0;
 const own0=P.filter(p=>rosters.some(r=>r.includes(p.id)));
 const lambda=own0.reduce((s,p)=>s+p.mean,0)/own0.reduce((s,p)=>s+p.price,0);
 const owned=new Set(teams.flatMap(x=>x.ids.map(p=>p.id)));
 const perceived=(t,p,wk,ch)=>est(p)+QUALITY[setup[t.t].quality]*gauss(seed,year,t.t,p.id,wk,ch,setup[t.t].quality==='high'?'h':'a');
 for(let wk=1;wk<=WEEKS;wk++){
  for(const t of [...teams].sort((a,b)=>a.score-b.score||a.t-b.t)){
   if(!setup[t.t].checks.includes(wk))continue;
   for(let c=0;c<2;c++){
    const free=P.filter(p=>!owned.has(p.id)&&!inj.get(p.id)[wk-1]);
    if(!free.length)break;
    const cnt=pos=>t.ids.filter(x=>x.pos===pos).length;
    const dropsFor=best=>t.ids.filter(x=>x.pos===best.p.pos||cnt(x.pos)>(SLOTS[x.pos]??0)+1).map(x=>({x,v:perceived(t,x,wk,'drop')})).sort((a,b)=>a.v-b.v||a.x.id.localeCompare(b.x.id));
    const ranked=free.map(p=>({p,v:perceived(t,p,wk,'fa')})).sort((a,b)=>b.v-a.v||a.p.id.localeCompare(b.p.id));
    // The manager takes the best-perceived free player whose claim is worthwhile; under the hard cap he moves on to the
    // best affordable one (blocked counts claims whose first choice did not fit under the cap).
    let best=null,d=null,first=true;
    for(const cand of ranked){
     const drops=dropsFor(cand);
     if(!drops.length||cand.v<=drops[0].v+.5)break;
     if(mode==='ov'||mode==='full'||mode==='trim'||mode==='trimd'||mode==='pen'){const rem=WEEKS-wk+1,dx=drops[0].x,du=used(t)-sal.get(dx.id)+cand.p.price,dc=t.dead+deadFor(sal.get(dx.id),dx.id),pinc=mode==='pen'?Math.max(0,du+dc-cap-t.hw):0,dd=dc+t.pen+pinc;
      if(rule.max&&du+dd>rule.max*cap){if(first)t.blocked++;first=false;continue;}
      const cost=14*lambda*(charge(du,dd)-charge(used(t),t.dead+t.pen));if((cand.v-drops[0].v)*rem<=.5*rem+cost){if(first)t.blocked++;first=false;continue;}}
     if(mode==='hard'&&used(t)-sal.get(drops[0].x.id)+cand.p.price>cap){if(first)t.blocked++;first=false;continue;}
     best=cand;d=drops[0].x;break;
    }
    if(!best)break;
    if(t.added.includes(d.id))t.reversals++;t.dead+=deadFor(sal.get(d.id),d.id);
    t.ids=t.ids.filter(x=>x.id!==d.id);owned.delete(d.id);sal.delete(d.id);
    t.ids.push(best.p);owned.add(best.p.id);sal.set(best.p.id,best.p.price);since.set(best.p.id,year);added.add(best.p.id);
    if(mode==='pen'){const base=used(t)+t.dead-cap;if(base>t.hw){t.pen+=base-t.hw;t.hw=base;}}
    t.claims++;t.claimValue+=best.p.mean-d.mean;t.maxOver=Math.max(t.maxOver,used(t)-cap);t.added.push(best.p.id);
   }
  }
  const week=teams.map(t=>{const avail=x=>x.bye!==wk&&!inj.get(x.id)[wk-1];const lu=lineup(t.ids,x=>avail(x)?perceived(t,x,wk,'lu'):0);return lu.reduce((s,x)=>s+pts(x,wk),0);});
  teams.forEach((t,i)=>t.score+=week[i]);
  for(const p of P){const v=pts(p,wk);if(p.bye!==wk&&!inj.get(p.id)[wk-1]){const o=obs.get(p.id);o.sum+=v;o.n++;}}
 }
 return teams.map(t=>({team:t.t,perGame:t.score/WEEKS,claims:t.claims,claimValue:t.claimValue,blocked:t.blocked,overCapEnd:used(t)>cap,maxOver:t.maxOver,added:t.added,dead:t.dead,pen:t.pen,reversals:t.reversals,charge:charge(used(t),t.dead+t.pen),lambda}));
}
const mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null,r3=x=>x==null?null:Math.round(x*1000)/1000;
const CELLS={'avg-low':['avg','low'],'high-high':['high','high']};
export const RULES={'trim-D':{cap:'trim',T:'dl'},'trimd-D':{cap:'trimd',T:'dl'},'pen-D':{cap:'pen',T:'dl'},'ov-D':{cap:'ov',T:'dl'},deadline:{cap:'deadline'},hard:{cap:'hard'},'ov-50-max10':{cap:'ov',D:.5,max:1.1},'ov-50-max15':{cap:'ov',D:.5,max:1.5},
 'ov-T':{cap:'ov',T:true},'ov-T-max10':{cap:'ov',T:true,max:1.1},'ov-T-max15':{cap:'ov',T:true,max:1.5},'full-T-max15':{cap:'full',T:true,max:1.5},
 'ov-T-max12':{cap:'ov',T:true,max:1.2},'ov-T-max13':{cap:'ov',T:true,max:1.3},
 'trim-T-max15':{cap:'trim',T:true,max:1.5},'trim-T-max10':{cap:'trim',T:true,max:1.1},
 // Robert's deadline count (trim charge 1.5: in-season adds cut at the next deadline have survived no deadline, 50 %)
 'ov-D-max10':{cap:'ov',T:'dl',max:1.1},'trim-D-max10':{cap:'trim',T:'dl',max:1.1}};
// Optional rule filter for added sensitivity runs: CP812_RULES=ov-T-max12,ov-T-max13
const ONLY=process.env.CP812_RULES?process.env.CP812_RULES.split(','):null;
export function runSoftCap(sources,seed,seasons,id){
 const cfg=VARIANTS[id];assert(cfg,'unknown variant '+id);assert(cfg.count==='full','full counting required');
 const core=patchCore(sources.core,cfg),build=buildKernel(sources.cp7e,cfg);
 const control=build(cfg,false,Infinity,true)(core,sources.csv,sources.probe,seed,seasons,30,cfg.slots,[id],-1,'control')[0];
 assert(control.legal,'illegal lane');
 const out=[];
 control.years.forEach((y,yi)=>{
  const rosters=y.end.map(t=>t.ids),salary=y.end.map(t=>t.sal),acq=y.end.map(t=>t.acq),next=control.years[yi+1]?.nw;
  const row={year:y.year,cap:y.cap,modes:{}};
  for(const [mode,rule] of Object.entries(RULES).filter(([m])=>!ONLY||ONLY.includes(m))){
   const cells={};
   for(const [cell,[q,a]] of Object.entries(CELLS)){
    const rows=[];
    for(let f=0;f<6;f++){
     const setup=[0,1,2,3,4,5].map(t=>t===f?{quality:q,checks:ACT[a]}:{quality:'avg',checks:ACT.mid});
     const res=season(seed,y.year,y.nw,rosters,setup,salary,y.cap,rule,acq),me=res[f],others=res.filter(o=>o.team!==f);
     const rookies=me.added.filter(pid=>{const p=y.nw.get(pid);return p.year<=3&&p.rookieBase!=null;});
     // Next salary check: rookie contract (year-2 step 125 %) versus regular performance price of the next world.
     const bindGap=rookies.map(pid=>{const p=y.nw.get(pid),n=next?.get(pid);return n?{rookie:p.rookieBase*1.25,regular:n.price}:null;}).filter(Boolean);
     const oc=mean(others.map(o=>o.charge));
     rows.push({netGap:me.perGame-mean(others.map(o=>o.perGame))-me.lambda*(me.charge-oc),chargePct:me.charge/y.cap,leagueChargePct:mean(res.map(o=>o.charge))/y.cap,deadPct:me.dead/y.cap,penPct:me.pen/y.cap,reversals:me.reversals,gap:me.perGame-mean(others.map(o=>o.perGame)),claims:me.claims,claimValue:me.claimValue,blocked:me.blocked,overEnd:me.overCapEnd?1:0,maxOverPct:Math.max(0,me.maxOver)/y.cap,
      leagueOverEnd:res.filter(o=>o.overCapEnd).length,rookieClaims:rookies.length,
      rookieNextRookie:bindGap.reduce((s,x)=>s+x.rookie,0)/y.cap,rookieNextRegular:bindGap.reduce((s,x)=>s+x.regular,0)/y.cap});
    }
    cells[cell]=Object.fromEntries(Object.keys(rows[0]).map(k=>[k,r3(mean(rows.map(r=>r[k])))]));
   }
   row.modes[mode]=cells;
  }
  out.push(row);
 });
 return {schema:'cp8-12-overage-penalty-v1',rules:RULES,seed,seasons,variant:id,params:{WEEKS,INJ,INJ_CONT,PRIOR_K,QUALITY,ACT},years:out};
}
const self=fileURLToPath(import.meta.url);
if(process.argv[1]&&path.resolve(process.argv[1])===self){
 const seed=Number(process.argv[2]??11),seasons=Number(process.argv[3]??10),id=process.argv[4]??'A';
 const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
 console.log(JSON.stringify(runSoftCap(sources,seed,seasons,id)));
}
