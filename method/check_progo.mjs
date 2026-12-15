import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {data,read} from './lag_history.mjs';
import {mean,near} from './curve_scores.mjs';

const {rows,chart}=data('progo'),base=data('absorb').rows;
for(const [k,turns] of Object.entries({observed:[19,31,58,87],reverse:[19,30,58,87],direct:[19,30,58,87,91,94]})){
  const a=chart[k];
  assert.equal(a.length,85);
  assert.deepEqual(a.flatMap((v,i)=>i&&(v>0)!==(a[i-1]>0)?[i+14]:[]),turns);
}
assert.equal(rows.length,1924);
const extra=[],core=[];
for(const [i,r] of rows.entries()){
  const b=base[i];
  assert.equal(r.code+r.origin,b.code+b.origin);
  assert.deepEqual(r.dates,b.dates.slice(0,11));
  assert.equal(r.start,b.dates[12]);
  assert.equal(r.end,b.end);
  assert.deepEqual(r.trade,b.trades[12]);
  assert.equal(r.net,b.inst[10]);
  assert.equal(r.follow,b.follow);
  r.price.forEach((v,j)=>near(v,100+b.close[j],.000001));
  r.foreign=b.foreign[10]>0;
  r.year=+b.dates[11].slice(0,4);
  (b.core?core:extra).push(r);
}
assert.equal(extra.length,1741);
assert.equal(core.filter(r=>r.level===(r.net>0)).length,119);
if(process.argv[2]){
  let count=0;
  for(const line of readFileSync(join(process.argv[2],'seasonflow-audit.ndjson'),'utf8').trim().split(/\r?\n/)){
    const {index,data:quotes}=JSON.parse(line.slice(7));
    const c=i=>quotes[i][1];
    function avg(i,k){
      let s=0;
      for(let j=i;j>i-14;j--)s+=k===0?c(j)-quotes[j][0]:quotes[j][0]-c(j-1);
      return s/14;
    }
    for(const r of rows.filter(r=>r.code===line.slice(0,6))){
      const i=index.indexOf(Date.parse(r.origin)/1000);
      const cross=[],direct=[],low=[];
      for(let j=i;j<=i+10;j++){
        const p=avg(j,0),g=avg(j,1);
        near(r.pro[j-i],100*p/c(i),.000001);
        near(r.gap[j-i],100*g/c(i),.000001);
        near(14*(p+g),c(j)-c(j-14),.000001);
        if(j===i)continue;
        if(c(j)>c(j-14)&&c(j-1)<=c(j-15))cross.push(j-i);
        if(p>g&&avg(j-1,0)<=avg(j-1,1))direct.push(j-i);
        let m=j-14;
        for(let u=m+1;u<j;u++)if(c(u)<=c(m))m=u;
        if(c(j)<c(m)&&p>avg(m,0))low.push(j-i);
      }
      assert.deepEqual(r.cross,cross);
      assert.deepEqual(r.direct,direct);
      assert.deepEqual(r.low,low);
      assert.equal(r.positive,c(i+10)>c(i-4));
      assert.equal(r.level,avg(i+10,0)>avg(i+10,1));
      near(r.mom,c(i+10)/c(i-4)-1,1e-8);
      count++;
    }
  }
  assert.equal(count,rows.length);
}
const has=(r,k)=>Array.isArray(r[k])?r[k].length>0:r[k];
const fmt=v=>v.toFixed(3);
function median(values){
  values.sort((a,b)=>a-b);
  return mean([values[Math.floor((values.length-1)/2)],values[Math.floor(values.length/2)]]);
}
function stats(g){
  const n=fn=>g.filter(fn).length;
  const values=i=>g.map(r=>r.trade[i]);
  const back=values(3).filter(v=>v!==null);
  return [g.length,n(r=>r.net>0),n(r=>r.foreign),n(r=>r.follow)+'/'+n(r=>r.follow!==null),
    n(r=>r.trade[0]>0),...[mean(values(0)),median(values(0)),mean(values(1)),mean(values(2)),Math.min(...values(2)),
      median(back),mean(g.map(r=>r.trade[0]-r.trade[4]))].map(fmt),g.length-back.length].join(' ');
}
console.log('n inst foreign follow up mean median low mdd worst recovered-days excess unrecovered');
for(const [name,pool] of Object.entries({extra,core,early:extra.filter(r=>r.year<2022),late:extra.filter(r=>r.year>=2022),
  SK:core.filter(r=>r.code==='000660'),SEC:core.filter(r=>r.code==='005930')})){
  console.log(name,stats(pool));
  for(const k of (name==='extra'?['cross','direct','low','positive','level']:['cross'])){
    for(const side of [true,false])console.log(k,side,stats(pool.filter(r=>has(r,k)===side)));
  }
}
// Walk forward on completed events only. Compare stratified base rates with and without one feature.
// Require 10 examples in each child before splitting. Fall back to the parent otherwise.
const keys=['cross','direct','low'];
for(const flows of [false,true])for(const target of ['follow','up']){
  const pool=extra.filter(r=>target!=='follow'||r.follow!==null);
  const y=r=>+(target==='follow'?r.follow:r.trade[0]>0);
  const score=[[],[],[],[]];
  for(let year=2019;year<=2026;year++){
    const past=pool.filter(r=>+r.end.slice(0,4)<year);
    const bucket=r=>flows?[r.positive,r.net>0,r.foreign].join():r.positive;
    for(const r of pool.filter(r=>r.year===year)){
      const group=past.filter(q=>bucket(q)===bucket(r));
      const base=mean((group.length>=10?group:past).map(y));
      score[0].push((base-y(r))**2);
      keys.forEach((k,i)=>{
        const same=group.filter(q=>has(q,k)===has(r,k));
        const pred=Math.min(same.length,group.length-same.length)>=10?mean(same.map(y)):base;
        score[i+1].push((pred-y(r))**2);
      });
    }
  }
  console.log('Brier',flows,target,score[0].length,...score.map(a=>mean(a).toFixed(6)));
}
// Give each shared panic date equal weight, including only dates with both groups.
for(const target of ['net','follow','ret']){
  const dates=new Map();
  for(const r of extra){
    if(target==='follow'&&r.follow===null)continue;
    if(!dates.has(r.origin))dates.set(r.origin,[[],[]]);
    dates.get(r.origin)[+has(r,'cross')].push(target==='net'?100*(r.net>0):
      target==='follow'?100*r.follow:r.trade[0]-r.trade[4]);
  }
  const deltas=[...dates.values()].filter(([a,b])=>a.length&&b.length).map(([a,b])=>mean(b)-mean(a));
  console.log('shared dates',target,deltas.length,fmt(mean(deltas)));
}
const proof=JSON.parse(read('progo-rea.json'));
assert.ok(proof['nc-pro-direct'].changed>proof['nc-pro-reverse'].changed);
assert.equal(proof['nc-pro-direct'].before,proof['nc-pro-reverse'].before);
