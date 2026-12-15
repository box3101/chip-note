import assert from 'node:assert/strict';
import {data,read,sorted} from './lag_history.mjs';
import {near,dot,diff,mean,center,corr,filter} from './curve_scores.mjs';
import engine from '../path-engine.js';
const {day,asof,shift}=engine;
const proof=JSON.parse(read('ceiling-proof.json')),rea=JSON.parse(read('ceiling-rea.json'));
const norm=v=>Math.sqrt(dot(v,v));
function unit(path){
  const v=center(diff(path,5)),s=norm(v);
  return v.map(x=>x/s);
}
function verify(lines,y,m,cone){
  const X=lines.map(unit),target=unit(y);
  const z=target.map((_,i)=>dot(X.map(a=>a[i]),m.coef));
  const residual=target.map((v,i)=>v-z[i]);
  near(norm(z),m.bound);
  near(dot(z,residual),0);
  if(cone)assert.ok(m.coef.every(x=>x>=0));
  for(const v of X)assert.ok((cone?dot(v,residual):Math.abs(dot(v,residual)))<1e-7);
}
for(const r of proof){
  const {year,n,top}=r;
  const row=year===2024?data('oak').rows[0]:data('natural').find(a=>a.year===year);
  const days=row.dates.map(day),y=row.ref;
  if(year===2024)days.unshift(day('2024-01-02'));
  assert.equal(n,days.length-1);
  const prices=sorted.filter(([d])=>d<=day((year-1)+'-12-11'));
  const raw=Array.from({length:55},(_,i)=>diff(days.map(d=>Math.round(1e6*asof(prices,shift(d,-2-i))[1])),1));
  const prior=data('ranked').find(a=>a.year===year);
  assert.deepEqual(top,prior.rules.trailRpo.order.slice(0,5));
  const t=days.map((_,i)=>i/n).slice(+(year===2024));
  const waves=[Math.sin,Math.cos].flatMap(f=>Array.from({length:36},(_,k)=>t.map(v=>f(2*Math.PI*(k+1)*v))));
  verify(waves,y,r.free,false);
  for(const [tag,c] of Object.entries(r.cases)){
    const lines=raw.map(a=>{
      const v=a.map(x=>tag.startsWith('sign')?Math.sign(x):x/1e6);
      const path=[0];
      for(const x of tag.endsWith('36')?filter(v,36):v)path.push(path.at(-1)+x);
      return path.slice(+(year===2024));
    });
    near(c.fixed,corr(diff(y,5),diff(y.map((_,i)=>mean(top.map(j=>lines[j][i]))),5)));
    if(tag==='sign36')near(c.fixed,prior.cases.trailRpoTop.five);
    verify(lines,y,c.cone,true);
    verify(lines,y,c.span,false);
    assert.equal(c.png.changed,rea['nc-'+year+'-ceil'+tag].changed);
    assert.equal(c.fittedPng.changed,rea['nc-'+year+'-ceil'+tag+'Fit'].changed);
  }
  for(const [th,target] of Object.entries(r.rounding||{})){
    if(th==='100')assert.deepEqual(y,target.values);
    for(const k of ['change','height']){
      const step=k==='change',m=target[k];
      const b=step?diff(target.values,1):target.values;
      const X=step?[t,...waves].map(v=>diff(v,1)):[t.map(()=>1),t,...waves];
      const w=b.map(()=>0);
      for(const [i,v] of m.witness)w[i]=v;
      assert.ok(w.reduce((s,a)=>s+Math.abs(a),0)<1.0000001);
      for(const a of X)near(dot(a,w),0,1e-7);
      near(dot(w,b),m.error,1e-6);
      near(Math.max(...b.map((v,i)=>Math.abs(dot(m.coef,X.map(col=>col[i]))-v))),m.error,1e-6);
    }
  }
  for(const g of Object.values(r.spacing||{})){
    const errors=g.later.map(v=>Math.abs((v-g.offset)-g.step*Math.round((v-g.offset)/g.step)));
    assert.equal(errors.filter(x=>x<=1).length,g.within);
    near(Math.max(...errors),g.maxError);
  }
}
assert.equal(Object.keys(rea).length,24);
console.log('27 projection bounds, 8 rounding certificates, spacing checks and 24 REA counts OK');
