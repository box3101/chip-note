import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {dowCloses} from './dow_closes.mjs';

const read=p=>readFileSync(p,'utf8').trim();
const data=k=>JSON.parse(read(new URL('../'+k+'-data.js',import.meta.url)).replace(/^[^=]*=/,'').slice(0,-1));
const file=k=>JSON.parse(read(new URL(k+'.json',import.meta.url)));
const root=process.argv[2],closes=root?dowCloses(root):null;
const triples=data('triples'),mixture=data('mixture'),checks=file('mixture-checks'),controls=file('mixture-controls');
const near=(a,b,tol=1e-6)=>assert.ok(Math.abs(a-b)<tol,[a,b]);
const avg=x=>x.reduce((s,v)=>s+v,0)/x.length;
const rms=x=>Math.sqrt(avg(x.map(v=>v*v)));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);

function annual(year){
  const start=Date.UTC(year-1,11,31);
  const prices=[...closes.entries()].filter(([date])=>date.slice(0,4)===String(year));
  const first=[...closes].findLast(([date])=>date.slice(0,4)===String(year-1))[1];
  const log=[0],vote=[0],days=[0];
  let prev=first;
  for(const [day,price] of prices){
    log.push(100*Math.log(price/first));
    vote.push(vote.at(-1)+Math.sign(price-prev));
    days.push((Date.parse(day)-start)/86400000);
    prev=price;
  }
  return {log,vote,days,length:(Date.UTC(year,11,31)-start)/86400000};
}
function basis(src,[mode,align,filter],count){
  const a=src[mode],end=a.length-1;
  const values=Array.from({length:count},(_,i)=>{
    if(align==='calendar')return a[src.days.findLastIndex(t=>t<=i*(src.length/(count-1)))];
    if(align==='ordinal')return a[Math.min(i,end)];
    const t=i/(count-1)*end,j=Math.min(end-1,Math.floor(t));
    return a[j]+(a[j+1]-a[j])*(t-j);
  });
  if(filter==='raw')return values;
  const [l,r]=filter==='center21'?[10,10]:filter==='past7'?[6,0]:[3,3];
  const b=values.map((_,i)=>avg(values.slice(Math.max(0,i-l),i+r+1)));
  return b.map(x=>x-b[0]);
}
function png(y,k,p){
  assert.equal(p.changed,p.union-p.overlap);
  if(!root)return;
  const load=s=>JSON.parse(read(join(root,'nc-'+y+'-'+s+'.json')));
  const result=load(k+'-rea');
  assert.equal(result.normalized_result.changed_pixels,p.changed);
  assert.equal(result.parameters.channel_threshold,0);
  for(const [key,name] of [['ref','before'],[k,'after']]){
    const buf=Buffer.from(load(key).data_base64,'base64');
    assert.equal(createHash('sha256').update(buf).digest('hex'),result.parameters[name+'_artifact_sha256']);
  }
}
const raw=closes?Array.from({length:109},(_,i)=>annual(1916+i)):null;
for(const {year:y,values:ref} of data('trace')){
  const t=triples.find(r=>r.year===y),m=mixture.find(r=>r.year===y);
  const n=y-1917;
  assert.equal(t.combos,n*(n-1)*(n-2)/6);
  assert.equal(t.limit,Math.ceil(ref.length/2));
  for(const run of [t.prefix,t.whole]){
    assert.equal(run.table.length,24);
    for(const mode of ['free','equal']){
      const f=run[mode],err=f.path.map((v,j)=>v-ref[j]);
      const stop=run===t.whole?ref.length:t.limit;
      near(rms(err.slice(0,stop)),f.rmse);
      if(stop<ref.length)near(rms(err.slice(stop)),f.tail);
      near(Math.min(...run.table.map(a=>a[mode==='equal'?1:2])),f.rmse);
      assert.ok(f.years.every(y0=>y0>=1916&&y0<=y-2));
      const src=raw?f.years.map(j=>basis(raw[j-1916],f.rule,ref.length)):f.source;
      f.path.forEach((v,j)=>near(v,f.offset+dot(f.weights,src.map(s=>s[j]))));
    }
  }
  assert.ok(t.whole.free.rmse>1.5);
  const table=checks[y];
  assert.equal(new Set(table.map(r=>r.rule.join())).size,24);
  assert.equal(m.fit.weights.length,n);
  assert.ok(m.fit.weights.every(v=>v>=0));
  near(Math.min(...table.map(z=>z.lower)),m.lower);
  near(Math.min(...table.map(z=>z.upper)),m.fit.upper);
  near(Math.max(...m.fit.path.map((v,j)=>Math.abs(v-ref[j]))),m.fit.upper);
  const h=m.prefix;
  assert.ok(h.weights.every(w=>w>=0));
  assert.equal(h.used,h.weights.filter(w=>w>1e-8).length);
  const errors=h.path.map((v,j)=>Math.abs(v-ref[j]));
  near(Math.max(...errors.slice(0,t.limit)),h.upper);
  near(Math.max(...errors.slice(t.limit)),h.tail);
  assert.ok(h.upper<.5&&h.tail>1.5);
  for(const rec of table){
    const {rule,q,lower,upper}=rec;
    assert.ok(upper>=lower&&upper-lower<.002);
    assert.ok(q.every(Number.isSafeInteger)&&q.length===ref.length);
    assert.equal(q.reduce((s,v)=>s+v,0),0);
    near(dot(q,ref)/q.reduce((s,x)=>s+Math.abs(x),0),lower);
    if(!raw)continue;
    const x=raw.slice(0,n).map(s=>basis(s,rule,ref.length));
    const z=q.map(BigInt);
    for(const row of x){
      const product=row.reduce((s,v,i)=>s+BigInt(Math.round(v*1e9))*z[i],0n);
      assert.ok(product<0n,[y,rule]);
    }
    if(rule.join()===m.fit.rule.join()){
      m.fit.path.forEach((v,j)=>near(v,m.fit.offset+dot(m.fit.weights,x.map(s=>s[j]))));
    }
    if(rule.join()===h.rule.join()){
      h.path.forEach((v,j)=>near(v,h.offset+dot(h.weights,x.map(s=>s[j]))));
    }
  }
  const c=controls[y];
  assert.equal(c.shifted.length,11);
  assert.equal(c.shifted.filter(x=>x.upper<m.fit.upper).length,y===2026?0:9);
  png(y,'triple',t.png);png(y,'mix',m.png);
}
console.log('OK triples, 48 bounds, rotation controls',root?'with raw closes, integer products and REA':'from archived values');
