// Independently rank the candidate windows and project each year with a direct filter.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {data,read,sorted} from './lag_history.mjs';
import {mean,near,corr,diff,filter,turns,pairs} from './curve_scores.mjs';
import engine from '../path-engine.js';
const {day,iso,asof,shift}=engine;
const proof=JSON.parse(read('ranked-rea.json'));
const order=v=>v.map((_,i)=>i).sort((a,b)=>v[b]-v[a]);
const ranks=v=>{
  const o=order(v);
  assert.equal(new Set(v).size,v.length);
  return v.map((_,i)=>o.indexOf(i));
};
const names=['trailRpo','yearRpo','trailPrice','yearPrice'];
const rows=data('ranked');
assert.deepEqual(rows.map(r=>r.year),[2023,2024,2026]);
let count=0;
for(const {year,starts,end,n,fit,rules,cases,turns:points} of rows){
  const oak=year===2024;
  const src=oak?data('oak').rows[0]:data('natural').find(r=>r.year===year);
  const old=oak?src:data('ripple').find(r=>r.year===year);
  const days=src.dates.map(day),y=src.ref;
  if(oak)days.unshift(day('2024-01-02'));
  const prices=sorted.filter(([d])=>d<=day((year-1)+'-12-11'));
  const jan=prices.findIndex(([d])=>d>=day((year-1)+'-01-01'));
  assert.equal(n,prices.length-jan);
  assert.deepEqual(starts,[iso(prices.at(-252)[0]),iso(prices[jan][0])]);
  assert.equal(end,iso(prices.at(-1)[0]));
  assert.deepEqual(points,turns(y));
  let ema;
  const signals=new Map();
  for(const [d,log] of prices){
    const close=Math.exp(log);
    ema=ema===undefined?close:ema+(close-ema)*2/51;
    signals.set(d,[close,close/ema-1]);
  }
  function interpolate(d,k){
    if(signals.has(d))return signals.get(d)[k];
    let a=d,b=d;
    while(!signals.has(a)&&a>d-14)a--;
    while(!signals.has(b)&&b<d+14)b++;
    return (signals.get(a)[k]*(b-d)+signals.get(b)[k]*(d-a))/(b-a);
  }
  const ids=Array.from({length:55},(_,i)=>i);
  const raw=ids.map(i=>{
    const levels=days.map(d=>Math.round(asof(prices,shift(d,-i-2))[1]*1e6));
    const path=[0];
    for(const z of filter(diff(levels,1).map(Math.sign),36))path.push(path.at(-1)+z);
    const visible=path.slice(+oak);
    near(fit[i],corr(diff(visible,5),diff(y,5)));
    return visible;
  });
  const file=process.argv[2]?JSON.parse(readFileSync(join(process.argv[2],'ranked-'+year+'.json'),'utf8')):null;
  if(file)assert.deepEqual(file.dates,src.dates);
  function verify(tag,selected,index){
    const c=cases[tag];
    assert.equal(c.path.length,y.length);
    if(file)assert.deepEqual(file.paths[index],c.path);
    c.path.forEach((x,i)=>near(x,mean(selected.map(j=>raw[j][i])),1e-10));
    near(c.level,corr(c.path,y));
    near(c.five,corr(diff(c.path,5),diff(y,5)));
    assert.deepEqual(c.pairs,pairs(c.path,y));
    assert.equal(c.hits,c.pairs.length);
    assert.equal(c.generated,turns(c.path).length);
    assert.equal(c.total,points.length);
    assert.equal(c.png.changed,proof['nc-'+year+'-rank'+tag].changed);
    count++;
    return c;
  }
  const all=verify('all',ids,8);
  assert.deepEqual(Object.keys(rules),names);
  for(const [j,name] of names.entries()){
    const r=rules[name],k=+(j<2);
    const dates=prices.slice(j%2?jan:-252).map(([d])=>d);
    const current=dates.map(d=>signals.get(d)[k]);
    const scores=ids.map(i=>corr(current,dates.map(d=>interpolate(d-Math.round((i+2)*365.25),k))));
    scores.forEach((v,i)=>near(v,r.scores[i]));
    assert.deepEqual(order(scores),r.order);
    near(corr(ranks(scores),ranks(fit)),r.rho);
    const a=verify(name+'Top',r.order.slice(0,5),2*j);
    const b=verify(name+'Bottom',r.order.slice(-5),2*j+1);
    assert.equal(r.passed,a.random<=50&&a.randomHits<=50&&['hits','five'].every(k=>a[k]>Math.max(b[k],all[k])));
    if(j===0){
      const baseline=old.cases.sign36;
      for(const key of ['random','randomHits','pairs','png'])assert.deepEqual(a[key],baseline[key]);
      near(a.five,baseline.five);
    }
  }
}
assert.equal(count,27);
console.log('660 candidate scores, 165 individual fits, 27 projections, turning points, baseline controls and REA verified');
