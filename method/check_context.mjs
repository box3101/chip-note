import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('context-rules.json'));
assert.equal(digestCanonicalValue(rules),'c8a7848daacec124f4838e64f0971409f7dcb2613b5f96b3da8e5baa2a13e641');
const data=f=>JSON.parse(read('../'+f+'-data.js').split(/=(.*)/s)[1].trim().slice(0,-1));
const z=data('context'),p=data('pressure').rows.filter(r=>rules.companies.includes(r.code));
assert.equal(p.length,46);
assert.equal(z.rows.length,p.length);
const reports=JSON.parse(read('earnings.json'));
const sum=a=>a.reduce((s,x)=>s+x,0);
for(const [i,r] of z.rows.entries()){
  const a=p[i],report=reports[a.code].filter(x=>x.release<a.date).at(-1);
  assert.equal(r.origin,a.origin);
  assert.equal(r.code,a.code);
  assert.equal(r.buy,sum(a.institution.qty)>0);
  assert.equal(r.bounce,a.close[11]>a.close[0]);
  assert.deepEqual(r.report,report);
  assert(report.source.startsWith('https://')&&Date.parse(a.date)-Date.parse(report.release)<=100*86400000);
  assert(r.sox[63].date<r.sox[21].date&&r.sox[21].date<r.sox[0].date&&r.sox[0].date<a.date);
  for(const d of rules.lookbacks)assert(Math.abs(r.sox[d].change-100*(r.sox[0].close/r.sox[d].close-1))<.00006);
  assert(a.end<=rules.cutoff);
}
for(const code of rules.companies){
  const group=z.rows.map((r,i)=>({...r,date:p[i].date,end:p[i].end,up:p[i].r63>0})).filter(r=>r.code===code);
  const pos=group.filter(r=>r.buy);
  assert.deepEqual([group.length,pos.length,pos.filter(r=>r.up).length],code==='000660'?[25,10,8]:[21,7,4]);
  const w=z.results[code].walk;
  const test=group.filter(r=>Number(r.date.slice(0,4))>=rules.walk);
  assert.equal(test.length,w.n);
  assert.equal(test.filter(r=>r.up).length,w.always);
  const sector=r=>Number(r.report.improved)*2+Number(r.sox[63].change>0);
  for(const [name,key] of Object.entries({flow:r=>r.buy,sector,combined:r=>sector(r)*2+Number(r.buy)})){
    let hits=0,skipped=0;
    for(const t of test){
      const train=group.filter(r=>r.end<t.date.slice(0,4)+'-01-01');
      const same=train.filter(r=>key(r)===key(t));
      skipped+=Number(same.length<rules.minHistory);
      const sample=same.length<rules.minHistory?train:same;
      if((sum(sample.map(r=>r.up?1:-1))>0)===t.up)hits++;
    }
    assert.deepEqual(w[name],[hits,skipped]);
  }
  for(const extra of [false,true]){
    const cells=Object.values(Object.groupBy(group,r=>[r.report.improved,r.sox[63].change>0,extra&&r.bounce].join('/')));
    let delta=0,weight=0,n=0;
    for(const c of cells){
      const pairs=c.filter(r=>r.buy).flatMap(x=>c.filter(r=>!r.buy).map(y=>Number(x.up)-Number(y.up)));
      if(!pairs.length)continue;
      n+=c.length;
      weight+=pairs.length/c.length;
      delta+=sum(pairs)/c.length;
    }
    const v=z.results[code][extra?'price':'base'];
    assert.equal(v.n,n);
    assert(Math.abs(v.gap-100*delta/weight)<.00006);
  }
}
const after=JSON.parse(read('next-dram.json'));
const down=z.rows.filter(r=>r.report.dram<0);
assert.deepEqual(down.map(r=>r.report.quarter),Object.keys(after));
assert.deepEqual(z.followup,after);
for(const r of down){
  const a=p.find(x=>x.code===r.code&&x.origin===r.origin);
  assert(after[r.report.quarter].release>a.date);
}
for(const buy of [true,false]){
  const s=down.filter(r=>r.buy===buy);
  assert.deepEqual([s.length,s.filter(r=>after[r.report.quarter].dram>0).length,
    s.filter(r=>after[r.report.quarter].dram>r.report.dram).length],buy?[3,0,3]:[7,4,5]);
}
console.log('OK: 46 earnings joins, SOX endpoints, matched pairs and 10 subsequent reports');
