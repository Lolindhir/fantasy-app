// CP7e.2 isolated roster-size/weekly activity diagnostic, not full economic models.
import {readFileSync} from 'node:fs';
import {createCP7bBase,seasonalDevelopment} from '../salary/simulation/cp6r_45slot_trade_strategy.mjs';
function pilot(f,csv){
const positions=["QB","RB","WR","TE","K"],fixed={QB:2,RB:2,WR:2,TE:2,K:1};
const noise=(...parts)=>{let h=2166136261;for(const c of parts.join("|"))h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;let x=h||1;const r=()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)+1)/4294967297};return Math.sqrt(-2*Math.log(r()))*Math.cos(2*Math.PI*r())};
const rows=[];
for(const seed of [11,29]){
 const init=f.createCP7bBase(csv,seed,.25),w=init.world;
 const next=new Map([...w].map(([id,p])=>[id,{...p,h:[...p.h]}]));f.seasonalDevelopment(next,seed,1);
 const eligible=[...w.values()].filter(p=>p.active&&p.known>0);
 const score=(ids,values,bench=false)=>{const a=ids.map(id=>({id,pos:w.get(id).pos,v:values.get(id)??0}));const used=new Set();let v=0;for(const pos of positions)for(const p of a.filter(x=>x.pos===pos).sort((a,b)=>b.v-a.v||a.id.localeCompare(b.id)).slice(0,fixed[pos])){v+=p.v;used.add(p.id)}for(const p of a.filter(p=>["RB","WR","TE"].includes(p.pos)&&!used.has(p.id)).sort((a,b)=>b.v-a.v||a.id.localeCompare(b.id)).slice(0,4)){v+=p.v;used.add(p.id)}if(bench)v+=.1*a.filter(p=>!used.has(p.id)).reduce((s,p)=>s+p.v,0);return v;};
 const weeks=Array.from({length:13},(_,i)=>new Map(eligible.map(p=>[p.id,next.get(p.id).active?Math.max(0,next.get(p.id).realized+2.5*noise(seed,p.id,i,"week")):0])));
 const start=init.teams.map(t=>[...t.players]),owned=new Set(start.flat());const pool=[...eligible].sort((a,b)=>b.known-a.known||a.id.localeCompare(b.id));let sizes={};
 for(let n=20;n<45;n++){for(let j=0;j<6;j++){const t=(n%2?5-j:j),p=pool.find(p=>!owned.has(p.id));if(!p)throw Error("supply");start[t].push(p.id);owned.add(p.id)}if(n===29||n===44)sizes[n+1]=start.map(ids=>[...ids]);}
 for(const size of [30,45])for(const [profile,sigma,high] of [["D",3,false],["B",.75,false],["C",3,true],["A",.75,true]]){
 const teams=sizes[size].map(ids=>[...ids]),initial=teams.map(ids=>new Set(ids)),counts=Array(6).fill(0),checks=Array(6).fill(0),points=Array(6).fill(0),history=new Map();
 for(let i=0;i<13;i++){
 const actual=weeks[i];for(let t=0;t<6;t++)points[t]+=score(teams[t],actual)/13;
 for(const [id,v] of actual)history.set(id,(history.get(id)??0)+v);
 if(i===12)break;
 for(let j=0;j<6;j++){const t=(j+i)%6;if(!(t===5&&high)&&(i+1)%4!==0)continue;checks[t]++;const on=new Set(teams.flat());const values=new Map(eligible.map(p=>[p.id,Math.max(0,(3*p.known+history.get(p.id))/(4+i)+(t===5?sigma:3)*noise(seed,t,p.id,"scout"))]));const before=score(teams[t],values,true);let best=null;
 for(const pos of positions){const incoming=eligible.filter(p=>p.pos===pos&&!on.has(p.id)).sort((a,b)=>values.get(b.id)-values.get(a.id)||a.id.localeCompare(b.id)).slice(0,2);const outgoing=teams[t].filter(id=>w.get(id).pos===pos).sort((a,b)=>(values.get(a)??0)-(values.get(b)??0)||a.localeCompare(b)).slice(0,2);for(const p of incoming)for(const out of outgoing){const ids=teams[t].map(id=>id===out?p.id:id),gain=score(ids,values,true)-before;if(gain>.25&&(!best||gain>best.gain))best={ids,gain};}}
 if(best){teams[t]=best.ids;counts[t]++;}if(new Set(teams.flat()).size!==6*size)throw Error("duplicate/capacity");
 }
 }
 rows.push({seed,size,profile,focusScore:points[5],relative:points[5]-points.slice(0,5).reduce((a,b)=>a+b,0)/5,checks:checks[5],moves:counts[5],leagueMoves:counts.reduce((a,b)=>a+b,0),initialKept:teams[5].filter(id=>initial[5].has(id)).length,rank:1+points.filter(p=>p>points[5]).length});
 }
}
return rows;
}
const csv=readFileSync(new URL('../salary/analyses/2026-10-05-salary-simulation-players.csv',import.meta.url),'utf8');
console.log(JSON.stringify(pilot({createCP7bBase,seasonalDevelopment},csv),null,2));
