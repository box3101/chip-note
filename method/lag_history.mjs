// Rebuild the prior-year grid for audits without using the Python solvers.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {load} from './generate_path.mjs';
import engine from '../path-engine.js';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8').trim();
const data=k=>JSON.parse(read('../'+k+'-data.js').replace(/^[^=]*=/,'').slice(0,-1));
const axes=data('axis'),trace=data('trace');
const alt=JSON.parse(read('rounding-proof.json'));
const {day,iso,shift,asof}=engine;
const raw=load('DJI');
const gap=read('dow-1985-01.csv').split(/\r?\n/).slice(1);
assert.equal(gap.length,21);
if(process.argv[2]){
  const buf=readFileSync(join(process.argv[2],'djia-long.csv'));
  assert.equal(createHash('sha256').update(buf).digest('hex'),'3b9c0eea57ebb6a4443498798e5ec0b2fb49d2f406edd665ed973779ac15c526');
  assert.deepEqual(buf.toString().split(/\r?\n/).map(s=>s.split(',').slice(1).join(',')).filter(s=>s>='1984-12-31'&&s<'1985-01-30'),gap);
}
const prices=new Map(raw);
for(const [i,line] of gap.entries()){
  const [date,v]=line.split(','),d=day(date),level=Math.round(1e6*Math.log(+v/54.62))/1e6;
  if(i===0||i===20)assert.equal(prices.get(d),level);
  else{assert.ok(!prices.has(d));prices.set(d,level)}
}
const sorted=[...prices].sort((a,b)=>a[0]-b[0]);
const years=[2023,2026];
const base={};
for(const year of years){
  const axis=axes.find(a=>a.year===year);
  const dates=axis.dates.map(day),y=trace.find(t=>t.year===year).values;
  const cut=day((year-1)+'-12-11');
  const history=sorted.filter(([d])=>d<=cut);
  while(dates.length<y.length+20){
    let d=dates[0]-1;
    while([0,6].includes(new Date(d*86400000).getUTCDay())||['2025-12-25','2026-01-01'].includes(iso(d)))d--;
    dates.unshift(d);
  }
  const levels=Array.from({length:year-1917},(_,lag)=>{
    const p=dates.map(t=>{
      const d=shift(t,-lag-2),row=asof(history,d);
      assert.ok(d<=cut&&d-row[0]<=14);
      return row[1];
    });
    return p.map(x=>Math.round(x*1e6));
  });
  const votes=levels.map(p=>p.slice(1).map((v,i)=>Math.sign(v-p[i])));
  const other=y.slice();
  for(const [i,v] of alt.find(a=>a.year===year).alternate)other[i]=v;
  base[year]={axis,y,votes,other,levels};
}
export {base,years,read,data,sorted};
