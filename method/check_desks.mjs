import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('desks-rules.json'));
assert.equal(digestCanonicalValue(rules),'4cdafe51916a8b3462dba060debd9a4ed9f6ee6121b0b7f813bb91afc9b12912');
const data=JSON.parse(read('../desks-data.js').split('=')[1].trim().slice(0,-1));
const earlier=JSON.parse(read('../pressure-data.js').split('=')[1].trim().slice(0,-1)).rows;
assert.equal(Object.keys(data.names).length,199);
assert.equal(data.core.length,8);
const sum=a=>a.reduce((x,y)=>x+y,0);
const med=a=>a.toSorted((x,y)=>x-y).slice(Math.floor((a.length-1)/2),Math.floor(a.length/2)+1);
for(const n of rules.days){
  const {rows,results,excluded,total}=data.windows[n], seen=new Set();
  assert.equal(rows.length+sum(Object.values(excluded)),total);
  for(const r of rows){
    const key=r.code+r.origin;
    assert(!seen.has(key)&&data.names[r.code]);
    seen.add(key);
    assert(r.origin>=rules.start&&r.origin<r.through&&r.through<r.date&&r.date<r.start&&r.start<r.end&&r.end<=rules.cutoff);
    assert.equal(r.flow.length,rules.actors.length);
    assert(r.flow.every(x=>Number.isFinite(x)&&Math.abs(x)<=100));
    assert(r.last<=r.peak&&r.mdd<=r.low&&r.low<=Math.min(0,r.r63));
    assert(r.lowDay>=1&&r.lowDay<=63);
    assert.equal(data.core.includes(r.code),typeof r.match==='boolean');
    if(n===10&&data.core.includes(r.code)){
      const old=earlier.find(x=>x.code===r.code&&x.origin===r.origin);
      for(const k of ['through','date','start','end','r63','market','low','mdd','lowDay','recovery']){
        assert.equal(r[k],old[k],r.code+' '+r.origin+' '+k);
      }
      assert.equal(r.sameSign,(r.flow[0]>0)===(sum(old.institution.qty)>0));
      assert.equal(r.peak<=0,Math.max(...old.close.slice(1))<=old.close[0]);
    }
  }
  const primary=rows.filter(r=>!data.core.includes(r.code)&&r.peak<=0);
  if(n===5){
    for(const r of primary.filter(x=>x.flow[0]>0)){
      assert(r.wait);
      if(r.wait){
        assert(r.start<r.wait.date&&r.wait.date<r.end);
        assert(Math.abs((1+r.r63/100)/(1+r.wait.move/100)*100-100-r.wait.ret)<.001);
      }
    }
  }
  const byDay=Object.values(Object.groupBy(primary,r=>r.origin));
  let count=0,weight=0,diff=0;
  for(const g of byDay){
    const pairs=g.filter(x=>x.flow[0]>0).flatMap(x=>g.filter(y=>y.flow[0]<=0)
      .map(y=>Number(x.r63>0)-Number(y.r63>0)));
    if(pairs.length){
      count+=g.length;
      weight+=pairs.length/g.length;
      diff+=sum(pairs)/g.length;
    }
  }
  assert.equal(count,data.windows[n].matched.n);
  assert(Math.abs(100*diff/weight-data.windows[n].matched.gap)<.00006);
  for(const [i,k] of rules.actors.entries()){
    const v=results[k];
    for(const buy of [true,false]){
      const g=primary.filter(r=>(r.flow[i]>0)===buy),stats=buy?v.buy:v.rest;
      assert.equal(g.length,stats.n);
      assert.equal(g.filter(r=>r.r63>0).length,stats.up);
      assert.equal(g.filter(r=>r.r63>r.market).length,stats.beat);
      const p=med(g.map(r=>r.r63));
      assert(Math.abs(sum(p)/p.length-stats.median)<.00006);
    }
    const w={n:0,up:0,base:0,hit:0,fallback:0};
    const vote=g=>g.filter(r=>r.r63>0).length>=g.length/2;
    for(const t of primary){
      const year=Number(t.date.slice(0,4));
      if(year<rules.walk)continue;
      const train=primary.filter(r=>Number(r.end.slice(0,4))<year);
      const same=train.filter(r=>(r.flow[i]>0)===(t.flow[i]>0));
      const skip=same.length<rules.minimum;
      w.n++;w.up+=Number(t.r63>0);
      w.base+=Number(vote(train)===(t.r63>0));
      w.fallback+=Number(skip);
      w.hit+=Number(vote(skip?train:same)===(t.r63>0));
    }
    assert.deepEqual(v.walk,w);
  }
  console.log(n,'days',rows.length,'events',primary.length,'strict, outside original eight');
}
