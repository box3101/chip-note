import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import engine from '../path-engine.js';
import natural from '../natural-engine.js';
import {load} from './generate_path.mjs';

const read=name=>readFileSync(new URL(name,import.meta.url),'utf8');
const archive=k=>JSON.parse(read('../'+k+'-data.js').trim().replace(/^[^=]*=/,'').slice(0,-1));
const certs=JSON.parse(read('drift-proof.json')),rea=JSON.parse(read('drift-rea.json'));
const dot=(x,y)=>x.reduce((s,v,i)=>s+v*y[i],0);
const diff=(x,k=1)=>x.slice(k).map((v,i)=>v-x[i]);
const maxabs=a=>Math.max(...a.map(Math.abs));
const center=x=>{const m=x.reduce((s,v)=>s+v,0)/x.length;return x.map(v=>v-m)};
function corr(a,b){
  const x=center(a),y=center(b);
  return dot(x,y)/Math.sqrt(dot(x,x)*dot(y,y));
}
function turns(y){
  const d=diff(y).filter(Boolean);
  return d.slice(1).filter((v,i)=>v*d[i]<0).length;
}
let tests=0;
for(const row of archive('drift')){
  const {year,cases}=row;
  const {dates,ref}=archive('natural').find(v=>v.year===year);
  const proof=certs.find(v=>v.year===year);
  const clock=dates.map(d=>(engine.day(d)-engine.day(dates[0]))/365);
  const rows=load('DJI').filter(([d])=>d>=engine.day((year-56)+'-12-11')&&d<=engine.day((year-1)+'-12-11'));
  const values=natural(rows,year).path;
  const slope=(rows.at(-1)[1]-rows[0][1])/55;
  assert.ok(Math.abs(slope-row.slope)<1e-10);
  dates.forEach((d,i)=>{
    const y=Number(d.slice(0,4)),first=engine.day(y+'-01-01');
    const t=(engine.day(d)-first)*365/(engine.day((y+1)+'-01-01')-first);
    const j=Math.floor(t),cycle=values[j]+(values[(j+1)%365]-values[j])*(t-j);
    const [a,b,c]=row.coef;
    for(const [key,v] of Object.entries({line:clock[i]*slope,base:cycle,trend:cycle+clock[i]*slope,fitted:a+b*clock[i]+c*cycle})){
      assert.ok(Math.abs(v-cases[key].path[i])<1e-8);
    }
  });
  for(const variant of ['main','alternate']){
    const target=variant==='main'?ref:proof.alt;
    const n=dates.filter(d=>d.startsWith(String(year))).length;
    assert.equal(turns(target.slice(0,n)),row[variant].turns[0]);
    for(const [key,m] of Object.entries(proof[variant])){
      const [axis,k,output]=key.split('-');
      const step=output==='step';
      const y=step?diff(target):target;
      const basis=clock.map((day,i)=>{
        const t=axis==='slot'?i/(clock.length-1):day;
        const arg=Array.from({length:Number(k)},(_,h)=>2*Math.PI*(h+1)*t);
        return [1,t,...arg.map(Math.sin),...arg.map(Math.cos)];
      });
      const x=step?basis.slice(1).map((v,i)=>diffRows(v,basis[i]).slice(1)):basis;
      const fit=x.map(v=>dot(v,m.coef));
      const w=new Array(y.length).fill(0);
      for(const [i,v] of m.witness)w[i]=v;
      assert.ok(w.reduce((s,v)=>s+Math.abs(v),0)<1+1e-7);
      for(let j=0;j<x[0].length;j++)assert.ok(Math.abs(dot(w,x.map(v=>v[j])))<1e-7);
      assert.ok(Math.abs(dot(w,y)-m.error)<1e-6);
      assert.ok(Math.abs(maxabs(diffRows(y,fit))-m.error)<1e-6);
      assert.equal(row[variant].tests[key],m.error);
      if(variant==='main'&&axis==='calendar'&&k==='12'){
        let sum=target[0];
        const rounded=step?[sum,...fit.map(v=>sum+=Math.floor(v+.5))]:fit.map(v=>Math.floor(v+.5));
        assert.deepEqual(rounded,cases[output].path);
      }
      tests++;
    }
  }
  for(const [name,c] of Object.entries(cases)){
    assert.ok(Math.abs(corr(c.path,ref)-c.level)<1e-5);
    if(name==='line'&&maxabs(center(diff(clock,5)))<1e-12)assert.equal(c.five,null);
    else assert.ok(Math.abs(corr(diff(c.path,5),diff(ref,5))-c.five)<1e-5);
    assert.equal(rea['nc-'+year+'-drift'+name].changed,c.png.changed);
  }
}
function diffRows(x,y){return x.map((v,i)=>v-y[i])}
assert.equal(tests,48);
console.log('48 minimax fits and dual bounds, 55-year inputs, sign reversals and 12 REA records OK');
