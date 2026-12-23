#!/usr/bin/env node
// CP8.2 management factorial (Issue #1344). Research only, no league rule.
// Part 1 (long-term decision quality): CP8.1 kernel lanes control, weakSkill (better draft/roster decisions all years)
// and weakSkill5 (better decisions in years 1-5, average afterwards) -> persistence after reverting to average.
// Part 2 (in-season): a weekly layer on the end-of-offseason rosters of the control lane and the realized season world.
// Weekly points, injuries and byes are drawn from deterministic hashes, identical in every cell (paired design).
// One focus team varies in-season decision quality (high/average) and waiver activity (12/3 checks, 12 with a
// two-week absence); opponents are identical (average quality, 6 checks) or heterogeneous (fixed random mix).
// Salary never uses predictions or ratings; the in-season layer does not touch salary (cap is checked at the deadline).
// Run: node cp8_management.mjs SEED SEASONS VARIANT
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {SOURCES,read,patchCore,buildKernel,VARIANTS} from './cp8_mechanics.mjs';
const assert=(x,m)=>{if(!x)throw Error(m)};
const WEEKS=14,INJ=.05,INJ_CONT=.65,PRIOR_K=4,QUALITY={high:.75,avg:3};
const ACT={high:[2,3,4,5,6,7,8,9,10,11,12,13],low:[4,8,12],absent:[2,3,4,5,8,9,10,11,12,13],mid:[3,5,7,9,11,13]};
function hash(...a){let h=2166136261;for(const c of a.join('|')){h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;}return h||1;}
function u(...a){let x=hash(...a);x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)+1)/4294967297;}
function gauss(...a){return Math.sqrt(-2*Math.log(u(...a,'a')))*Math.cos(2*Math.PI*u(...a,'b'));}
const SLOTS={QB:2,RB:2,WR:2,TE:2,K:1},FLEX=['RB','WR','TE'];
function lineup(ids,val){ // greedy 13-starter lineup by value (val<=0 means unavailable)
 const used=new Set();let n=0;const out=[];
 for(const [pos,k] of Object.entries(SLOTS)){for(const x of ids.filter(x=>x.pos===pos&&val(x)>0).sort((a,b)=>val(b)-val(a)||a.id.localeCompare(b.id)).slice(0,k)){used.add(x.id);out.push(x);}}
 for(const x of ids.filter(x=>FLEX.includes(x.pos)&&!used.has(x.id)&&val(x)>0).sort((a,b)=>val(b)-val(a)||a.id.localeCompare(b.id)).slice(0,4))out.push(x);
 return out;
}
export function season(seed,year,world,rosters,setup){
 // world: Map id->{pos,known,realized,active}; rosters: [[ids] per team]; setup: [{quality,checks}] per team.
 const P=[...world.entries()].filter(([,p])=>p.active).map(([id,p])=>({id,pos:p.pos,known:Math.max(0,p.known),mean:Math.max(0,p.realized),bye:5+Math.floor(u(seed,year,id,'bye')*8)}));
 const byId=new Map(P.map(p=>[p.id,p]));
 const inj=new Map();for(const p of P){let out=0;const o=[];for(let wk=1;wk<=WEEKS;wk++){out=out>0?(u(seed,year,p.id,wk,'c')<INJ_CONT?out:0):(u(seed,year,p.id,wk,'i')<INJ?1:0);o.push(out>0);}inj.set(p.id,o);}
 const pts=(p,wk)=>p.bye===wk||inj.get(p.id)[wk-1]?0:Math.max(0,p.mean+(.45*p.mean+2.5)*gauss(seed,year,p.id,wk,'w'));
 const obs=new Map(P.map(p=>[p.id,{sum:0,n:0}]));
 const est=p=>{const o=obs.get(p.id);return (PRIOR_K*p.known+o.sum)/(PRIOR_K+o.n);};
 const teams=rosters.map((ids,t)=>({t,ids:ids.filter(id=>byId.has(id)).map(id=>byId.get(id)),score:0,claims:0,claimValue:0}));
 const owned=new Set(teams.flatMap(x=>x.ids.map(p=>p.id)));
 const perceived=(t,p,wk,ch)=>est(p)+QUALITY[setup[t.t].quality]*gauss(seed,year,t.t,p.id,wk,ch,setup[t.t].quality==='high'?'h':'a');
 for(let wk=1;wk<=WEEKS;wk++){
  // Waivers before the week, worst current score first (rolling priority stand-in).
  for(const t of [...teams].sort((a,b)=>a.score-b.score||a.t-b.t)){
   if(!setup[t.t].checks.includes(wk))continue;
   for(let c=0;c<2;c++){
    const avail=p=>!(inj.get(p.id)[wk-1])&&p.bye!==wk;
    const free=P.filter(p=>!owned.has(p.id)&&!inj.get(p.id)[wk-1]);
    if(!free.length)break;
    const best=free.map(p=>({p,v:perceived(t,p,wk,'fa')})).sort((a,b)=>b.v-a.v||a.p.id.localeCompare(b.p.id))[0];
    // Drop candidate: lowest perceived player whose removal keeps two per fixed position (one K).
    const cnt=pos=>t.ids.filter(x=>x.pos===pos).length;
    const drops=t.ids.filter(x=>x.pos===best.p.pos||cnt(x.pos)>(SLOTS[x.pos]??0)+1).map(x=>({x,v:perceived(t,x,wk,'drop')})).sort((a,b)=>a.v-b.v||a.x.id.localeCompare(b.x.id));
    if(!drops.length||best.v<=drops[0].v+.5)break;
    const d=drops[0].x;t.ids=t.ids.filter(x=>x.id!==d.id);owned.delete(d.id);t.ids.push(best.p);owned.add(best.p.id);t.claims++;t.claimValue+=best.p.mean-d.mean;
   }
  }
  const week=teams.map(t=>{const avail=x=>x.bye!==wk&&!inj.get(x.id)[wk-1];const lu=lineup(t.ids,x=>avail(x)?perceived(t,x,wk,'lu'):0);return lu.reduce((s,x)=>s+pts(x,wk),0);});
  teams.forEach((t,i)=>t.score+=week[i]);
  for(const p of P){const v=pts(p,wk);if(p.bye!==wk&&!inj.get(p.id)[wk-1]){const o=obs.get(p.id);o.sum+=v;o.n++;}}
 }
 return teams.map(t=>({team:t.t,perGame:t.score/WEEKS,claims:t.claims,claimValue:t.claimValue,keep:t.ids.map(p=>p.id)}));
}
const CELLS={'avg-low':['avg','low'],'avg-high':['avg','high'],'high-low':['high','low'],'high-high':['high','high'],'high-absent':['high','absent'],'avg-absent':['avg','absent']};
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length,r3=x=>Math.round(x*1000)/1000;
export function runManagement(sources,seed,seasons,id){
 const cfg=VARIANTS[id];assert(cfg,'unknown variant '+id);
 const core=patchCore(sources.core,cfg),build=buildKernel(sources.cp7e,cfg);
 const lane=(skillEnd,focus,skill,keep)=>build(cfg,false,skillEnd,keep)(core,sources.csv,sources.probe,seed,seasons,30,cfg.slots,[id],focus,skill)[0];
 const control=lane(Infinity,-1,'control',true),weak=lane(Infinity,5,'joint',false),weak5=lane(2032,5,'joint',false);
 for(const l of [control,weak,weak5])assert(l.legal,'illegal lane');
 const score=(y,t)=>y.end[t].outcome.score;
 const longTerm=control.years.map((y,i)=>{assert(y.careerHash===weak.years[i].careerHash&&y.careerHash===weak5.years[i].careerHash,'career mismatch');
  return {year:y.year,skill:r3(score(weak.years[i],5)-score(y,5)),skillStop5:r3(score(weak5.years[i],5)-score(y,5)),spread:r3(Math.max(...y.end.map(t=>t.outcome.score))-Math.min(...y.end.map(t=>t.outcome.score)))};});
 const inSeason=[];
 for(const y of control.years){
  const rosters=y.end.map(t=>t.ids),world=y.nw;
  const hetero=[0,1,2,3,4,5].map(t=>{const c=Object.keys(CELLS).slice(0,4)[hash(seed,y.year,t,'het')%4];return {quality:CELLS[c][0],checks:ACT[CELLS[c][1]]};});
  for(const opp of ['identical','hetero']){
   const res={};
   for(const [cell,[q,a]] of Object.entries(CELLS)){
    const rows=[];
    for(let f=0;f<6;f++){
     const setup=[0,1,2,3,4,5].map(t=>t===f?{quality:q,checks:ACT[a]}:opp==='identical'?{quality:'avg',checks:ACT.mid}:hetero[t]);
     const out=season(seed,y.year,world,rosters,setup);
     const me=out[f],others=out.filter(o=>o.team!==f);
     rows.push({focus:f,perGame:me.perGame,gap:me.perGame-mean(others.map(o=>o.perGame)),rank:1+others.filter(o=>o.perGame>me.perGame).length,claims:me.claims,claimValue:me.claimValue});
    }
    res[cell]={perGame:r3(mean(rows.map(r=>r.perGame))),gap:r3(mean(rows.map(r=>r.gap))),rank:r3(mean(rows.map(r=>r.rank))),claims:r3(mean(rows.map(r=>r.claims))),claimValue:r3(mean(rows.map(r=>r.claimValue))),
     gapByFocus:rows.map(r=>r3(r.gap))};
   }
   inSeason.push({year:y.year,opponents:opp,cells:res});
  }
 }
 return {schema:'cp8-management-v1',seed,seasons,variant:id,config:cfg,params:{WEEKS,INJ,INJ_CONT,PRIOR_K,QUALITY,ACT},longTerm,inSeason};
}
const self=fileURLToPath(import.meta.url);
if(process.argv[1]&&path.resolve(process.argv[1])===self){
 const seed=Number(process.argv[2]??11),seasons=Number(process.argv[3]??10),id=process.argv[4]??'A';
 const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
 console.log(JSON.stringify(runManagement(sources,seed,seasons,id)));
}
