import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
import {sameJsonValue} from './rea/comparisonSemantics.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rules=JSON.parse(read('harmonics-rules.json'));
assert.equal(digestCanonicalValue(rules),'d7a6b10c5b7e4e15fea70430bf22da6ec3597d24e0350297562acd0595c82ccf');
const data=JSON.parse(read('../harmonics-data.js').split('=')[1].trim().slice(0,-1));
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
function corr(a,b){
  const ac=a.map(v=>v-mean(a)),bc=b.map(v=>v-mean(b));
  return ac.reduce((s,v,i)=>s+v*bc[i],0)/Math.hypot(...ac)/Math.hypot(...bc);
}
const near=(a,b)=>assert(Math.abs(a-b)<.0001,[a,b]);
assert.equal(data.grid.length,42);
assert(sameJsonValue(data.selected,data.grid.reduce((a,b)=>a.score>=b.score?a:b).config));
for(const [i,s] of data.slides.entries()){
  const [anchor,close,,,,n,marks]=rules.slides[i];
  assert.equal(s.anchor,anchor);
  assert.equal(s.close,close);
  for(const k of ['dates','trace','model','actual'])assert.equal(s[k].length,n);
  assert(s.dates.every((d,j)=>d>(s.dates[j-1]||anchor)));
  near(corr(s.trace,s.model),s.fit);
  near(corr(s.trace,s.actual),s.observed);
  marks.forEach((d,j)=>{
    const values=s.trace.slice(0,i===0?43:n);
    const pos=values.indexOf((j?Math.min:Math.max)(...values));
    assert(s.dates.includes(d)&&Math.abs(pos-s.dates.indexOf(d))<=3,[d,s.dates[pos]]);
  });
}
near(data.slides[2].fit,Math.max(...data.grid.map(x=>x.score)));
const offsets=data.sensitivity;
assert.equal(offsets.length,rules.kr.span);
assert.equal(offsets[0].hits,data.tests['005930'].stats.double.hits);
assert.equal(offsets[0].turns,data.tests['005930'].stats.double.turns);
assert(offsets.every(s=>s.hits<=s.turns&&s.turns<=122));
for(const [code,s] of Object.entries(data.tests)){
  const vix=code==='VIX',k=rules.kr;
  assert(s.blocks.length>=(vix?23:60));
  assert.equal(Object.keys(s.stats).length,vix?1:6);
  if(!vix)assert(s.stats.power&&s.stats.base);
  for(const [i,b] of s.blocks.entries()){
    assert(b.start<b.end && b.start>=(vix?'2020-01-01':k.start));
    assert(b.end<=(vix?'2025-12-31':k.cutoff));
    if(i)assert.equal(b.start,s.blocks[i-1].end);
    if(!vix)assert.equal(b.active,i>=k.gate&&mean(s.blocks.slice(i-k.gate,i).map(x=>x.calls.equal.r))>0);
  }
  for(const [key,m] of Object.entries(s.stats)){
    const rows=s.blocks.filter(b=>key!=='gate'||b.active),name=key==='gate'?'equal':key;
    assert.equal(m.n,rows.length);
    assert.equal(m.up,rows.filter(b=>b.up).length);
    assert.equal(m.right,rows.filter(b=>b.up===b.calls[name].up).length);
    let turns=0,hits=0;
    for(const b of rows)b.truth.forEach((v,j)=>{
      if(v==null)return;
      turns++;
      const p=b.calls[name].turns[j];
      if(p!=null&&Math.abs(p-v)<=k.tolerance)hits++;
    });
    assert.deepEqual([hits,turns],[m.hits,m.turns]);
    assert(m.pShift>0&&m.pShift<=1);
    near(mean(rows.map(b=>b.calls[name].r)),m.r);
  }
}
console.log('REA checks passed: frame landmarks, selection, correlations, strictly lagged gate and direction/turn counts');
