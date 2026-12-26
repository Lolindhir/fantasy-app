// CP8.13 check (Issue #1344): counts signings of players in NFL years 1-3 with a rookie start salary outside the rookie draft. Run: node cp8_13_rookie_signing_count.mjs SEED A
import {SOURCES,read,patchCore,buildKernel,VARIANTS} from './cp8_mechanics.mjs';
const src=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
const a='const sign=(id,t,kind="veteran")=>{const p=w.get(id);';
if(!src.cp7e.includes(a))throw Error('anchor');
src.cp7e=src.cp7e.replace(a,a+'if(kind!=="rookie"&&p.year<=3&&p.rookieBase!=null)(globalThis.__c??=[]).push({Y,id,year:p.year,kind,base:p.rookieBase,price:priceFA(id)});');
const id=process.argv[3],seed=Number(process.argv[2]),cfg=VARIANTS[id];
const r=buildKernel(src.cp7e,cfg)(cfg,false,Infinity,false)(patchCore(src.core,cfg),src.csv,src.probe,seed,10,30,cfg.slots,[id],-1,'control')[0];
const c=globalThis.__c??[];
console.log(JSON.stringify({seed,id,n:c.length,kinds:[...new Set(c.map(x=>x.kind))],sample:c.slice(0,5)}));
