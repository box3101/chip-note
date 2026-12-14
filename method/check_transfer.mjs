import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import engine from '../path-engine.js';
import {load} from './generate_path.mjs';

const archive=k=>JSON.parse(readFileSync(new URL('../'+k+'-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
const rows=archive('transfer');
const proofs=JSON.parse(readFileSync(new URL('transfer-rea.json',import.meta.url),'utf8'));
const changes=x=>x.slice(5).map((p,i)=>p-x[i]);
const data=load('DJI');
assert.deepEqual(rows.map(r=>r.year),[2023,2026]);
let n=0;
for(const row of rows){
  const {year,cases}=row;
  const {dates,cut}=archive('axis').find(r=>r.year===year);
  const offsets=dates.map(d=>engine.day(d)-engine.day(cut)).filter(k=>k<=365);
  const y=changes(archive('trace').find(r=>r.year===year).values.slice(0,offsets.length));
  const {pool}=engine.autoc(data.filter(([d])=>d<=engine.day(cut)),cut,'auto',365,true);
  assert.equal(row.eligible,pool.length);
  assert.equal(row.last,dates[offsets.length-1]);
  assert.equal(row.controls,y.length-11);
  assert.deepEqual(pool,engine.autoc(data,cut,'auto',365,true).pool);
  const x=pool.map(a=>offsets.map(k=>100*a.path[k]));
  const z=x.map(changes);
  // Direct enumeration of summed differences, without Python's Gram matrix.
  function corr(i,j,k){
    let s=0,t=0,u=0,v=0,w=0;
    for(let d=0;d<y.length;d++){
      const a=z[i][d]+z[j][d]+z[k][d],b=y[d];
      s+=a;t+=b;u+=a*b;v+=a*a;w+=b*b;
    }
    return (y.length*u-s*t)/Math.sqrt((y.length*v-s*s)*(y.length*w-t*t));
  }
  let count=0,max=-Infinity;
  for(let i=0;i<pool.length;i++)for(let j=0;j<i;j++)for(let k=0;k<j;k++){
    count++;
    max=Math.max(max,corr(i,j,k));
  }
  assert.equal(count,row.count);
  assert.ok(Math.abs(cases.best.corr-max)<1e-10);
  const other=rows.find(r=>r.year===row.source).cases;
  assert.deepEqual(cases.bothshift.years,other.bothshift.years);
  assert.deepEqual(cases.bothrank.ranks,other.bothrank.ranks);
  assert.deepEqual(cases.rank.ranks,other.best.ranks);
  const eligible=other.best.years.every(yr=>pool.some(a=>a.years===yr));
  assert.deepEqual(cases.shift?.years,eligible?other.best.years:undefined);
  for(const [name,c] of Object.entries(cases)){
    if(!c)continue;
    const ids=c.ranks.map(r=>r-1);
    assert.deepEqual(c.years,ids.map(i=>pool[i].years));
    assert.equal(new Set(ids).size,3);
    assert.ok(Math.abs(corr(...ids)-c.corr)<1e-10);
    assert.equal(c.path.length,offsets.length);
    assert.ok(c.path.every((p,j)=>Math.abs(p-ids.reduce((s,i)=>s+x[i][j]-x[i][0],0)/3)<1e-7));
    assert.equal(proofs['nc-'+year+'-autotransfer'+name].changed,c.png.changed);
    n++;
  }
}
assert.equal(n,9);
console.log('Independent exhaustive maxima, raw shifts, ranks, 9 paths and REA counts OK');
