const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const path=require('node:path');
const dir=process.argv[2]||path.resolve(__dirname,'../../../../public/salary-reform');
const d=JSON.parse(fs.readFileSync(path.join(dir,'snapshot.json'),'utf8'));
const elements=new Map();
const el=id=>{if(!elements.has(id))elements.set(id,{id,value:id==='sort'?'price':'',hidden:true,disabled:false,innerHTML:'',textContent:'',attrs:{},setAttribute(k,v){this.attrs[k]=v},getAttribute(k){return this.attrs[k]},scrollIntoView(){}});return elements.get(id)};
(async()=>{
 await vm.runInNewContext(fs.readFileSync(path.join(dir,'app.js'),'utf8'),{document:{getElementById:el},fetch:async()=>({ok:true,json:async()=>d}),confirm:()=>true,Intl,structuredClone,console});
 assert.equal(el('app').hidden,false);
 assert.equal(el('nfl-pool').value,'80');
 el('pick').value='1';el('nfl').value='15';el('nfl').oninput();
 assert.equal(el('draft').disabled,false);const initial=el('rookie-preview').textContent;
 el('nfl-pool').value='100';el('nfl-pool').oninput();assert.equal(el('nfl').max,'100');assert.notEqual(el('rookie-preview').textContent,initial);
 el('nfl').value='101';el('nfl').oninput();assert.equal(el('draft').disabled,true);
 el('nfl').value='';el('nfl').oninput();assert.equal(el('draft').disabled,true);
 el('nfl').value='0';el('nfl').oninput();assert.equal(el('draft').disabled,false);const udfa=el('rookie-preview').textContent;
 el('nfl-pool').value='50';el('nfl-pool').oninput();assert.equal(el('rookie-preview').textContent,udfa);
 el('nfl-pool').value='';el('nfl-pool').oninput();assert.equal(el('draft').disabled,true);
 el('nfl-pool').value='80';el('nfl-pool').oninput();assert.equal(el('draft').disabled,false);
 for(const mode of ['mode-zero','mode-debt']){
 el(mode).onclick();
 for(const t of d.teams){
 el('teams').onclick({target:{closest:()=>({dataset:{team:t.id}})}});
 const html=el('roster').innerHTML;
 const players=d.players.filter(p=>p.owner===t.id);
 assert.equal((html.match(/class="player-row /g)||[]).length,players.length);
 assert.equal((html.match(/class="player-expansion /g)||[]).length,players.length);
 for(const p of players){
 const key='player-detail-'+p.id;
 assert(html.includes('aria-controls="'+key+'"'));assert(html.includes('id="'+key+'" hidden'));
 }
 const key='player-detail-'+players[0].id,toggle={attrs:{'aria-expanded':'false','aria-controls':key},getAttribute(k){return this.attrs[k]},setAttribute(k,v){this.attrs[k]=v}};
 el(key).hidden=true;
 const event={target:{closest:s=>s==='.player-toggle'?toggle:null}};
 el('roster').onclick(event); assert.equal(el(key).hidden,false);assert.equal(toggle.attrs['aria-expanded'],'true');
 el('roster').onclick(event); assert.equal(el(key).hidden,true);assert.equal(toggle.attrs['aria-expanded'],'false');
 assert(html.includes('Haltedauer')&&html.includes('Nettoentlastung')&&html.includes('Performance-Gehalt'));
 }
 }
 console.log('PASS: all six rosters in both modes, display parity, detail expansion/collapse');
})().catch(e=>{console.error(e);process.exit(1)});
