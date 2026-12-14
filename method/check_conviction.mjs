import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const file=new URL('../conviction-data.js',import.meta.url);
assert.ok(existsSync(file),'Missing 191-stock factor study');
const data=JSON.parse(readFileSync(file,'utf8').split('=',2)[1].trim().slice(0,-1));
const {rows,keys}=data;
assert.equal(rows.length,666);
assert.equal(new Set(rows.map(x=>x.code+x.date)).size,666);
assert.equal(rows.filter(x=>x.oil).length,429);
assert.equal(rows.filter(x=>x.oil&&x.r63>0).length,230);
assert.equal(rows.filter(x=>x.r63>0).length,323);
const avg=a=>a.reduce((a,b)=>a+b,0)/a.length;
const near=(x,y)=>assert.ok(Math.abs(x-y)<1e-6,[x,y]);
for(const r of rows){
  assert.ok(r.origin<r.through&&r.through<r.date&&r.date<r.start&&r.start<r.end&&r.end<='2026-08-21');
  assert.ok(r.a+r.b>0&&r.va>0&&r.vb>0);
  assert.equal(r.steady,r.a>0&&r.b>0);
  assert.equal(r.rising,BigInt(r.b)*BigInt(r.va)>BigInt(r.a)*BigInt(r.vb));
  assert.equal(r.accel,r.steady&&r.rising);
  assert.equal(r.breadth,[r.pension,r.trust,r.private].filter(Boolean).length>=2);
  assert.equal(r.absorb,r.vb>r.va&&r.firm);
  assert.equal(r.big,r.r63>=20);
  if(r.receipt){
    assert.match(r.currency,/^(KRW|USD)$/);
    const dt=r.receipt.slice(0,8).replace(/(....)(..)(..)/,'$1-$2-$3');
    const age=(Date.parse(r.date)-Date.parse(dt))/86400000;
    assert.ok(age>0&&age<=150);
    assert.equal(r.profit,BigInt(r.op)>BigInt(r.prev));
  }else assert.equal(r.profit,null);
  assert.equal(r.combo,r.profit===null?null:r.accel&&r.profit);
  if(r.etf)assert.equal(r.relative,r.strength>0);
  else assert.equal(r.relative,null);
}
for(const key of keys){
  const pool=rows.filter(x=>x[key]!==null);
  const tested=pool.filter(x=>x.date>='2020');
  const scores=tested.map(r=>{
    const train=pool.filter(x=>x.end.slice(0,4)<r.date.slice(0,4));
    const cohort=train.filter(x=>x[key]===r[key]);
    const err=g=>((1+g.filter(x=>x.big).length)/(2+g.length)-Number(r.big))**2;
    return [err(train),err(cohort.length<10?train:cohort)];
  });
  const w=data.walk[key];
  assert.equal(w.n,scores.length);
  if(scores.length){
    near(w.base,avg(scores.map(x=>x[0])));
    near(w.model,avg(scores.map(x=>x[1])));
  }
  const days=[...new Set(pool.map(x=>x.date))];
  const diffs=[];
  for(const day of days){
    const yes=pool.filter(x=>x.date===day&&x[key]), no=pool.filter(x=>x.date===day&&!x[key]);
    if(yes.length&&no.length)diffs.push(avg(yes.map(x=>+x.big))-avg(no.map(x=>+x.big)));
  }
  assert.equal(w.pairs,diffs.length);
  if(diffs.length)near(w.gap,100*avg(diffs));
}
console.log('OK 666 decisions, flows, volumes, disclosure timing, paired dates and annual probability scores');
