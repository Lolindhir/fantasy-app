#!/usr/bin/env node
// CP8.7 in-season cap scope (Issue #1344). Research only, no league rule.
// Question (Robert, 2026-12-23): does it matter whether the cap is checked only at the Cap Deadline or on every
// in-season move, and does a rookie contract bound to the drafting team change waiver rotation?
// Reuses the CP8.2 weekly layer (same hashes, injuries, byes, perception noise) on the end-of-offseason rosters of the
// CP8.1 control lane, adds per-player salaries, and runs it twice: cap 'deadline' (no in-season check, as CP8.2) and
// cap 'hard' (a waiver claim is only allowed when the team salary after add and drop stays under the cap).
// A claimed player costs his current price (salary never uses predictions or ratings). For claimed rookies (NFL year <= 3)
// the next-year salary is reported twice: rookie contract (125 % of the rookie base) and regular performance price,
// i.e. the value a drafting-team-only rookie contract removes from waiver rotation.
// Run: node cp8_7_inseason_cap.mjs SEED SEASONS VARIANT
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
export function season(seed,year,world,rosters,setup,salary,cap,mode){
 const P=[...world.entries()].filter(([,p])=>p.active).map(([id,p])=>({id,pos:p.pos,known:Math.max(0,p.known),mean:Math.max(0,p.realized),bye:5+Math.floor(u(seed,year,id,'bye')*8),nfl:p.year,price:p.price}));
 const byId=new Map(P.map(p=>[p.id,p]));
 const inj=new Map();for(const p of P){let out=0;const o=[];for(let wk=1;wk<=WEEKS;wk++){out=out>0?(u(seed,year,p.id,wk,'c')<INJ_CONT?out:0):(u(seed,year,p.id,wk,'i')<INJ?1:0);o.push(out>0);}inj.set(p.id,o);}
 const pts=(p,wk)=>p.bye===wk||inj.get(p.id)[wk-1]?0:Math.max(0,p.mean+(.45*p.mean+2.5)*gauss(seed,year,p.id,wk,'w'));
 const obs=new Map(P.map(p=>[p.id,{sum:0,n:0}]));
 const est=p=>{const o=obs.get(p.id);return (PRIOR_K*p.known+o.sum)/(PRIOR_K+o.n);};
 const teams=rosters.map((ids,t)=>({t,ids:ids.filter(id=>byId.has(id)).map(id=>byId.get(id)),score:0,claims:0,claimValue:0,blocked:0,maxOver:0,added:[]}));
 const sal=new Map();teams.forEach((t,i)=>{for(const p of t.ids)sal.set(p.id,salary[i][p.id]??p.price);});
 const used=t=>t.ids.reduce((s,p)=>s+sal.get(p.id),0);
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
     if(mode==='hard'&&used(t)-sal.get(drops[0].x.id)+cand.p.price>cap){if(first)t.blocked++;first=false;continue;}
     best=cand;d=drops[0].x;break;
    }
    if(!best)break;
    t.ids=t.ids.filter(x=>x.id!==d.id);owned.delete(d.id);sal.delete(d.id);
    t.ids.push(best.p);owned.add(best.p.id);sal.set(best.p.id,best.p.price);
    t.claims++;t.claimValue+=best.p.mean-d.mean;t.maxOver=Math.max(t.maxOver,used(t)-cap);t.added.push(best.p.id);
   }
  }
  const week=teams.map(t=>{const avail=x=>x.bye!==wk&&!inj.get(x.id)[wk-1];const lu=lineup(t.ids,x=>avail(x)?perceived(t,x,wk,'lu'):0);return lu.reduce((s,x)=>s+pts(x,wk),0);});
  teams.forEach((t,i)=>t.score+=week[i]);
  for(const p of P){const v=pts(p,wk);if(p.bye!==wk&&!inj.get(p.id)[wk-1]){const o=obs.get(p.id);o.sum+=v;o.n++;}}
 }
 return teams.map(t=>({team:t.t,perGame:t.score/WEEKS,claims:t.claims,claimValue:t.claimValue,blocked:t.blocked,overCapEnd:used(t)>cap,maxOver:t.maxOver,added:t.added}));
}
const mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null,r3=x=>x==null?null:Math.round(x*1000)/1000;
const CELLS={'avg-low':['avg','low'],'high-high':['high','high']};
export function runCapScope(sources,seed,seasons,id){
 const cfg=VARIANTS[id];assert(cfg,'unknown variant '+id);assert(cfg.count==='full','full counting required');
 const core=patchCore(sources.core,cfg),build=buildKernel(sources.cp7e,cfg);
 const control=build(cfg,false,Infinity,true)(core,sources.csv,sources.probe,seed,seasons,30,cfg.slots,[id],-1,'control')[0];
 assert(control.legal,'illegal lane');
 const out=[];
 control.years.forEach((y,yi)=>{
  const rosters=y.end.map(t=>t.ids),salary=y.end.map(t=>t.sal),next=control.years[yi+1]?.nw;
  const row={year:y.year,cap:y.cap,modes:{}};
  for(const mode of ['deadline','hard']){
   const cells={};
   for(const [cell,[q,a]] of Object.entries(CELLS)){
    const rows=[];
    for(let f=0;f<6;f++){
     const setup=[0,1,2,3,4,5].map(t=>t===f?{quality:q,checks:ACT[a]}:{quality:'avg',checks:ACT.mid});
     const res=season(seed,y.year,y.nw,rosters,setup,salary,y.cap,mode),me=res[f],others=res.filter(o=>o.team!==f);
     const rookies=me.added.filter(pid=>{const p=y.nw.get(pid);return p.year<=3&&p.rookieBase!=null;});
     // Next salary check: rookie contract (year-2 step 125 %) versus regular performance price of the next world.
     const bindGap=rookies.map(pid=>{const p=y.nw.get(pid),n=next?.get(pid);return n?{rookie:p.rookieBase*1.25,regular:n.price}:null;}).filter(Boolean);
     rows.push({gap:me.perGame-mean(others.map(o=>o.perGame)),claims:me.claims,claimValue:me.claimValue,blocked:me.blocked,overEnd:me.overCapEnd?1:0,maxOverPct:Math.max(0,me.maxOver)/y.cap,
      leagueOverEnd:res.filter(o=>o.overCapEnd).length,rookieClaims:rookies.length,
      rookieNextRookie:bindGap.reduce((s,x)=>s+x.rookie,0)/y.cap,rookieNextRegular:bindGap.reduce((s,x)=>s+x.regular,0)/y.cap});
    }
    cells[cell]=Object.fromEntries(Object.keys(rows[0]).map(k=>[k,r3(mean(rows.map(r=>r[k])))]));
   }
   row.modes[mode]=cells;
  }
  out.push(row);
 });
 return {schema:'cp8-7-inseason-cap-v1',seed,seasons,variant:id,params:{WEEKS,INJ,INJ_CONT,PRIOR_K,QUALITY,ACT},years:out};
}
const self=fileURLToPath(import.meta.url);
if(process.argv[1]&&path.resolve(process.argv[1])===self){
 const seed=Number(process.argv[2]??11),seasons=Number(process.argv[3]??10),id=process.argv[4]??'A';
 const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
 console.log(JSON.stringify(runCapScope(sources,seed,seasons,id)));
}
