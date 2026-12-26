#!/usr/bin/env node
// CP7e.2 activity pilot (unvalidated checkpoint), derived from CP7d.3 v2; no rating/projection inputs to salary, no live writers.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const read=(p,sha)=>{const s=readFileSync(new URL(p,import.meta.url));if(createHash('sha1').update('blob '+s.length+'\0').update(s).digest('hex')!==sha)throw Error('source blob mismatch '+p);return s.toString('utf8');};

function evaluate(source,csv,probe,seed=11,seasons=5,startSize=30,slots=45,modes=['S0','A','B','C'],focus=-1,skill='control',activity='low'){
const strip=s=>s.replace(/^#![^\n]*\n/,"").replace(/^import .*?;\n/gm,"").split("const self=fileURLToPath(import.meta.url);")[0].replace(/^export \{[\s\S]*?\};/gm,"").replace(/^export function /gm,"function ");
const f=new Function(strip(source)+"\nreturn {createCP7bBase,lineup,seasonalDevelopment,applyDynamicSalary,newRookies,annual,contract,initialVintage};")();
const cut=new Function(strip(probe)+"\nreturn cut;")();
const {lineup,seasonalDevelopment,applyDynamicSalary,newRookies,annual,contract}=f;
const initial=f.createCP7bBase(csv,seed,.25);
const P=new Map(csv.trim().split(/\r?\n/).slice(1).map(l=>{const a=l.split(";");return [a[0],Number(a[6])]}));
const assert=(x,m)=>{if(!x)throw Error(m)};
const rnd=x=>{const n=Math.floor(x);return x-n===.5?n+n%2:Math.round(x)};
const top=(a,n)=>a.slice().sort((x,y)=>y-x).slice(0,n).reduce((s,x)=>s+x,0);
const pct=y=>y<=1?.0025:y===2?.003:y===3?.0035:y===4?.004:y<=7?.0045:.005;
const dpct=(r,n)=>r==null?.0025:.003+.032*Math.pow(Math.max(0,1-(r-1)/(n-1)),3.5);
const salaryV1=h=>{const [a,b,c]=h.slice(-3).reverse();if(a===0&&b===0)return 0;const m=Math.max(a,b,c),floor=m*(a===m?.5:b===m?.33:.17),q=(Math.max(a,floor)+Math.max(b,floor)+Math.max(c,floor))/60;return rnd(5e7*(q>1?1+2*(q-1):Math.max(0,q)**2));};
assert(salaryV1([0,0,20])===22222222,"floor v1");
assert(salaryV1([20,0,0])===0,"zero newest 2");
assert(salaryV1([30,30,30])===100000000,"above 20");
const worldCap=(w,factor)=>rnd(top([...w.values()].map(p=>p.price),120)*factor/6);
// Nested common starts: same 20-player cores, round-robin cheapest positive-index depth.
const assigned=new Set(initial.teams.flatMap(t=>t.players));
for(let depth=20;depth<startSize;depth++)for(const t of initial.teams){
const p=[...initial.world.values()].filter(p=>p.active&&!assigned.has(p.id)&&p.known>0).sort((a,b)=>a.price-b.price||b.known-a.known||a.id.localeCompare(b.id))[0];
assert(p,'initial supply');t.players.push(p.id);assigned.add(p.id);initial.contracts.set(p.id,f.initialVintage(p,t.id,seed,.25));
}
const startIds=new Set(initial.teams.flatMap(t=>t.players));
const result=[];
const signalNoise=(team,id,year,channel)=>{let h=2166136261;for(const c of seed+'|'+team+'|'+id+'|'+year+'|'+channel){h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;}let x=h||1;const next=()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)+1)/4294967297;};return Math.sqrt(-2*Math.log(next()))*Math.cos(2*Math.PI*next());};
const sigma=(t,channel)=>t.id===focus&&(skill==='joint'||skill===channel)?0.75:3;
const noisy=(t,p,year,channel,base)=>Math.max(.001,base+sigma(t,channel)*signalNoise(t.id,p.id,year,channel));

for(const mode of modes){
const s0=mode==="S0",retained=mode==="B",fixed=mode==="C",max=s0?30:slots;
const w=new Map([...initial.world].map(([id,p])=>[id,{...p,h:[...p.h]}]));
const ts=initial.teams.map(t=>({...t,strategy:'reload',players:[...t.players],taxi:[]}));
let ledger=new Map([...initial.contracts].map(([id,c])=>[id,{...c,acquired:2026}])),debt=[],released=new Map(),banned=new Set();
let prevCap=s0?worldCap(new Map([...w].map(([id,p])=>[id,{price:P.get(id)??0}])),.9):worldCap(w,.9),prevRanks=ts.map(t=>lineup(t.players,w).score);
const draftOrigin=new Map(),cohort=new Map(ts.flatMap(t=>t.players.map(id=>[id,{owner:t.id,since:2026}]))),years=[];
let Y=2027;
const owners=()=>{const m=new Map();for(const t of ts)for(const id of t.players){assert(!m.has(id),"duplicate owner "+id);m.set(id,t.id);}return m;};
const sal=(id,y=Y)=>{const c=ledger.get(id);if(!c||s0)return y===Y?(released.get(id)??w.get(id).price):0;if(y===c.overrideYear)return c.overrideSalary;if(y<c.start||y>c.end)return 0;return c.kind==='rookie'?Math.max(annual(c,y,.25),rnd(prevCap*pct(w.get(id).year+y-Y))):annual(c,y,.25);};
const obligation=(t,y=Y)=>debt.filter(d=>d.owner===t.id&&d.year===y).reduce((a,d)=>a+d.amount,0);
const salaryFor=(id,y=Y)=>ledger.has(id)?sal(id,y):y===Y?(released.get(id)??w.get(id).price):0;
const used=(ids,y=Y)=>top(ids.map(id=>salaryFor(id,y)),s0?20:ids.length);
const due=(t,ids=t.players,y=Y)=>used(ids,y)+obligation(t,y);
const activeIds=(ids,taxi=[])=>ids.filter(id=>!taxi.includes(id));
const line=(ids,taxi=[])=>lineup(activeIds(ids,taxi),w);
let frozenTaxi=null; const taxiFor=ids=>{if(!s0)return []; if(frozenTaxi){return ids.filter(id=>frozenTaxi.has(id));}const st=new Set(lineup(ids,w).ids);return ids.filter(id=>w.get(id).year===1&&!st.has(id)).sort((a,b)=>w.get(b).scout-w.get(a).scout||a.localeCompare(b)).slice(0,2);};
const valid=ids=>{const taxi=taxiFor(ids);return ids.length-taxi.length<=max&&line(ids,taxi).valid&&new Set(ids).size===ids.length};
let perceived=new Map(),weeklySignal=null;
const view=t=>{if(!perceived.has(t.id))perceived.set(t.id,new Map());const cache=perceived.get(t.id);return {get:id=>{if(!cache.has(id)){const p=w.get(id);cache.set(id,{...p,known:p.known>0?noisy(t,p,Y,'roster',weeklySignal?.get(id)??p.known):0,scout:noisy(t,p,Y,'roster',p.scout)});}return cache.get(id);}};};
const pline=(ids,t)=>lineup(activeIds(ids,taxiFor(ids)),view(t));
const val=(ids,t)=>{const l=pline(ids,t);if(!l.valid)return -1e9;const st=new Set(l.ids),bench=ids.filter(id=>!st.has(id)).map(id=>view(t).get(id).known).sort((a,b)=>b-a).slice(0,6).reduce((a,b)=>a+b,0);const young=ids.reduce((a,id)=>a+(w.get(id).year<=4?(5-w.get(id).year)*Math.max(0,view(t).get(id).scout)*.28:0),0);const wt={all_in:[1.5,.1,.1],rebuild:[.7,.52,.14],reload:[1.1,.27,.14],flex:[.93,.31,.2]}[t.strategy]??[1.1,.27,.14];return wt[0]*l.score+wt[1]*young+.055*bench-wt[2]*used(ids)/1e6;};
const priceFA=id=>released.get(id)??w.get(id).price;
const sign=(id,t,kind="veteran")=>{const p=w.get(id);if(!s0){const rookie=p.year<=3&&p.rookieBase!=null;let c=contract(id,t.id,rookie?Y-(p.year-1):Y,rookie?'rookie':'veteran',Math.max(1,rookie?p.rookieBase:priceFA(id)));c.acquired=Y;c.draftRound=p.draftRound??null;if(!fixed&&!rookie)c.end=Y;c.overrideYear=Y;c.overrideSalary=priceFA(id);ledger.set(id,c);}cohort.set(id,{owner:t.id,since:Y});};
const quote=(id,t)=>{const c=ledger.get(id),p=w.get(id),a=salaryFor(id);if(s0||(!retained&&!fixed))return {annual:a,now:0,futureDebt:0,dead:{},activeAfterCut:null};
const terms={};for(let y=Y;y<=Math.max(Y,c.end);y++)terms[y]=sal(id,y);
const opts={mode:retained?"retained_cycle":"guaranteed_vintage",year:Y,salary:terms};
if(retained){opts.tenure=Math.max(0,Y-(c.acquired??Y));opts.floor=rnd(prevCap*pct(p.year));}
else{opts.start=c.start;opts.guarantees=c.kind==="rookie"&&c.draftRound!=null?(c.draftRound<=2?[1,1,1]:c.draftRound<=4?[1,1,.5]:[1,.5,.25]):[1,.5,.25];}
return cut(opts);};
const free=()=>{const o=owners();return [...w.values()].filter(p=>p.active&&!o.has(p.id)&&!banned.has(p.id));};
function drop(t,id,reason,events,cap){const before=due(t),q=quote(id,t);t.players=t.players.filter(x=>x!==id);ledger.delete(id);cohort.delete(id);for(const [y,v] of Object.entries(q.dead))if(v)debt.push({owner:t.id,id,year:+y,amount:v,reason});if(retained)released.set(id,q.activeAfterCut);if(fixed)banned.add(id);events.push({team:t.id,id,reason,salary:q.annual,deadNow:q.now,deadFuture:q.futureDebt,activeAfterCut:q.activeAfterCut,before,after:due(t),netRelief:before-due(t),cap});}
function trim(t,cap,events){while(t.players.length-taxiFor(t.players).length>max){const opts=t.players.map(id=>({id,ids:t.players.filter(x=>x!==id)})).filter(x=>line(x.ids,taxiFor(x.ids)).valid).map(x=>({...x,v:val(x.ids,t)-quote(x.id,t).now/1e7})).sort((a,b)=>b.v-a.v||a.id.localeCompare(b.id));if(!opts.length)throw Error("capacity no choice");drop(t,opts[0].id,"capacity",events,cap);}}
function repair(t,cap,events){for(let k=0;k<8&&!line(t.players,taxiFor(t.players)).valid;k++){const old=line(t.players,taxiFor(t.players));let best=null;for(const p of free().filter(p=>p.known>0)){const ids=[...t.players,p.id];if(!s0&&ids.length-taxiFor(ids).length>max)continue;const l=line(ids,taxiFor(ids));const cnt=["QB","RB","WR","TE","K"].reduce((n,pos)=>n+Math.min(pos==="K"?1:2,ids.filter(id=>w.get(id).pos===pos&&w.get(id).known>0).length),0);const score=(l.valid?1000+l.score:cnt*100+ids.filter(id=>["RB","WR","TE"].includes(w.get(id).pos)&&w.get(id).known>0).length)+p.known*.1-priceFA(p.id)/1e7;if(!best||score>best.score)best={p,score};}if(!best)break;t.players.push(best.p.id);sign(best.p.id,t);events.push({team:t.id,id:best.p.id,reason:"coverage-repair",salary:salaryFor(best.p.id)});}return line(t.players,taxiFor(t.players)).valid;}
for(let k=0;k<seasons;k++){Y=2027+k;frozenTaxi=null;weeklySignal=null;perceived=new Map();released.clear();banned.clear();debt=debt.filter(d=>d.year>=Y);
if(k)seasonalDevelopment(w,seed,k);
if(s0){for(const p of w.values())p.price=!k?(P.get(p.id)??0):p.active?salaryV1(p.h):0;}
else if(k)applyDynamicSalary(w,prevCap);
const events=[],trades=[],fa=[],draftEvents=[];const preDraft=ts.map(t=>({team:t.id,roster:t.players.length,used:due(t),index:line(t.players,taxiFor(t.players)).score}));
for(const t of ts){
for(const id of [...t.players]){const p=w.get(id),c=ledger.get(id);if(!p.active){if(s0){drop(t,id,"NFL-exit",events,prevCap);continue;} // experimental ordinary cut on exit, expired deals carry no guarantee
 if(c.end<Y){t.players=t.players.filter(x=>x!==id);ledger.delete(id);cohort.delete(id);events.push({team:t.id,id,reason:"NFL-exit-expired",salary:0,deadNow:0,deadFuture:0,netRelief:0});}else drop(t,id,"NFL-exit",events,prevCap);continue;}
if(s0)continue;
if((!fixed&&c.kind==="veteran")||c.end<Y){const nc=contract(id,t.id,Y,"veteran",Math.max(1,p.price));nc.acquired=c.acquired??Y;if(!fixed)nc.end=Y;ledger.set(id,nc);}else if(c.kind==="rookie"&&k===0){c.overrideYear=Y;c.overrideSalary=p.price;}
}
repair(t,prevCap,events);trim(t,prevCap,events);assert(line(t.players,taxiFor(t.players)).valid,'coverage after annual repair/trim');
}
const rook=newRookies(w,seed,k+1,30,prevCap);
if(s0)for(const id of [...rook.draftable,...rook.undrafted])w.get(id).price=0;
const sorted=ts.map((t,i)=>({i,score:prevRanks[i]})).sort((a,b)=>b.score-a.score||a.i-b.i).map(x=>x.i);
const order=[sorted[4],sorted[5],sorted[3],sorted[2],sorted[1],sorted[0]],pool=new Set(rook.draftable);
for(let rd=0;rd<5;rd++)for(const [pi,ti] of order.entries()){const t=ts[ti],overall=rd*6+pi+1;const list=[...pool].map(id=>w.get(id));list.sort((a,b)=>noisy(t,b,Y,'draft',b.scout)-noisy(t,a,Y,'draft',a.scout)||a.id.localeCompare(b.id));const p=list[0];pool.delete(p.id);p.draftRound=rd+1;p.draftOverall=overall;if(!s0){p.price=Math.max(rnd(prevCap*pct(1)),rnd(prevCap*(.65*dpct(overall,30)+.35*dpct(p.nflRank,80))));p.rookieBase=p.price;}t.players.push(p.id);sign(p.id,t,"rookie");draftOrigin.set(p.id,{owner:t.id,year:Y});draftEvents.push({team:t.id,id:p.id,round:rd+1,salary:salaryFor(p.id)});trim(t,prevCap,events);}
const cap=worldCap(w,.9);
const opening=ts.map(t=>({team:t.id,used:due(t),index:line(t.players,taxiFor(t.players)).score,roster:t.players.length}));
for(let j=0;j<6;j++){let best=null;for(const seller of ts.filter(t=>due(t)>cap)){const sb=due(seller),sv=val(seller.players,seller);const outs=seller.players.slice().sort((a,b)=>salaryFor(b)-salaryFor(a)).slice(0,8);for(const buyer of ts.filter(t=>t!==seller&&due(t)<=cap)){const bb=due(buyer),bv=val(buyer.players,buyer);const ins=buyer.players.slice().sort((a,b)=>w.get(a).known-w.get(b).known).slice(0,8);for(const a of outs)for(const b of ins){const sx=seller.players.map(id=>id===a?b:id),bx=buyer.players.map(id=>id===b?a:id);if(!valid(sx)||!valid(bx))continue;const relief=sb-due(seller,sx),burden=due(buyer,bx)-bb;if(relief<=0||bb+burden>cap)continue;const q=quote(a,seller),alt=seller.players.filter(id=>id!==a);const altU=valid(alt)?val(alt,seller)-q.now/1e7-q.futureDebt/2e7:sv;const buyerGain=val(bx,buyer)-bv-(retained?.5*Math.max(0,salaryFor(a)-(q.activeAfterCut??salaryFor(a)))/1e7:0);const sellerGain=val(sx,seller)-altU;if(buyerGain<=.1||sellerGain<=.1)continue;const score=Math.min(buyerGain,sellerGain)+.15*(buyerGain+sellerGain);if(!best||score>best.score)best={seller,buyer,a,b,sx,bx,sb,bb,relief,burden,buyerGain,sellerGain,score,q};}}}if(!best)break;const {seller,buyer,a,b,sx,bx,sb,bb,relief,burden,q}=best;const future=[Y+1,Y+2].map(y=>({year:y,sellerBefore:due(seller,seller.players,y),sellerAfter:due(seller,sx,y),buyerBefore:due(buyer,buyer.players,y),buyerAfter:due(buyer,bx,y),buyerFrozenCapHeadroom:cap-due(buyer,bx,y)}));seller.players=sx;buyer.players=bx;for(const [id,t] of [[a,buyer],[b,seller]]){if(ledger.has(id)){ledger.get(id).owner=t.id;ledger.get(id).acquired=Y;}cohort.set(id,{owner:t.id,since:Y});}assert(sb-due(seller)===relief&&due(buyer)-bb===burden,"marginal trade identity");trades.push({seller:seller.id,buyer:buyer.id,a,b,sellerBefore:sb,sellerAfter:due(seller),buyerBefore:bb,buyerAfter:due(buyer),sellerRelief:relief,buyerBurden:burden,sellerCutDebt:q.now,createsDebt:0,future,actualConsent:false});}
for(const t of ts){for(let j=0;j<65&&due(t)>cap;j++){const before=due(t),l0=pline(t.players,t).score;let best=null;for(const id of t.players){const rest=t.players.filter(x=>x!==id),q=quote(id,t);if(rest.length<13||!valid(rest))continue;const after=due(t,rest)+q.now,relief=before-after;if(relief<=0)continue;const loss=Math.max(0,l0-pline(rest,t).score);const score=relief/(1+3*loss);if(!best||score>best.score)best={id,score,relief};}if(!best){const pool=free().filter(p=>p.known>0);for(const id of t.players){const rest=t.players.filter(x=>x!==id),q=quote(id,t);const candidates=pool.filter(p=>p.pos===w.get(id).pos).sort((a,b)=>priceFA(a.id)-priceFA(b.id)||b.known-a.known).slice(0,15);for(const p of candidates){const ids=[...rest,p.id];if(!valid(ids))continue;const after=due(t,ids)+q.now,relief=before-after;if(relief<=0)continue;const loss=Math.max(0,l0-pline(ids,t).score),score=relief/(1+3*loss);if(!best||score>best.score)best={id,incoming:p.id,score,relief};}}}if(!best)break;drop(t,best.id,'cap',events,cap);if(best.incoming){const beforeAdd=due(t);t.players.push(best.incoming);sign(best.incoming,t);events.push({team:t.id,id:best.incoming,reason:'cap-replacement',salary:salaryFor(best.incoming),before:beforeAdd,after:due(t),buyerBurden:due(t)-beforeAdd,cap});}assert(before-due(t)===best.relief,'cut marginal identity');}}
const deadline=ts.map(t=>({team:t.id,used:due(t),legal:due(t)<=cap&&valid(t.players),roster:t.players.length,index:line(t.players,taxiFor(t.players)).score,dead:obligation(t),future:[Y+1,Y+2].map(y=>({year:y,scheduled:due(t,t.players,y),dead:obligation(t,y),frozenCapHeadroom:cap-due(t,t.players,y)}))}));
const legal=deadline.every(t=>t.legal);
if(legal){ // optional common five-round FA window, reverse prior index as proxy (real S0 uses All-Time order).
for(let rd=0;rd<5;rd++)for(const ti of sorted.slice().reverse()){const t=ts[ti],before=due(t),oldVal=val(t.players,t);let best=null;for(const p of free().filter(p=>p.known>0).sort((a,b)=>view(t).get(b.id).known-view(t).get(a.id).known||a.id.localeCompare(b.id)).slice(0,35)){const ids=[...t.players,p.id];if(!valid(ids))continue;const after=due(t,ids);if(!s0&&after>cap)continue;const gain=val(ids,t)-oldVal;if(gain<=0)continue;if(!best||gain>best.gain)best={p,gain,after};}if(!best)continue;t.players.push(best.p.id);sign(best.p.id,t);fa.push({team:t.id,id:best.p.id,before,after:due(t),burden:due(t)-before,cap});}}
// Ex-post diagnostic only: same next-season realized career path, not accessible to decision code.
const nextWorld=new Map([...w].map(([id,p])=>[id,{...p,h:[...p.h]}]));seasonalDevelopment(nextWorld,seed,k+1);

const weekly=ts.map(t=>({team:t.id,checks:0,moves:0,adds:0,swaps:0,score:0,deadNow:0,deadFuture:0,transactions:[]}));
if(legal){
  // Synthetic 13-game season. Decisions use only past observations; outcome is ex-post best ball.
  frozenTaxi=new Set(ts.flatMap(t=>taxiFor(t.players)));
  const total=new Map(),actual=new Map();
  const partialScore=(ids,values)=>{
    const avail=ids.filter(id=>!frozenTaxi.has(id)).map(id=>({id,pos:w.get(id).pos,v:values.get(id)??0})).filter(p=>p.v>0);
    const used=new Set();let score=0;
    for(const [pos,n] of [['QB',2],['RB',2],['WR',2],['TE',2],['K',1]])for(const p of avail.filter(p=>p.pos===pos).sort((a,b)=>b.v-a.v||a.id.localeCompare(b.id)).slice(0,n)){used.add(p.id);score+=p.v;}
    for(const p of avail.filter(p=>['RB','WR','TE'].includes(p.pos)&&!used.has(p.id)).sort((a,b)=>b.v-a.v||a.id.localeCompare(b.id)).slice(0,4))score+=p.v;
    return score;
  };
  for(let week=1;week<=13;week++){
    actual.clear();
    for(const p of w.values())if(p.active){const n=nextWorld.get(p.id);const v=n.active?Math.max(0,n.realized+signalNoise(99,p.id,Y,'week'+week)*2.5):0;actual.set(p.id,v);total.set(p.id,(total.get(p.id)??0)+v);}
    for(const t of ts)weekly[t.id].score+=partialScore(t.players,actual)/13;
    if(week===13)break;
    weeklySignal=new Map([...total].map(([id,sum])=>[id,(3*w.get(id).known+sum)/(3+week)]));
    perceived=new Map();
    for(let i=0;i<6;i++){
      const t=ts[(i+week+k)%6],z=weekly[t.id];
      if(!(t.id===focus&&activity==='high')&&week%4!==0)continue;
      z.checks++;
      const old=val(t.players,t),before=due(t);let best=null;
      const candidates=free().filter(p=>p.known>0);
      for(const pos of ['QB','RB','WR','TE','K']){
        const ins=candidates.filter(p=>p.pos===pos).sort((a,b)=>view(t).get(b.id).known-view(t).get(a.id).known||a.id.localeCompare(b.id)).slice(0,2);
        const outs=t.players.filter(id=>!frozenTaxi.has(id)&&w.get(id).pos===pos).sort((a,b)=>view(t).get(a).known-view(t).get(b).known||a.localeCompare(b)).slice(0,2);
        for(const p of ins)for(const out of [null,...outs]){
          const ids=[...t.players.filter(id=>id!==out),p.id];if(!valid(ids))continue;
          const q=out?quote(out,t):{now:0,futureDebt:0};
          const after=due(t,ids)+q.now;
          if(!s0&&after>cap)continue;
          const gain=val(ids,t)-old-q.now/1e7-q.futureDebt/2e7;
          if(gain<=.25)continue;
          if(!best||gain>best.gain)best={p,out,q,after,gain};
        }
      }
      if(!best)continue;
      if(best.out){drop(t,best.out,'weekly-waiver',events,cap);z.swaps++;}else z.adds++;
      const beforeAdd=due(t);
      t.players.push(best.p.id);sign(best.p.id,t);
      assert(due(t)===best.after,'weekly cap identity');assert(valid(t.players),'weekly coverage/capacity');
      assert(s0||due(t)<=cap,'weekly cap compliance');owners();
      z.moves++;z.deadNow+=best.q.now;z.deadFuture+=best.q.futureDebt;
      z.transactions.push({week,in:best.p.id,out:best.out,before,after:due(t),buyerBurden:due(t)-beforeAdd,sellerRelief:before-beforeAdd,deadNow:best.q.now,deadFuture:best.q.futureDebt,cap,future:[Y+1,Y+2].map(y=>({year:y,scheduled:due(t,t.players,y),dead:obligation(t,y),frozenCapHeadroom:cap-due(t,t.players,y)}))});
    }
  }
  weeklySignal=null;perceived=new Map();
}

const outcome=(ids,taxi)=>{const pool=ids.filter(id=>!taxi.includes(id)).map(id=>nextWorld.get(id)).filter(p=>p.active&&p.realized>0),selected=new Set();let score=0,filled=0;for(const [pos,n] of [['QB',2],['RB',2],['WR',2],['TE',2],['K',1]])for(const p of pool.filter(p=>p.pos===pos).sort((a,b)=>b.realized-a.realized||a.id.localeCompare(b.id)).slice(0,n)){score+=p.realized;filled++;selected.add(p.id);}for(const p of pool.filter(p=>['RB','WR','TE'].includes(p.pos)&&!selected.has(p.id)).sort((a,b)=>b.realized-a.realized||a.id.localeCompare(b.id)).slice(0,4)){score+=p.realized;filled++;}return {score,filled};};
let careerHash=2166136261;for(const p of nextWorld.values()){const line=[p.id,p.active,p.year,p.realized,p.talent].join('|');for(const c of line)careerHash=Math.imul(careerHash^c.charCodeAt(0),16777619)>>>0;}
const owned=owners();const end=ts.map(t=>{const taxi=taxiFor(t.players);return {team:t.id,used:due(t),over:due(t)>cap,regular:t.players.length-taxi.length,taxi:taxi.length,ir:0,roster:t.players.length,index:line(t.players,taxi).score,dead:obligation(t),futureDebt:debt.filter(d=>d.owner===t.id&&d.year>Y).reduce((s,d)=>s+d.amount,0),ids:[...t.players],outcome:outcome(t.players,taxi)};});
assert(end.every(t=>t.regular<=max&&t.taxi<=(s0?2:0)),"capacity");const starters=new Set(ts.flatMap(t=>line(t.players,taxiFor(t.players)).ids));const eligible=[...draftOrigin].filter(([id,o])=>o.year<=Y-2);const kept=eligible.filter(([id,o])=>cohort.get(id)?.owner===o.owner&&cohort.get(id)?.since===o.year);
years.push({year:Y,careerHash,cap,legal,weekly,preDraft,opening,deadline,end,events,trades,fa,draftEvents,retention:{tenure3:[...cohort.values()].filter(o=>Y-o.since>=3).length,tenure5:[...cohort.values()].filter(o=>Y-o.since>=5).length,tenure8:[...cohort.values()].filter(o=>Y-o.since>=8).length,initial:[...cohort].filter(([id,o])=>startIds.has(id)&&o.since===2026).length,activeInitial:[...startIds].filter(id=>w.get(id).active).length,draftedEligible:eligible.length,draftedKept:kept.length,draftedStarter:kept.filter(([id])=>starters.has(id)).length},freeMarket:{available:free().length,known8plus:free().filter(p=>p.known>=8).length}});prevRanks=end.map(t=>t.index);prevCap=cap;if(!legal)break;
}
result.push({seed,mode,focus,skill,activity,startSize,slots:max,years,legal:years.length===seasons&&years.every(y=>y.legal)});
}
return result;
}

const [seed=11,seasons=5,startSize=30,slots=45]=process.argv.slice(2,6).map(Number);const modes=process.argv[6]?.split(',')??['S0','A','B','C'];const focus=Number(process.argv[7]??-1),skill=process.argv[8]??'control';console.log(JSON.stringify(evaluate(read('../salary/simulation/cp6r_45slot_trade_strategy.mjs','d874d24f3d109ec6711f39e9145ec7a98fa81425'),read('../salary/analyses/2026-10-05-salary-simulation-players.csv','96ef8deac5930ffc3dc84dbf12cbbf4719c58489'),read('./deadcap_contract_probe.mjs','053c027050339255e3f3df013fb16d4e09ca9ab2'),seed,seasons,startSize,slots,modes,focus,skill,process.argv[9]??'low'),null,2));
