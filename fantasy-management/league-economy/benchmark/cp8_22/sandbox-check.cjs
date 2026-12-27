const assert=require('node:assert/strict');
const path=require('node:path');
const root=path.resolve(__dirname,'../../../..');
const d=require(path.join(root,'public/salary-reform/snapshot.json'));
const e=require(path.join(root,'public/salary-reform/app.js'));
const s=e.stateFrom(d);
assert.equal(d.cap,540802711);
for(const t of d.teams){const l=e.ledger(s,d,t.id);assert.equal(l.payroll,t.payroll);assert.equal(d.oldCap-l.old,t.projected);assert.equal(d.oldCurrentCap-l.current,t.current);assert.deepEqual(e.outlook(s,d,t.id).cuts.map(c=>c.p.id),t.cuts)}
let id=d.teams[0].id, p=s.players.find(p=>p.owner===id&&p.fixed), cut=e.cut(s,d,id,p.id);
let q=cut.players.find(q=>q.id===p.id);assert(!q.fixed&&q.owner===null);assert.equal(q.price,Math.max(p.floor||0,p.performance));assert.equal(cut.teams[id].dead,e.fee(p));
let buyer=d.teams.find(t=>t.name.includes('Dennis')).id;
let trade=e.trade(s,d,id,buyer,[p.id],[]);q=trade.players.find(q=>q.id===p.id);assert(q.fixed&&q.owner===buyer&&q.tenure===0);assert.equal(trade.teams[id].dead,0);
const synthetic={cap:100,oldCap:100,oldCurrentCap:100,teams:[{id:1}],players:[{id:'p',owner:1,price:90,old:90,current:90}]};
let a=e.stateFrom(synthetic);for(const v of [120,105,115,90,110])a=e.transact(a,synthetic,[1],'test',n=>n.players[0].price=v);assert.equal(a.teams[1].debt,40);
const o=e.outlook(s,d,id),settled=e.settle(s,d,id);assert.equal(e.ledger(settled,d,id).payroll,d.cap-o.after);assert.equal(settled.teams[id].debt,0);assert.throws(()=>e.settle(settled,d,id));
let drafted=e.draft(s,d,buyer,1,1,'RB');assert.equal(drafted.players.at(-1).price,d.draft[0][1]);assert.equal(drafted.players.at(-1).term,3);assert.throws(()=>e.draft(drafted,d,buyer,1,1,'RB'));
console.log('PASS: six roster/Cap/outlook parity, trade, irreversible cut, repeated debt, settlement, draft');
