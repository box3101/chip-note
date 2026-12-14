import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import engine from '../path-engine.js';
import {load,markets} from './generate_path.mjs';

const {day,iso,autoc}=engine;
const archive=k=>JSON.parse(readFileSync(new URL('../'+k+'-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
const modes=['auto','decade','shifted'];
const sp=load('SPX'),date='2024-10-07';
const screen=autoc(sp,date);
assert.deepEqual(screen.inputs.map(a=>[a.start,a.lag,+(100*a.r).toFixed(1)]),
  [['2017-10-07',2557,56.1],['1993-10-07',11323,42.5],['1991-10-08',12053,41.7]]);
assert.equal(screen.from,'2023-10-06');
assert.throws(()=>autoc(sp,date,'unknown'));
assert.throws(()=>autoc(load('SOXL'),date,'shifted'),/3개/);
for(const code of Object.keys(markets())){
  const rows=load(code),cut=day(date);
  const past=rows.filter(([d])=>d<=cut);
  const poison=rows.map(([d,x])=>[d,d>cut?x+Math.log(9):x]);
  for(const mode of modes){
    let p;
    try{p=autoc(rows,date,mode)}catch(e){
      assert.ok(mode!=='auto'&&e.message.includes('3개'));
      continue;
    }
    assert.deepEqual(p,autoc(past,date,mode));
    assert.deepEqual(p,autoc(poison,date,mode));
    assert.equal(p.points.length,366);
    assert.equal(p.points[0].value,100);
    assert.ok(p.inputs.every(a=>a.end<=date&&(mode==='auto'||a.years%10===(mode==='decade'?0:1))));
    assert.ok(engine.exportCSV(p).startsWith('date,'+mode+',pool'));
  }
}
const dow=load('DJI');
for(const year of [2026,2023]){
  const date=(year-1)+'-12-11';
  const runs={};
  for(const mode of modes){
    const a=autoc(dow,date,mode,365,true);
    const b=autoc(dow,date,mode,400,true);
    assert.ok(b.pool.every(row=>row.years>1&&row.end<=date));
    if(mode==='shifted')assert.ok(a.pool.some(row=>row.years===1));
    runs[mode]={primary:a,complete:b};
  }
  if(process.argv[2]){
    writeFileSync(join(process.argv[2],'autoc-'+year+'.json'),JSON.stringify({runs,past:dow.filter(([d])=>d<=day(date))}));
    continue;
  }
  const {cases}=archive('autoc').find(a=>a.year===year);
  const {dates}=archive('axis').find(a=>a.year===year);
  const y=archive('trace').find(a=>a.year===year).values;
  for(const mode of modes){
    const m=cases[mode],run=runs[mode].primary;
    const v=dates.filter(d=>day(d)-day(date)<=365).map(d=>run.points[day(d)-day(date)].value);
    assert.equal(v.length,m.path.length);
    assert.ok(v.every((x,i)=>Math.abs(x-v[0]-m.path[i])<1e-7));
    assert.deepEqual(run.inputs.map(a=>a.years),m.years);
    let hits=0;
    for(let i=5;i<v.length;i+=5)hits+=Math.sign(+(v[i]-v[i-5]).toFixed(8))===Math.sign(y[i]-y[i-5]);
    assert.equal(m.hits,hits);
    assert.equal(m.last,iso(day(dates[v.length-1])));
  }
}
console.log('Auto-C rank, calendar limits and isolation checks OK');
