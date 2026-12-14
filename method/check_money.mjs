import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('money-rules.json'));
assert.equal(digestCanonicalValue(rules),'698c6d5e9fb89fa3347fd1d5a0b3a56c89d655bb207d7e03d1b9c211aa3f2308');
const data=f=>JSON.parse(read('../'+f+'-data.js').split('=')[1].trim().slice(0,-1));
const z=data('money'),p=data('desks');
const sum=a=>a.reduce((s,x)=>s+x,0);
const near=(a,b,e=.00011)=>assert(Math.abs(a-b)<e,[a,b]);
for(const [symbol,v] of Object.entries(z.reference)){
  const input=v.input,ratio=[];
  for(let j=0;j<input.length;j++){
    const a=input.slice(Math.max(0,j-12),j+1);
    ratio.push(-sum(a.map(t=>t[1]))/sum(a.map(t=>t[2])));
  }
  for(const [t,y,x] of v.points){
    const i=input.findIndex(r=>r[0]===t);
    if(v.kind==='money'){
      const w=ratio.slice(i-99,i+1);
      assert.equal(w.length,100);
      near(x,100*(ratio[i]-Math.min(...w))/(Math.max(...w)-Math.min(...w)));
    }else{
      const w=input.slice(i-v.period+1,i+1);
      near(x,sum(w.map(t=>t[1]))/v.period*v.scale+v.offset);
    }
  }
  for(const key of ['train','test']){
    const a=v.points.filter(r=>(r[0]<=rules.dates[symbol])===(key==='train')&&r[1]!==null);
    assert.equal(a.length,v[key].n);
    near(sum(a.map(r=>Math.abs(r[1]-r[2])))/a.length,v[key].mae,.0002);
  }
}
const rows=p.windows[5].rows.filter(r=>!p.core.includes(r.code)&&r.peak<=0);
assert.equal(z.events.length,422);
for(const [i,r] of z.events.entries()){
  const b=rows[i];
  assert.equal(r.code+r.origin,b.code+b.origin);
  assert.equal(r.buy,b.flow[0]>0);
  assert.equal(r.through,b.through);
  assert(r.through<b.date&&b.date<b.start);
  assert.equal(r.r63,b.r63);
  if(r.stop){
    assert(r.money&&r.stop.signal>=b.start&&r.stop.signal<r.stop.date&&r.stop.date<=b.end);
  }
}
for(const [k,v] of Object.entries(z.summary)){
  const a=z.events.filter(r=>r[k]!==null);
  const pos=a.filter(r=>r[k]);
  assert.equal(v.n,a.length);
  assert.equal(v.yes.n,pos.length);
  assert.equal(v.yes.up,pos.filter(r=>r.r63>0).length);
  assert.equal(v.institution,pos.filter(r=>r.buy).length);
  assert.equal(v.agree,a.filter(r=>r.buy===r[k]).length);
  assert.equal(v.negative,a.filter(r=>!r.buy).length);
  const dated=z.events.map((r,i)=>({...r,date:rows[i].date,end:rows[i].end})).filter(r=>r[k]!==null);
  const w={n:0,up:0,base:0,hit:0,fallback:0};
  const vote=g=>2*g.filter(r=>r.r63>0).length>=g.length;
  for(const r of dated){
    if(r.date<'2020-01-01')continue;
    const history=dated.filter(x=>x.end<r.date.slice(0,4)+'-01-01');
    const same=history.filter(x=>x[k]===r[k]);
    w.n++;
    w.up+=Number(r.r63>0);
    w.base+=Number(vote(history)===(r.r63>0));
    w.hit+=Number(vote(same.length<10?history:same)===(r.r63>0));
    w.fallback+=Number(same.length<10);
  }
  assert.deepEqual(w,v.walk);
}
console.log('OK: five public chart traces, historical inputs, 422 flow and return comparisons');
