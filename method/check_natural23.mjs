import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const str=readFileSync(new URL('../annual-data.js',import.meta.url),'utf8').trim();
const {archive:a,outlook,keys,lines}=JSON.parse(str.slice(str.indexOf('=')+1,-1));
assert.ok(a,'missing 2023 archive');
const mean=x=>x.reduce((s,v)=>s+v,0)/x.length;
const center=x=>x.map(t=>t-mean(x));
const dot=(a,b)=>mean(a.map((v,i)=>v*b[i]));
const sd=x=>Math.sqrt(dot(center(x),center(x)));
const z=x=>center(x).map(v=>v/sd(x));
function detrend(x){
  const time=center(x.map((_,i)=>i)),slope=dot(time,x)/dot(time,time);
  return center(x).map((v,i)=>v-slope*time[i]);
}
const diff=x=>x.slice(1).map((v,i)=>v-x[i]);
function check(x,y,stats){
  assert.equal(x.length,y.length);
  [t=>t,detrend,diff].forEach((fn,i)=>assert.ok(Math.abs(dot(z(fn(x)),z(fn(y)))-stats[i])<.00001));
}
assert.equal(a.trace.length,52);
assert.equal(a.black.length,3);
check(a.trace,a.alternate,a.noise);
for(const code of ['DJI','GSPC']){
  const r=outlook.find(m=>m.code===code).rows.find(t=>t.year===2023),s=a.compare[code];
  assert.equal(r.cut,'2022-12-11');
  assert.equal(r.dates[48],'2023-12-08');
  a.black.forEach((v,j)=>check(v,r.actual.slice(0,49),s.black[j]));
  check(a.trace,r.actual,s.actual);
  const mix=a.trace.map(()=>0);
  for(const [j,k] of keys.entries()){
    const p=r.paths[k],scale=sd(detrend(p.slice(0,26)));
    p.forEach((v,i)=>mix[i]+=lines[0].weights[j]*v/scale);
    check(a.trace,p,s.models[k]);
  }
  check(a.trace,mix,s.transfer);
  console.log(code,JSON.stringify(s));
}
console.log('OK 2023 archive, date sensitivity, eight candidates and fixed 2026 weights');
