// CP8.13 check (Issue #1344): exits of drafted rookies from their draft team by reason (cap cut, capacity cut, NFL exit, trade) and draft round. Run: node cp8_13_rookie_exits.mjs SEED VARIANT
import {SOURCES,read,patchCore,buildKernel,VARIANTS} from './cp8_mechanics.mjs';
const src=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
const id=process.argv[3],seed=Number(process.argv[2]),cfg=VARIANTS[id];
const r=buildKernel(src.cp7e,cfg)(cfg,false,Infinity,false)(patchCore(src.core,cfg),src.csv,src.probe,seed,10,30,cfg.slots,[id],-1,'control')[0];
const drafted=new Map();const out={cut:{},trade:0,stay:0,other:0,cutSal:[],cutRound:{},tradeRound:{},capByAge:{}};
let sample=null;
for(const y of r.years){
 for(const d of y.draftEvents)drafted.set(d.id,{team:d.team,year:y.year,round:d.round,salary:d.salary,done:false});
 for(const e of y.events){if(!sample&&e.reason)sample=e;const dd=drafted.get(e.id);if(dd&&!dd.done&&e.team===dd.team&&e.deadNow!==undefined){dd.done=true;out.cut[e.reason]=(out.cut[e.reason]||0)+1;out.cutSal.push(Math.round((e.salary??dd.salary)/1e5)/10);out.cutRound[e.reason+dd.round]=(out.cutRound[e.reason+dd.round]||0)+1;if(e.reason==='cap'){const k=y.year-dd.year;out.capByAge[k]=(out.capByAge[k]||0)+1;}}}
 for(const t of y.trades){for(const pid of [t.a,t.b]){const dd=drafted.get(pid);if(dd&&!dd.done){dd.done=true;out.trade++;out.tradeRound[dd.round]=(out.tradeRound[dd.round]||0)+1;}}}
}
const elig=[...drafted.values()].filter(d=>d.year<=r.years.at(-1).year-2);
out.drafted=drafted.size;out.eligible=elig.length;out.keptNow=elig.filter(d=>!d.done).length;out.leftWithin2=elig.filter(d=>d.done).length;
out.sample=sample;out.cutSal=out.cutSal.slice(0,15);
console.log(JSON.stringify(out));
