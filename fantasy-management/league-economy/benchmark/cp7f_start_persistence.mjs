#!/usr/bin/env node
// CP7f: research only. Frozen CP7e core; paired initial-roster reversal and weak-start skill.
// Run: node fantasy-management/league-economy/benchmark/cp7f_start_persistence.mjs 11 10 45 B [--full]
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const sources={
  cp7e:['./cp7e_decision_quality.mjs','86b83786ac1d059e2c8215effda87ee66332479d'],
  core:['../salary/simulation/cp6r_45slot_trade_strategy.mjs','d874d24f3d109ec6711f39e9145ec7a98fa81425'],
  csv:['../salary/analyses/2026-10-05-salary-simulation-players.csv','96ef8deac5930ffc3dc84dbf12cbbf4719c58489'],
  probe:['./deadcap_contract_probe.mjs','053c027050339255e3f3df013fb16d4e09ca9ab2']
};
const read=([p,sha])=>{const b=readFileSync(new URL(p,import.meta.url));if(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')!==sha)throw Error('source blob mismatch '+p);return b.toString('utf8');};
function runCP7f(src,core,csv,probe,seed=11,seasons=10,slots=45,mode='B'){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 const start=src.indexOf('function evaluate('),end=src.indexOf('\nconst [seed=11');
 assert(start>=0&&end>start,'source boundaries');
 let body=src.slice(start,end);
 const replace=(old,repl)=>{assert(body.split(old).length===2,'anchor not unique: '+old);body=body.replace(old,repl);};
 replace('const startIds=new Set(initial.teams.flatMap(t=>t.players));',`const originalInitial=initial.teams.map(t=>({team:t.id,ids:[...t.players],index:lineup(t.players,initial.world).score}));
 if(SWAP){const a=initial.teams.find(t=>t.id===0),b=initial.teams.find(t=>t.id===5);[a.players,b.players]=[b.players,a.players];for(const t of [a,b])for(const id of t.players)initial.contracts.get(id).owner=t.id;}
 const initialState=initial.teams.map(t=>({team:t.id,ids:[...t.players],index:lineup(t.players,initial.world).score}));
 const startIds=new Set(initial.teams.flatMap(t=>t.players));
 assert(startIds.size===6*startSize,'unique starts');
 assert(originalInitial.flatMap(t=>t.ids).sort().join('|')===initialState.flatMap(t=>t.ids).sort().join('|'),'initial pool invariant');`);
 replace('result.push({seed,mode,focus,skill,startSize,slots:max,years,legal:', 'result.push({seed,mode,focus,skill,swap:SWAP,initialState,startSize,slots:max,years,legal:');
 const build=new Function('SWAP',body+'\nreturn evaluate;');
 const evalPath=(swap,focus,skill)=>build(swap)(core,csv,probe,seed,seasons,30,slots,[mode],focus,skill)[0];
 const paths={control:evalPath(false,-1,'control'),swap:evalPath(true,-1,'control'),weakSkill:evalPath(false,5,'joint')};
 const {control,swap,weakSkill}=paths;
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 assert(same(control.initialState,weakSkill.initialState),'skill start mismatch');
 for(const t of control.initialState){const other=t.team===0?5:t.team===5?0:t.team;assert(same(t.ids,swap.initialState[other].ids),'swap mismatch');}
 assert(control.initialState[0].index===Math.max(...control.initialState.map(t=>t.index))&&control.initialState[5].index===Math.min(...control.initialState.map(t=>t.index)),'not strongest/weakest');
 const audits={};const sum=(a,f)=>a.reduce((s,x)=>s+f(x),0);
 for(const [name,p] of Object.entries(paths)){
  const totals={years:p.years.length,teamYears:6*p.years.length,trades:0,cuts:0,fa:0,sellerRelief:0,buyerBurden:0,cutGrossSalary:0,cutNetRelief:0,cutDeadNow:0,cutDeadFuture:0,faBurden:0,cutReasons:{}};
  const years=p.years.map(y=>{
   const ids=y.end.flatMap(t=>t.ids);
   assert(new Set(ids).size===ids.length,'duplicate end ownership');
   assert(y.end.every(t=>t.regular<=p.slots&&t.taxi<=(mode==='S0'?2:0)&&t.roster===t.ids.length),'roster count');
   assert(y.deadline.every(t=>t.legal===true)===y.legal,'deadline flag');
   if(y.legal&&mode!=='S0')assert(y.end.every(t=>!t.over),'post-FA cap');
   for(const t of y.trades){assert(t.sellerBefore-t.sellerAfter===t.sellerRelief&&t.buyerAfter-t.buyerBefore===t.buyerBurden,'trade delta');if(mode!=='S0')assert(t.sellerRelief===t.buyerBurden,'full salary conservation');assert(t.createsDebt===0&&t.actualConsent===false,'trade debt/consent');totals.trades++;totals.sellerRelief+=t.sellerRelief;totals.buyerBurden+=t.buyerBurden;}
   for(const e of y.events.filter(e=>e.deadNow!==undefined)){if(e.before!==undefined)assert(e.before-e.after===e.netRelief,'cut delta');totals.cuts++;totals.cutReasons[e.reason]=(totals.cutReasons[e.reason]||0)+1;totals.cutGrossSalary+=e.salary;totals.cutNetRelief+=e.netRelief;totals.cutDeadNow+=e.deadNow;totals.cutDeadFuture+=e.deadFuture;}
   for(const e of y.fa){assert(e.after-e.before===e.burden,'FA delta');totals.fa++;totals.faBurden+=e.burden;}
   return {year:y.year,cap:y.cap,legal:y.legal,careerHash:y.careerHash,leagueDead:sum(y.end,t=>t.dead),leagueFuture:sum(y.end,t=>t.futureDebt),teams:y.end.map(t=>({team:t.team,used:t.used,dead:t.dead,futureDebt:t.futureDebt,regular:t.regular,taxi:t.taxi,ir:t.ir,outcome:t.outcome.score,filled:t.outcome.filled,over:t.over})),deadlineFuture:y.deadline.map(t=>({team:t.team,future:t.future}))};
  });
  audits[name]={legal:p.legal,totals,years};
 }
 const rank=(y,t)=>1+y.end.filter(x=>x.outcome.score>y.end[t].outcome.score).length;
 const score=(y,t)=>y.end[t].outcome.score;
 const gap=(y,t)=>score(y,t)-sum(y.end.filter(x=>x.team!==t),x=>x.outcome.score)/5;
 const leaderGap=(y,t)=>score(y,t)-Math.max(...y.end.filter(x=>x.team!==t).map(x=>x.outcome.score));
 const common=Math.min(...Object.values(paths).map(p=>p.years.length));
 const series=Array.from({length:common},(_,i)=>{
  const n=control.years[i],s=swap.years[i],w=weakSkill.years[i];
  assert(n.careerHash===s.careerHash&&n.careerHash===w.careerHash,'career mismatch');
  const d0=score(n,0)-score(s,0),d5=score(s,5)-score(n,5);
  return {year:n.year,delta0:d0,delta5:d5,startPremium:(d0+d5)/2,strongRanks:[rank(n,0),rank(s,5)],weakRanks:[rank(s,0),rank(n,5)],strongGap:gap(n,0),weakGap:gap(n,5),weakSkillGap:gap(w,5),weakSkillDelta:score(w,5)-score(n,5),weakSkillRelativeDelta:gap(w,5)-gap(n,5),weakSkillRank:rank(w,5),weakSkillLeaderGap:leaderGap(w,5),weakControlRank:rank(n,5),weakControlLeaderGap:leaderGap(n,5)};
 });
 return {summary:{schema:'cp7f-start-persistence-v1',seed,seasons,slots,mode,startIndex:control.initialState.map(t=>t.index),careerChecks:2*common,series,audits},paths};
}
const self=fileURLToPath(import.meta.url);
if(process.argv[1]&&path.resolve(process.argv[1])===self){
 const [seed=11,seasons=10,slots=45]=process.argv.slice(2,5).map(Number),mode=process.argv[5]??'B';
 const [src,core,csv,probe]=Object.values(sources).map(read);
 const result=runCP7f(src,core,csv,probe,seed,seasons,slots,mode);
 console.log(JSON.stringify(process.argv.includes('--full')?result:result.summary,null,2));
}
export {runCP7f};
