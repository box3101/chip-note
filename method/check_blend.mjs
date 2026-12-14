import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import engine from '../path-engine.js';
import {load,markets} from './generate_path.mjs';

const methods=['equal','mean','geometric','correlation','raw'];
const cal=engine.day('2024-10-07');
const rows=load('SPX'),past=rows.filter(([d])=>d<=cal);
const price=t=>{
  const [d,x]=engine.asof(past,t);
  if(t===d)return Math.exp(x);
  const [e,y]=past.find(([s])=>s>t);
  return Math.exp(x)+(Math.exp(y)-Math.exp(x))*(t-d)/(e-d);
};
const run=(rule,data=rows)=>engine.autoc(data,'2024-10-07','auto',365,false,rule);
assert.throws(()=>run('unknown'),/합성/);
const baseline=run('equal');
const x=baseline.inputs.map(a=>price(cal-a.lag));
const avg=baseline.inputs.map(a=>past.slice(-252).reduce((s,[t])=>s+price(t-a.lag),0)/252);
const r=baseline.inputs.map(a=>a.r);
const dot=(u,v)=>u.reduce((s,p,i)=>s+p*v[i],0);
for(const rule of methods){
  const p=run(rule);
  assert.deepEqual(p.inputs.map(a=>a.lag),[2557,11323,12053]);
  assert.deepEqual(p,run(rule,past));
  assert.deepEqual(p,run(rule,rows.map(([d,v])=>[d,d>cal?v+100:v])));
  assert.equal(p.blend,rule);
  assert.equal(p.points[0].value,100);
  assert.ok(engine.exportCSV(p).startsWith('date,auto'+(rule==='equal'?'':'_'+rule)+',pool'));
  const scale=rule==='raw'?[1,1,1]:rule==='mean'?avg:x;
  const w=scale.map((v,i)=>(rule==='correlation'?r[i]:1)/v);
  for(const i of [1,13,47,145,365]){
    const v=p.inputs.map(a=>price(cal+i-a.lag));
    const value=rule==='geometric'?Math.cbrt(v.reduce((a,t,k)=>a*t/x[k],1)):dot(w,v)/dot(w,x);
    assert.ok(Math.abs(p.points[i].value-100*value)<1e-8);
    assert.equal(p.points[i].equal,baseline.points[i].equal);
  }
}
for(const code of Object.keys(markets())){
  const data=load(code),date='2025-12-11';
  for(const rule of methods){
    const a=engine.autoc(data,date,'auto',365,false,rule);
    assert.deepEqual(a,engine.autoc(data.filter(([d])=>d<=engine.day(date)),date,'auto',365,false,rule));
    assert.ok(a.points.every(p=>p.value>0&&Number.isFinite(p.value)));
  }
}
console.log('All five methods match direct historical prices and ignore later prices.');
if(!process.argv.includes('--engine')){
  const archive=k=>JSON.parse(readFileSync(new URL('../'+k+'-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
  const proof=archive('blend');
  const axis=archive('axis'),original=archive('trace');
  for(const a of proof.dow){
    const cut=(a.year-1)+'-12-11';
    const dates=axis.find(v=>v.year===a.year).dates.map(d=>engine.day(d)-engine.day(cut)).filter(d=>d<=365);
    const y=original.find(v=>v.year===a.year).values.slice(0,dates.length);
    const deltas=x=>x.slice(5).map((v,i)=>v-x[i]);
    const center=v=>v.map(x=>x-v.reduce((s,t)=>s+t,0)/v.length);
    const dy=center(deltas(y));
    for(const rule of methods){
      const app=engine.autoc(load('DJI'),cut,a.mode,365,false,rule);
      const dx=center(deltas(dates.map(d=>app.points[d].value)));
      assert.ok(Math.abs(dot(dx,dy)/Math.sqrt(dot(dx,dx)*dot(dy,dy))-a.corr[rule])<1e-6);
      if(rule!=='geometric')assert.ok(a.corr[rule]<=a.bound+1e-6);
    }
  }
  console.log('Annual cases independently checked.');
}
