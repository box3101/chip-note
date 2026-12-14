import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const read=name=>{
  const path=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(path),'Missing '+name+' data');
  return JSON.parse(readFileSync(path,'utf8').trim().split('=',2)[1].slice(0,-1));
};
const {rows,total,excluded,walk,filters}=read('entry'),watch=read('watch');
assert.equal(rows.length+Object.values(excluded).reduce((x,y)=>x+y,0),total);
const known=new Map(watch.rows.filter(x=>x.pick).map(r=>[r.code+r.origin,r]));
const med=a=>{a.sort((a,b)=>a-b);return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2};
let overlaps=0;
for(const r of rows){
  const m=new Date(r.origin);m.setUTCDate(0);
  const prev=watch.months.find(x=>x.date.slice(0,7)===m.toISOString().slice(0,7));
  assert.ok(prev.list.some(x=>x.code===r.code));
  assert.equal(r.trades.length,9);
  const first=r.trades[0];
  assert.equal(first.date,r.origin);
  assert.equal(first.r63,first.common);
  for(const [j,t] of r.trades.entries()){
    assert.ok(Math.abs((Date.parse(t.date)-Date.parse(r.origin))/86400000-7*j)<7);
    assert.ok(t.date<t.start&&t.start<first.end&&first.end<=t.end&&t.end<='2026-08-21');
    if(t.through)assert.ok(t.through<t.date);
    assert.equal(t.buy,t.net===null?null:t.net>0);
    assert.equal(t.fear,t.fearDay?true:t.unknown?null:false);
    if(t.fearDay) assert.ok(t.fearDay>=r.origin&&t.fearDay<=t.date);
    assert.ok(t.mdd<=t.low&&t.low<=Math.min(0,t.r63));
    assert.ok(Math.abs(t.common-100*((1+first.r63/100)*first.open/t.open-1))<.002);
    for(const k of ['stop','trend']){
      const ex=t[k];
      if(ex) assert.ok(t.start<=ex.trigger&&ex.trigger<ex.date&&ex.date<=t.end);
    }
  }
  for(const [k,flags] of Object.entries(filters)){
    const n=r.trades.findIndex(t=>flags.every(x=>t[x]===true));
    assert.equal(r.signals[k],n);
  }
  const old=known.get(r.code+r.origin);
  if(old){
    const t=r.trades[4];
    for(const k of ['date','start','end','buy','turn','r63','low','mdd','recovery'])assert.equal(t[k],old[k]);
    assert.equal(t.stop?.ret??t.r63,old.cash);
    overlaps++;
  }
}
assert.ok(overlaps>150);
for(const y of walk){
  const prior=rows.filter(r=>+r.trades[8].end.slice(0,4)<y.year);
  assert.equal(y.n,prior.length);
  const values=Array.from({length:9},(_,i)=>med(prior.map(r=>r.trades[i].r63)));
  assert.equal(y.week,values.indexOf(Math.max(...values)));
}
console.log('OK',rows.length,'matched panics,',overlaps,'legacy cases, weekly dates, signal order, exits, walk-forward');
