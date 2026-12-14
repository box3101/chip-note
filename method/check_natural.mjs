import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {load,markets} from './generate_path.mjs';
import engine from '../path-engine.js';
import natural from '../natural-engine.js';
const panels=JSON.parse(readFileSync(new URL('../natural-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
const mean=x=>x.reduce((s,v)=>s+v,0)/x.length;
const center=x=>x.map(v=>v-mean(x));
const delta=x=>x.slice(5).map((v,i)=>v-x[i]);
const dot=(x,y)=>x.reduce((s,v,i)=>s+v*y[i],0);
function corr(a,b){
  const x=center(a),y=center(b);
  return dot(x,y)/Math.sqrt(dot(x,x)*dot(y,y));
}
for(const row of panels){
  for(const [mode,c] of Object.entries(row.cases)){
    const x=c.path,y=row.ref;
    assert.equal(x.length,y.length);
    assert.ok(Math.abs(corr(x,y)-c.score[0])<1e-5);
    assert.ok(Math.abs(corr(delta(x),delta(y))-c.score[1])<1e-5);
    if(row.dates){
      const out=natural(load('DJI'),row.year,mode,182,12);
      assert.equal(out.path.length,365);
      for(const [i,d] of row.dates.entries()){
        // Some December charts extend into January of a leap year.
        const y=Number(d.slice(0,4)),start=engine.day(y+'-01-01');
        const t=(engine.day(d)-start)*365/(engine.day((y+1)+'-01-01')-start);
        const k=Math.floor(t),v=out.path[k]+(out.path[(k+1)%365]-out.path[k])*(t-k);
        assert.ok(Math.abs(v-x[i])<1e-9);
      }
    }
  }
}
for(const code of Object.keys(markets())){
  const rows=load(code),cut=engine.day('2022-12-11');
  const truncated=rows.filter(([d])=>d<=cut);
  for(const mode of ['all','ten','digit','four','five']){
    const y=natural(rows,2023,mode,182,12);
    assert.deepEqual(y,natural(truncated,2023,mode,182,12));
    assert.ok(y.years.every(k=>k<2023));
    if(mode==='digit')assert.ok(y.years.every(k=>k%10===3));
    const other=natural(rows,2024,mode,126,4);
    assert.ok(other.path.length===366&&other.path.every(Number.isFinite));
  }
}
assert.throws(()=>natural(load('SOXL'),2011,'digit',182,12));
assert.throws(()=>natural(load('DJI'),2023,'all',182,0));
console.log('Natural cycle, 21 score pairs, 6 Python paths, cutoff, 9 markets and leap years OK')
