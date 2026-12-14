import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import engine from '../path-engine.js';
import {base,data,read,sorted} from './lag_history.mjs';

const proof=JSON.parse(read('ripple-rea.json'));
import {mean,diff,center,dot,near,corr,filter,turns,pairs} from './curve_scores.mjs';
let checked=0;
for(const row of data('ripple')){
  const {year}=row,{axis,y,levels}=base[year];
  const pool=engine.autoc(sorted,axis.cut,'auto',400,true).pool.filter(a=>a.years<=56);
  assert.equal(pool.length,55);
  const top=pool.slice(0,5);
  assert.deepEqual(row.years,top.map(a=>year-a.years));
  row.ranks.forEach((v,i)=>near(v,top[i].r));
  const moves=top.map(a=>diff(levels[a.years-2].slice(20),1));
  const change=center(diff(y,1));
  assert.deepEqual(row.turns,turns(y));
  row.profile.forEach((v,i)=>near(v,dot(change.slice(i+1),change)/dot(change,change),1e-7));
  const csv=process.argv[2]?readFileSync(join(process.argv[2],'ripple-'+year+'.csv'),'utf8').trim().split(/\r?\n/).map(s=>s.split(',')):null;
  if(csv)assert.deepEqual(csv.slice(1).map(a=>a[0]),axis.dates);
  for(const [tag,c] of Object.entries(row.cases)){
    const x=moves[0].map((_,i)=>mean(moves.map(a=>tag.startsWith('sign')?Math.sign(a[i]):a[i]/1e6)));
    const f=filter(x,tag.endsWith('Box')?0:parseInt(tag.slice(-2)));
    const path=[0];
    for(const v of f)path.push(path.at(-1)+v);
    near(mean(f),mean(x));
    assert.equal(c.path.length,path.length);
    path.forEach((v,i)=>{
      near(c.path[i],v,1e-10);
      if(csv)near(v,+csv[i+1][csv[0].indexOf(tag)],1e-10);
    });
    near(c.five,corr(diff(path,5),diff(y,5)));
    near(c.level,corr(path,y));
    assert.deepEqual(c.pairs,pairs(c.path,y),tag);
    assert.equal(c.total,turns(y).length);
    assert.equal(c.generated,turns(c.path).length);
    assert.ok(c.generated>=c.hits&&c.randomHits>=0&&c.randomHits<=1000);
    assert.equal(c.hits,c.pairs.length);
    near(c.typical.distance,Math.sqrt(mean(row.profile.map((v,i)=>(v-c.typical.median[i])**2))),1e-6);
    assert.equal(c.png.changed,proof['nc-'+year+'-ripl'+tag].changed);
    checked++;
  }
}
assert.equal(checked,12);
console.log('12 paths, year ranks, direct Fourier kernels, turns, ACF and REA verified'+(process.argv[2]?' with CSV':''));
