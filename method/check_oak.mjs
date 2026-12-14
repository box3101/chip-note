import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {mean,near,corr,diff,turns,pairs} from './curve_scores.mjs';

const read=p=>readFileSync(new URL(p,import.meta.url),'utf8').trim();
const {rows,axis}=JSON.parse(read('../oak-data.js').replace(/^const oakData=/,'').slice(0,-1));
const proof=JSON.parse(read('oak-rea.json')),locks=JSON.parse(read('oak-lock.json'));
const {ticks,months,errors}=axis;
function error(fractions){
  return Math.sqrt(mean(fractions.slice(1,-1).map((f,i)=>
    (ticks[0]+f*(ticks.at(-1)-ticks[0])-ticks[i+1])**2)));
}
function weekdayCounts(y){
  const counts=Array(12).fill(0);
  for(let d=new Date(Date.UTC(y,0,1));d.getUTCFullYear()===y;d.setUTCDate(d.getUTCDate()+1)){
    if(d.getUTCDay()%6!==0)counts[d.getUTCMonth()]++;
  }
  return counts;
}
for(const [label,ns] of Object.entries(months)){
  if(+label)assert.deepEqual(ns,weekdayCounts(+label));
  const edges=[0];
  for(const n of ns)edges.push(edges.at(-1)+n);
  near(error(edges.map(x=>x/edges.at(-1))),errors[label],.00006);
}
const same=[];
for(let y=1990;y<=2024;y++){
  if(weekdayCounts(y).join()===months[2023].join())same.push(y);
}
// Printed ticks from the older overlay (trace.py). Diagnostic only.
const previous=[89,181,264,361,444,540,632,720,816,904,996,1088,1175];
console.log('Same calendar',same,'Prior grid RMSE',error(previous.map(x=>(x-89)/1086)));
assert.deepEqual(rows.map(r=>r.key),Object.keys(locks));
let checked=0;
for(const {key,dates,ref,cases,turns:points,years} of rows){
  const mode=key.split('-')[1];
  assert.equal(dates.length,mode==='sessions'?251:261);
  assert.equal(dates[0],mode==='sessions'?'2024-01-03':'2024-01-02');
  assert.equal(dates.at(-1),'2024-12-31');
  assert.equal(ref.length,dates.length);
  assert.deepEqual(points,turns(ref));
  let frozen;
  if(process.argv[2]){
    const body=readFileSync(join(process.argv[2],'oak-'+key+'.json'),'utf8').replaceAll('\r','');
    assert.equal(createHash('sha256').update(body).digest('hex'),locks[key]);
    frozen=JSON.parse(body);
    assert.deepEqual(dates,frozen.dates.slice(1));
    assert.deepEqual(years,frozen.years);
  }
  assert.equal(Object.keys(cases).length,6);
  for(const [tag,c] of Object.entries(cases)){
    if(frozen)assert.deepEqual(c.path,frozen.paths[tag].slice(1));
    assert.equal(c.path.length,ref.length);
    near(c.five,corr(diff(c.path,5),diff(ref,5)));
    near(c.level,corr(c.path,ref));
    assert.deepEqual(c.pairs,pairs(c.path,ref));
    assert.equal(c.total,points.length);
    assert.equal(c.generated,turns(c.path).length);
    assert.equal(c.hits,c.pairs.length);
    assert.equal(c.png.changed,proof['nc-oak-'+key+'-hold'+tag].changed);
    assert.ok(c.random>50||c.randomHits>50);
    checked++;
  }
}
assert.equal(checked,24);
console.log('24 scores, turns, calendars and REA counts verified'+(process.argv[2]?' against precommitted paths':''));
