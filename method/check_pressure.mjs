import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('pressure-rules.json'));
assert.equal(digestCanonicalValue(rules),'789ffa4d38494fa55ce2ed1d46a7404a8c440af58584708d89e07b80554dce51');
const z=JSON.parse(read('../pressure-data.js').split('=')[1].trim().slice(0,-1));
const sum=a=>a.reduce((s,v)=>s+v,0);
const near=(a,b)=>assert(Math.abs(a-b)<.00006,[a,b]);
const distinct=new Set();
assert(z.rows.length>150);
for(const r of z.rows){
  assert(!distinct.has(r.code+r.origin));
  distinct.add(r.code+r.origin);
  assert(r.origin<r.through&&r.through<r.date&&r.date<r.start&&r.start<r.end&&r.end<=rules.end);
  assert.equal(r.volume.length,10);
  assert.equal(r.close.length,12);
  assert(r.mdd<=r.low&&r.low<=Math.min(r.r63,0));
  near(100*(r.exit/r.open-1),r.r63);
  near(100*(r.marketExit/r.marketEntry-1),r.market);
  near((r.pro+r.gap)*14,r.close[10]-r.prev14);
  const wad=sum(r.close.slice(1,11).map((p,i)=>p===r.close[i]?0:p-(p>r.close[i]?Math.min(r.lo[i],r.close[i]):Math.max(r.hi[i],r.close[i]))));
  near(r.wad,wad);
  if(r.trend){
    assert(r.trend.signal>=r.date&&r.trend.signal<r.trend.start&&r.trend.start<r.end);
    near(r.trend.ret,100*(r.exit/r.trend.price-1));
  }
  for(const k of rules.actors){
    const a=r[k],ratio=(i,j)=>100*sum(a.qty.slice(i,j))/sum(r.volume.slice(i,j));
    assert.equal(a.qty.length,10);
    a.qty.forEach((v,i)=>assert(Math.abs(v)<=r.volume[i]));
    const x=ratio(0,5),y=ratio(5,10);
    near(x,a.before);
    rules.sizes.forEach((n,i)=>near(ratio(-n),a.strength[i]));
    assert.equal(a.phase,x>0?(y>0?'persistent':'lost'):y>0?'switch':y>x?'slowing':'selling');
    assert.equal(a.absorb,y<=-rules.strong&&r.close[10]>=r.close[5]);
    if(a.stop){
      const s=a.stop;
      assert(s.through<s.signal&&s.signal<s.date&&r.start<s.date&&s.date<=r.end);
      near(s.ret,100*(s.price/r.open-1));
    }
  }
}
for(const k of rules.actors){
  const pairs=z.windows[k];
  const matched=pairs['10'].n;
  for(const days of [5,10,15,20]){
    const t=pairs[days];
    assert.equal(t.n,matched);
    assert.equal(t.n,t.pos.n+t.rest.n);
  }
  assert.equal(Object.keys(z.control[k].omit).length,8);
  for(const mode of ['all','below']){
    const rows=z.rows.filter(r=>mode==='all'||r.close[11]<=r.close[0]);
    const c=z.diagnostics[k][mode];
    assert.equal(c.positive.n+c.other.n,rows.length);
    for(const group of ['positive','other']){
      const a=rows.filter(r=>(r[k].strength[2]>0)===(group==='positive'));
      assert.equal(c[group].outperform,a.filter(r=>r.r63>r.market).length);
    }
  }
  for(const [phase,m] of Object.entries(z.stats[k])){
    const rows=z.rows.filter(r=>r[k].phase===phase);
    assert.equal(rows.length,m.n);
    assert.equal(rows.filter(r=>r.r63>0).length,m.up);
    assert.equal(rows.filter(r=>r.lowDay<=5).length,m.near);
  }
  let n=0,up=0,base=0,classified=0;
  for(const r of z.rows.filter(r=>Number(r.date.slice(0,4))>=rules.walkStart)){
    const prev=z.rows.filter(a=>a.code===r.code&&a.end.slice(0,4)<r.date.slice(0,4));
    const same=prev.filter(a=>a[k].phase===r[k].phase);
    const vote=x=>2*x.filter(v=>v.r63>0).length>=x.length;
    const truth=r.r63>0;
    n++;up+=truth;base+=vote(prev)===truth;classified+=vote(same.length?same:prev)===truth;
  }
  assert.deepEqual(z.walk[k],{n,up,base,classified});
}
console.log('OK: daily net flows, OHLC indicators, timing, matched exits, phases and annual walk-forward');
