#!/usr/bin/env node
// Independent ex-post replay of exogenous player careers. No effect on choices, salaries or rules.
import {SOURCES,read} from './cp8_mechanics.mjs';
const src=read(SOURCES.core);
const strip=s=>s.replace(/^#![^\n]*\n/,"").replace(/^import .*?;\n/gm,"").split("const self=fileURLToPath(import.meta.url);")[0].replace(/^export \{[\s\S]*?\};/gm,"").replace(/^export function /gm,"function ");
const f=new Function(strip(src)+"\nreturn {createCP7bBase,seasonalDevelopment,newRookies};")();
const csv=read(SOURCES.csv),res={};
for(const seed of [11,29,47,83,101]){
 const w=f.createCP7bBase(csv,seed,.25).world;
 for(let k=0;k<10;k++){
  f.newRookies(w,seed,k+1,30,400e6); // cap only sets prices, not talent/exit/points
  f.seasonalDevelopment(w,seed,k+1);
  let hash=2166136261;
  for(const p of w.values()){const line=[p.id,p.active,p.year,p.realized,p.talent].join('|');for(const c of line)hash=Math.imul(hash^c.charCodeAt(0),16777619)>>>0;}
  res[seed+'-'+(2027+k)]={hash,rookies:Object.fromEntries([...w.values()].filter(p=>!p.initial&&p.year>=2&&p.year<=5).map(p=>[p.id,{realized:p.realized,active:p.active}]))};
 }
}
console.log(JSON.stringify(res));
