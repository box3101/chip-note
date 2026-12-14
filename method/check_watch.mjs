import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const file=new URL('../watch-data.js',import.meta.url);
assert.ok(existsSync(file),'Missing monthly screens');
const d=JSON.parse(readFileSync(file,'utf8').split('=',2)[1].trim().slice(0,-1));
const {months,rows,walk}=d;
assert.equal(months.length,116);
assert.equal(months[0].date,'2016-12-29');
assert.ok(months.at(-1).date.startsWith('2026-07'));
const avg=a=>a.reduce((s,x)=>s+x,0)/a.length;
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-6,[a,b]);
for(const m of months){
  assert.ok(m.list.length<=20&&m.list.length===Math.min(m.qualified,20));
  assert.ok(m.qualified<=m.known&&m.known<=191);
  assert.equal(m.list.length,new Set(m.list.map(x=>x.code)).size);
  for(const [i,r] of m.list.entries()){
    assert.ok(r.g1>0&&r.g2>0&&r.margin>r.prior&&r.margin>0);
    assert.ok(r.receipt.slice(0,8)<m.date.replaceAll('-',''));
    if(i)assert.ok(Math.min(r.g1,r.g2)<=Math.min(m.list[i-1].g1,m.list[i-1].g2));
  }
}
assert.equal(rows.length,1712);
assert.equal(rows.filter(x=>x.buy).length,666);
assert.equal(rows.filter(x=>x.big).length,264);
for(const r of rows){
  const m=months[r.month],a=new Date(r.origin);
  a.setUTCDate(0);
  assert.equal(m.date.slice(0,7),a.toISOString().slice(0,7));
  assert.ok(m.date<r.origin&&r.origin<r.date&&r.date<r.start&&r.start<r.end);
  assert.equal(m.list.some(x=>x.code===r.code),r.pick===true);
  assert.equal(r.big,r.r63>=20);
  if(r.pick!==null){
    assert.equal(r.pick,r.rank!==null&&r.rank<=20);
    assert.ok(r.receipt.slice(0,8)<m.date.replaceAll('-',''));
    assert.equal(r.cool,r.price===null?null:r.price<=r.g2);
  }
  if(r.stop){
    assert.ok(r.start<=r.trigger&&r.trigger<r.exit&&r.exit<=r.end);
    assert.ok(r.low<=-10&&r.exitDay>=2&&r.exitDay<=63);
  }else assert.equal(r.cash,r.r63);
}
for(const [i,g] of [rows,rows.filter(r=>r.buy)].entries()){
  const pool=g.filter(r=>r.pick!==null);
  const errors=pool.filter(r=>r.date>='2020').map(r=>{
    const train=pool.filter(x=>x.end.slice(0,4)<r.date.slice(0,4));
    const sub=train.filter(x=>x.pick===r.pick);
    const e=a=>((a.filter(x=>x.big).length+1)/(a.length+2)-Number(r.big))**2;
    return [e(train),e(sub.length>=10?sub:train)];
  });
  assert.equal(walk[i].n,errors.length);
  near(walk[i].base,avg(errors.map(x=>x[0])));
  near(walk[i].model,avg(errors.map(x=>x[1])));
  const diff=[];
  for(const date of new Set(pool.map(x=>x.date))){
    const both=[true,false].map(flag=>pool.filter(x=>x.date===date&&x.pick===flag).map(x=>+x.big));
    if(both.every(a=>a.length))diff.push(avg(both[0])-avg(both[1]));
  }
  assert.equal(walk[i].pairs,diff.length);
  if(diff.length)near(walk[i].gap,100*avg(diff));
}
console.log('OK: 116 monthly screens, previous-month membership, 1712 outcomes, exits and annual probabilities');
