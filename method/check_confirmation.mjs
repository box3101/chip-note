import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
import {sameJsonValue} from './rea/comparisonSemantics.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('confirmation-rules.json'));
assert.equal(digestCanonicalValue(rules),'97858595316491f7465eef8e23fdd02ee250055fef41317fb3ca5577fe164f34');
const published=f=>JSON.parse(read('../'+f+'-data.js').split('=')[1].trim().slice(0,-1));
const z=published('confirmation'),flow=published('flow'),audit=JSON.parse(read('confirmation-audit.json'));
assert.equal(z.panel.length+z.excluded.length,flow.flatMap(a=>a.rows).filter(r=>r.date>=rules.panelStart).length);
assert.equal(Object.keys(audit).length,9);
const hit=(a,b)=>a!==null&&b!==null&&Math.abs(a-b)<=5;
for(const [code,grids] of Object.entries(audit)){
  assert.equal(grids.length,3);
  for(const [i,rows] of grids.entries()){
    let last='';
    for(const [start,end,truth,...calls] of rows){
      assert(start>=rules.primaryStart&&start>=last&&start<end&&end<=rules.asOf);
      last=end;
      assert.equal(calls.length,6);
      assert(calls[0]);
      for(const call of calls.slice(3))assert.equal(!!call,!!calls[2]);
    }
    for(const [j,key] of rules.test.entries()){
      const eligible=rows.filter(a=>a[3+j]);
      const m=z.tests[code][i][key];
      assert.equal(m.n,eligible.length);
      assert.equal(m.up,eligible.filter(a=>a[2][2]).length);
      assert.equal(m.right,eligible.filter(a=>a[2][2]===a[3+j][2]).length);
      assert.equal(m.base,eligible.filter(a=>a[2][2]===a[3][2]).length);
      assert.equal(m.lows,eligible.filter(a=>a[2][3]!==null).length);
      assert.equal(m.hits,eligible.filter(a=>hit(a[2][3],a[3+j][3])).length);
      assert.equal(m.baseHits,eligible.filter(a=>hit(a[2][3],a[3][3])).length);
      assert.equal(m.n+m.abstain,rows.length);
    }
  }
}
for(const p of z.panel){
  const src=flow.find(a=>a.code===p.code).rows.find(r=>r.date===p.date);
  assert(p.us<p.date&&p.through<p.date&&p.through===src.through);
  assert.equal(src.buy,p.institution);
  assert.equal(src.r63,p.r63);
  assert.equal(p.low<=rules.bottomDays,p.near);
  assert(p.low>=1&&p.low<=63);
  assert.equal(p.market,p.vix&&p.breadth);
  assert.equal(p.vix,p.delta<0);
  assert.equal(p.breadth,p.net>0);
  assert.equal(p.cycle,p.prediction!==null&&p.prediction<=rules.bottomDays);
  assert(p.lagged===null || typeof p.lagged==='boolean');
  assert.equal(src.low,p.draw);
  assert.equal(p.joint,p.market&&p.institution);
  assert.equal(p.jointCycle,p.joint&&p.cycle);
  assert(p.peerN<=7&&p.peerN>=0&&p.peerHits<=p.peerN);
  if(!p.peerN)assert(sameJsonValue([p.code,p.date],['005930','2018-02-09']));
}
const delayed=z.panel.filter(p=>p.lagged);
assert(sameJsonValue([delayed.length,delayed.filter(p=>p.near).length,delayed.filter(p=>p.r63>0).length],
  [z.delayed.n,z.delayed.near,z.delayed.up]));
// Expected hits if the predicted date (including missing forecasts) is assigned
// to a random eligible block of the same company. No cross-grid pooling.
for(const [i,offset] of rules.offsets.entries()){
  for(const [j,key] of rules.test.entries()){
    let expected=0,called=0,hits=0,n=0;
    for(const [code,grids] of Object.entries(audit)){
      if(code==='KOSPI')continue;
      const rows=grids[i].filter(a=>a[3+j]&&a[2][3]!==null);
      n+=rows.length;
      for(const row of rows){
        const pred=row[3+j][3];
        if(pred===null)continue;
        called++;
        hits+=Number(hit(pred,row[2][3]));
        expected+=rows.filter(a=>hit(pred,a[2][3])).length/rows.length;
      }
    }
    console.log(offset,key,n,called,hits,expected.toFixed(1));
  }
}
for(const key of rules.groups){
  const a=z.panel.filter(r=>key==='all'||r[key]),m=z.groups[key];
  assert(sameJsonValue([a.length,a.filter(r=>r.near).length,a.filter(r=>r.r63>0).length],[m.n,m.near,m.up]));
}
for(const x of Object.values(z.replay)){
  for(const [key,m] of Object.entries(x)){
    assert.equal(m.path.length,97);
    assert.equal(m.path[0],0);
    if(!['legacy','peaks'].includes(key)){
      assert(m.picks.length>0&&m.picks.length<=3);
      for(const [period,confirm] of m.picks)assert(rules.multiples.some(k=>Math.abs(k*period-confirm)<=3));
    }
  }
}
console.log('OK: Q selection, matched forecasts, three offsets, dated panic inputs and combined results');
