#!/usr/bin/env node
// CP8.1 mechanic isolation (Issue #1344). Research only: no league rule, no live writer.
// Frozen CP7e decision kernel and CP6r core, loaded by Git blob SHA and patched through unique
// anchors into one configurable rule set. Three paired lanes per variant and seed (as in CP7f):
// control (all average), swap (initial rosters of strongest team 0 and weakest team 5 exchanged),
// weakSkill (weakest start, better draft and roster decisions). Salary never uses predictions or ratings.
// Run: node cp8_mechanics.mjs SEED SEASONS VARIANT  (VARIANT id from VARIANTS below, or "list")
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
export const SOURCES={
 cp7e:['./cp7e_decision_quality.mjs','86b83786ac1d059e2c8215effda87ee66332479d'],
 core:['../salary/simulation/cp6r_45slot_trade_strategy.mjs','d874d24f3d109ec6711f39e9145ec7a98fa81425'],
 csv:['../salary/analyses/2026-10-05-salary-simulation-players.csv','96ef8deac5930ffc3dc84dbf12cbbf4719c58489'],
 probe:['./deadcap_contract_probe.mjs','053c027050339255e3f3df013fb16d4e09ca9ab2']
};
export const read=([p,sha])=>{const b=readFileSync(new URL(p,import.meta.url));if(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')!==sha)throw Error('source blob mismatch '+p);return b.toString('utf8');};
const assert=(x,m)=>{if(!x)throw Error(m)};

// price: v1 = today's 3-season performance salary (rookies 0); dyn = performance x positional criticality,
// rookie contracts 100/125/150 %, sliding minimum. count: 20 = top-20 counting, 'full' = every held player.
// dead: none | retained (one-cycle tenure-retained salary) | guaranteed (vintage guarantees) | rookie (guarantees for rookie contracts only).
// term: annual (veterans repriced every year) | multi (three-year veteran contracts, +25 % per year).
const BASE={price:'dyn',count:'full',slots:45,taxi:false,factor:.9,dead:'none',term:'annual',crit:true,minimum:'sliding',kflex:false};
const S0={...BASE,price:'v1',count:20,slots:30,taxi:true};
const A={...BASE};
export const VARIANTS={
 S0, 'S0-full':{...S0,count:'full'}, 'S0-45':{...S0,slots:45}, 'S0-45full':{...S0,slots:45,count:'full'}, 'S0-45full-f1.0':{...S0,slots:45,count:'full',factor:1.0},
 // CP8.7 (Issue #1344): rookie contract only for the drafting team; a rookie signed later pays the regular salary.
 'A-bind':{...A,rookieBind:true}, 'A-40-bind':{...A,slots:40,rookieBind:true},
 A, 'A-30':{...A,slots:30}, 'A-40':{...A,slots:40}, 'A-50':{...A,slots:50}, 'A-50-f1.0':{...A,slots:50,factor:1}, 'A-50-f0.8':{...A,slots:50,factor:.8}, 'A-50-f0.95':{...A,slots:50,factor:.95}, // CP8.14: cap ~ top 18 per team (13 starters + 5 backups) // CP8.14: Robert's main proposal (2026-12-23)
 'A-top20':{...A,count:20}, 'A-top30':{...A,count:30}, 'A-f1.0':{...A,factor:1}, 'A-phase':{...A,factor:[1.06,1,.95,.9]}, 'A-phase1':{...A,factor:[1.06,.9]}, 'A-f0.8':{...A,factor:.8},
 'A-nocrit':{...A,crit:false}, 'A-flatmin':{...A,minimum:'flat'}, 'A+RG':{...A,dead:'rookie'},
 B:{...A,dead:'retained'}, C:{...A,dead:'guaranteed',term:'multi'}, 'C-nodead':{...A,term:'multi'}
};
// Kicker-to-FLEX was attempted but the frozen initial-roster chooser and coverage repair hard-code
// one kicker; a valid sensitivity needs deeper kernel changes. Reported as a static salary-share check instead.

export function patchCore(core,cfg){
 let s=core;const rep=(a,b,n=1)=>{assert(s.split(a).length===n+1,'core anchor '+a);s=s.split(a).join(b);};
 if(!cfg.crit)rep('ps.forEach((p,i)=>ranks[p.id]=.75+.5*Math.min((CURVES[pos][i]||0)/CREF,1));','ps.forEach((p,i)=>ranks[p.id]=1);');
 if(cfg.minimum==='flat')rep('p.price=Math.max(P,rnd(min+.5*P));','p.price=Math.max(P,min);');
 if(cfg.kflex){rep("const FLEX=new Set(['RB','WR','TE']);","const FLEX=new Set(['RB','WR','TE','K']);");rep('const FIXED={QB:2,RB:2,WR:2,TE:2,K:1};','const FIXED={QB:2,RB:2,WR:2,TE:2,K:0};');rep('.slice(0,4);\n if(flex.length!==4)','.slice(0,5);\n if(flex.length!==5)');}
 return s;
}
export function buildKernel(src,cfg){
 const start=src.indexOf('function evaluate('),end=src.indexOf('\nconst [seed=11');
 assert(start>=0&&end>start,'source boundaries');
 let body=src.slice(start,end);
 const rep=(a,b,n=1)=>{assert(body.split(a).length===n+1,'kernel anchor ('+n+') '+a);body=body.split(a).join(b);};
 rep('const s0=mode==="S0",retained=mode==="B",fixed=mode==="C",max=s0?30:slots;',
  'const s0=CFG.price==="v1",retained=CFG.dead==="retained",fixed=CFG.term==="multi",max=CFG.slots;');
 rep('worldCap(new Map([...w].map(([id,p])=>[id,{price:P.get(id)??0}])),.9):worldCap(w,.9)','worldCap(new Map([...w].map(([id,p])=>[id,{price:P.get(id)??0}])),CFG.factor):worldCap(w,typeof CFG.factor==="number"?CFG.factor:CFG.factor[CFG.factor.length-1])');
 rep('const cap=worldCap(w,.9);','const cap=worldCap(w,typeof CFG.factor==="number"?CFG.factor:CFG.factor[Math.min(CFG.factor.length-1,Y-2027)]);');
 rep('const used=(ids,y=Y)=>top(ids.map(id=>salaryFor(id,y)),s0?20:ids.length);','const used=(ids,y=Y)=>top(ids.map(id=>salaryFor(id,y)),CFG.count==="full"?ids.length:CFG.count);');
 rep('const taxiFor=ids=>{if(!s0)return [];','const taxiFor=ids=>{if(!CFG.taxi)return [];');
 rep('t.taxi<=(s0?2:0)','t.taxi<=(CFG.taxi?2:0)');
 rep('if(s0||(!retained&&!fixed))return {annual:a,now:0,futureDebt:0,dead:{},activeAfterCut:null};',
  'if(s0||CFG.dead==="none"||(CFG.dead==="rookie"&&c.kind!=="rookie"))return {annual:a,now:0,futureDebt:0,dead:{},activeAfterCut:null};');
 rep('if(fixed)banned.add(id);','if(CFG.dead==="guaranteed"||(CFG.dead==="rookie"&&q.now+q.futureDebt>0))banned.add(id);');
 // Initial roster swap and audit snapshot, as in CP7f.
 rep('const startIds=new Set(initial.teams.flatMap(t=>t.players));',`if(SWAP){const a=initial.teams.find(t=>t.id===0),b=initial.teams.find(t=>t.id===5);[a.players,b.players]=[b.players,a.players];for(const t of [a,b])for(const id of t.players)initial.contracts.get(id).owner=t.id;}
 const initialState=initial.teams.map(t=>({team:t.id,ids:[...t.players],index:lineup(t.players,initial.world).score}));
 const startIds=new Set(initial.teams.flatMap(t=>t.players));`);
 rep('result.push({seed,mode,focus,skill,startSize,slots:max,years,legal:','result.push({seed,mode,focus,skill,swap:SWAP,initialState,startSize,slots:max,years,legal:');
 if(cfg.kflex){
  rep("for(const [pos,n] of [['QB',2],['RB',2],['WR',2],['TE',2],['K',1]])","for(const [pos,n] of [['QB',2],['RB',2],['WR',2],['TE',2]])");
  rep("for(const p of pool.filter(p=>['RB','WR','TE'].includes(p.pos)&&!selected.has(p.id)).sort((a,b)=>b.realized-a.realized||a.id.localeCompare(b.id)).slice(0,4))","for(const p of pool.filter(p=>['RB','WR','TE','K'].includes(p.pos)&&!selected.has(p.id)).sort((a,b)=>b.realized-a.realized||a.id.localeCompare(b.id)).slice(0,5))");
 }
 // CP8.2 hooks (inactive by default): decision skill ends at SKILLEND; KEEPWORLD keeps the season world in memory.
 rep("const sigma=(t,channel)=>t.id===focus&&","const sigma=(t,channel,year)=>(year===undefined||year<SKILLEND)&&t.id===focus&&");
 rep("base+sigma(t,channel)*signalNoise","base+sigma(t,channel,year)*signalNoise");
 rep("years.push({year:Y,careerHash,","years.push({nw:KEEPWORLD?nextWorld:undefined,year:Y,careerHash,");
 // CP8.7 hooks: rookie binding and per-player salary export for the in-season cap layer (inactive by default).
 if(cfg.rookieBind)rep('const rookie=p.year<=3&&p.rookieBase!=null;','const rookie=p.year<=3&&p.rookieBase!=null&&kind==="rookie";');
 rep('ids:[...t.players],outcome:outcome(t.players,taxi)};','ids:[...t.players],sal:KEEPWORLD?Object.fromEntries(t.players.map(id=>[id,salaryFor(id)])):undefined,acq:KEEPWORLD?Object.fromEntries(t.players.map(id=>[id,cohort.get(id)?.since??Y])):undefined,outcome:outcome(t.players,taxi)};');
 return new Function('CFG','SWAP','SKILLEND','KEEPWORLD',body+'\nreturn evaluate;');
}

const mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
const r3=x=>x==null?null:Math.round(x*1000)/1000;
function spearman(a,b){const rk=v=>{const o=v.map((x,i)=>[x,i]).sort((p,q)=>q[0]-p[0]);const r=Array(v.length);o.forEach(([,i],k)=>r[i]=k);return r;};const x=rk(a),y=rk(b),n=a.length;return 1-6*x.reduce((s,xi,i)=>s+(xi-y[i])**2,0)/(n*(n*n-1));}

export function runVariant(sources,seed,seasons,id){
 const cfg=VARIANTS[id];assert(cfg,'unknown variant '+id);
 const core=patchCore(sources.core,cfg);
 const build=buildKernel(sources.cp7e,cfg);
 const lane=(swap,focus,skill)=>build(cfg,swap,Infinity,false)(core,sources.csv,sources.probe,seed,seasons,30,cfg.slots,[id],focus,skill)[0];
 const control=lane(false,-1,'control'),swap=lane(true,-1,'control'),weakSkill=lane(false,5,'joint');
 const lanes={control,swap,weakSkill};
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 assert(same(control.initialState,weakSkill.initialState),'skill start mismatch');
 for(const t of control.initialState){const o=t.team===0?5:t.team===5?0:t.team;assert(same(t.ids,swap.initialState[o].ids),'swap mismatch');}
 const common=Math.min(...Object.values(lanes).map(p=>p.years.length));
 // Paired careers: identical exogenous worlds, compared through a rounded hash (engine-stable).
 const score=(y,t)=>y.end[t].outcome.score,rank=(y,t)=>1+y.end.filter(x=>x.outcome.score>y.end[t].outcome.score).length;
 const gap=(y,t)=>score(y,t)-mean(y.end.filter(x=>x.team!==t).map(x=>x.outcome.score));
 const series=[];
 for(let i=0;i<common;i++){
  const n=control.years[i],s=swap.years[i],w=weakSkill.years[i];
  assert(n.careerHash===s.careerHash&&n.careerHash===w.careerHash,'career mismatch '+i);
  series.push({year:n.year,startPremium:((score(n,0)-score(s,0))+(score(s,5)-score(n,5)))/2,
   skillDelta:score(w,5)-score(n,5),skillRelative:gap(w,5)-gap(n,5),weakSkillRank:rank(w,5),weakControlRank:rank(n,5),strongControlRank:rank(n,0),strongSwappedRank:rank(s,5)});
 }
 const eco=[];let prev=null;
 for(const y of control.years){
  const cuts=y.events.filter(e=>e.deadNow!==undefined),cnt=r=>cuts.filter(e=>e.reason===r).length;
  const held=y.end.reduce((s,t)=>s+t.roster,0);
  const scores=y.end.map(t=>t.outcome.score);
  eco.push({year:y.year,legal:y.legal,capCuts:cnt('cap'),capacityCuts:cnt('capacity'),exitCuts:cnt('NFL-exit')+cnt('NFL-exit-expired'),
   trades:y.trades.length,fa:y.fa.length,repairs:y.events.filter(e=>e.reason==='coverage-repair').length,
   deadNow:cuts.reduce((s,e)=>s+(e.deadNow||0),0),deadFuture:cuts.reduce((s,e)=>s+(e.deadFuture||0),0),
   avgRegular:mean(y.end.map(t=>t.regular)),tenure3Share:y.retention.tenure3/held,tenure5Share:y.retention.tenure5/held,
   draftedKeptShare:y.retention.draftedEligible?y.retention.draftedKept/y.retention.draftedEligible:null,
   spread:Math.max(...scores)-Math.min(...scores),leaderMargin:(()=>{const s=[...scores].sort((a,b)=>b-a);return s[0]-s[1];})(),
   rankPersistence:prev?spearman(prev,scores):null,topRepeat:prev?(prev.indexOf(Math.max(...prev))===scores.indexOf(Math.max(...scores))?1:0):null,
   capUsage:mean(y.end.map(t=>t.used/y.cap))});
  prev=scores;
 }
 return {schema:'cp8-mechanics-v1',seed,seasons,variant:id,config:cfg,legal:{control:control.legal,swap:swap.legal,weakSkill:weakSkill.legal},
  startIndex:control.initialState.map(t=>r3(t.index)),years:common,series:series.map(o=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,r3(v)]))),
  economy:eco.map(o=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,typeof v==='number'?r3(v):v])))};
}
const self=fileURLToPath(import.meta.url);
if(process.argv[1]&&path.resolve(process.argv[1])===self){
 if(process.argv[2]==='list'){console.log(Object.keys(VARIANTS).join(' '));process.exit(0);}
 const seed=Number(process.argv[2]??11),seasons=Number(process.argv[3]??10),id=process.argv[4]??'A';
 const sources=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
 console.log(JSON.stringify(runVariant(sources,seed,seasons,id),null,1));
}
