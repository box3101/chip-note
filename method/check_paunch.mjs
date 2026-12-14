import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rule=JSON.parse(read('paunch-rules.json'));
assert.equal(digestCanonicalValue(rule),'174addd56aabd1e7934dc71e70d4e02370cf6813a1808308e8d6db1ec51247cd');
const data=f=>JSON.parse(read('../'+f+'-data.js').split('=')[1].trim().slice(0,-1));
const z=data('paunch'),p=data('desks');
const events=p.windows[5].rows.filter(x=>!p.core.includes(x.code)&&x.peak<=0);
const sum=a=>a.reduce((s,x)=>s+x,0);
assert.equal(events.length,422);
assert.equal(z.events.length,events.length);
assert.equal(z.ref.points.length,rule.samples);
const near=(a,b,e=.00006)=>assert(Math.abs(a-b)<e,[a,b]);
let up=0,dn=0,adx=null;
const map=new Map();
for(const [t,plus,minus] of z.ref.moves){
  up=(7*up+plus)/8;
  dn=(7*dn+minus)/8;
  if(up+dn){
    const dx=100*Math.abs(up-dn)/(up+dn);
    adx=adx===null?dx:(7*adx+dx)/8;
    map.set(t,adx);
  }
}
for(const [t,value,y] of z.ref.points){
  near(value,map.get(t));
  near(y,40+(rule.y40-z.ref.pixels[t])/rule.scale);
}
assert.equal(z.ref.points.at(-1)[0],rule.referenceEnd);
for(const [sample,key] of [[true,'train'],[false,'test']]){
  const values=z.ref.points.filter(r=>(r[0]<=rule.trainEnd)===sample);
  assert.equal(values.length,sample?76:47);
  near(z.ref.fit[key],sum(values.map(r=>Math.abs(r[1]-r[2])))/values.length,.00012);
}
assert.deepEqual(z.ref.fit.model,[true,8,8]);
assert(z.ref.fit.test<.3);
for(const series of Object.values(z.charts)){
  for(const k of ['day','week']){
    const a=series[k];
    assert.equal(a.length,rule.samples);
    for(let j=1;j<a.length;j++){
      const [date,price,value,state]=a[j];
      assert(date>a[j-1][0]&&date<=rule.chartEnd&&price>0&&value>=0&&value<=100);
      if(state==='ready')assert(value>40);
      if(state==='turn')assert(value<a[j-1][2]&&a[j-1][3]==='ready');
    }
  }
}
for(const [i,r] of z.events.entries()){
  const a=events[i];
  assert.equal(r.code,a.code);
  assert.equal(r.origin,a.origin);
  assert.equal(r.buy,a.flow[0]>0);
  assert.equal(r.r63,a.r63);
  if(r.trend){
    assert(r.trend.signal>=a.date&&r.trend.signal<r.trend.start&&r.trend.start<a.end);
    near(r.trend.ret,100*(1+r.r63/100)/(1+r.trend.move/100)-100,.002);
  }
  for(const k of ['day','week']){
    if(r[k])assert(a.origin<=r[k]&&r[k]<=a.date);
    if(r[k]&&k==='week')assert.equal(new Date(r[k]).getUTCDay(),5);
  }
}
for(const key of ['day','week','fear']){
  const rows=z.events.filter(r=>r[key]);
  assert.equal(rows.length,z.summary[key].n);
  assert.equal(rows.filter(r=>r.r63>0).length,z.summary[key].up);
  assert.equal(rows.filter(r=>r.buy).length,z.summary[key+'Buy'].n);
  const valid=z.events.filter(r=>key!=='fear'||r.fear!==null);
  const rest=valid.filter(r=>!r[key]);
  assert.equal(rest.filter(r=>r.buy&&r.r63>0).length,z.summary[key+'NoSignalBuy'].up);
  for(const onlyBuy of [true,false]){
    const vote=g=>2*g.filter(r=>r.r63>0).length>=g.length;
    const flag=r=>Boolean(r[key])&&(!onlyBuy||r.buy);
    let hits=0,count=0;
    const sample=valid.map(r=>({...r,...events.find(x=>x.code===r.code&&x.origin===r.origin)}));
    for(const t of sample){
      if(t.date<'2020-01-01')continue;
      const prior=sample.filter(r=>r.end<t.date.slice(0,4)+'-01-01');
      const same=prior.filter(r=>flag(r)===flag(t));
      hits+=Number(vote(same.length<10?prior:same)===(t.r63>0));
      count++;
    }
    const w=z.summary[key+(onlyBuy?'BuyWalk':'Walk')];
    assert.deepEqual([count,hits],[w.n,w.hit]);
  }
}
const crossings=i=>z.ref.points.filter((r,j,a)=>j&&r[i]>40&&a[j-1][i]<=40&&r[0]>rule.trainEnd).map(r=>r[0]);
assert.deepEqual(crossings(1),crossings(2));
console.log('OK: SPY pixels, 8-bar smoothing, 422 dated cases and next-open confirmations');
