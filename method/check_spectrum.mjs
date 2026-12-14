import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import engine from '../path-engine.js';
import {load,markets} from './generate_path.mjs';

const n=5478, date='2025-12-11',cut=engine.day(date);
const modes=['peaks','bands','balanced'];
const bins=[6,24,80],amp=[.12,.08,.03];
const signal=d=>bins.reduce((s,k,j)=>s+amp[j]*Math.cos(2*Math.PI*k*(d+(n-1)/2)/n),0);
const rows=Array.from({length:n},(_,i)=>[cut+i-n+1,7+i*.0001+signal(i-n+1)]);
for(const mode of modes){
  const run=engine.spectrum(rows,date,mode);
  assert.deepEqual(run.inputs.map(x=>x.k),bins);
  assert.equal(run.points[0].value,100);
  assert.equal(run.points.at(-1).date,'2027-12-31');
  const energy=a=>a.reduce((s,x)=>s+x*x,0);
  assert.ok(Math.abs(energy(run.inputs.map(x=>x.amplitude))-energy(amp))<1e-11);
  if(mode!=='balanced')run.points.forEach((p,i)=>assert.ok(Math.abs(Math.log(p.value/100)-signal(i)+signal(0))<1e-10));
  assert.ok(engine.exportCSV(run).startsWith('date,'+mode+','));
}
assert.throws(()=>engine.spectrum(rows.slice(1),date),/5,478/);
assert.throws(()=>engine.spectrum(rows.filter((_,i)=>i<3000||i>3050),date),/5,478/);
assert.throws(()=>engine.spectrum(rows,date,'oracle'));
assert.throws(()=>engine.spectrum(rows.map(([d])=>[d,5]),date),/변동/);
for(const code of Object.keys(markets())){
  const full=load(code),asof='2025-12-11';
  const past=full.filter(([t])=>t<=cut);
  const poisoned=full.map(([t,v])=>[t,t<=cut?v:v+Math.log(9)]);
  for(const mode of modes){
    const run=engine.spectrum(full,asof,mode);
    assert.deepEqual(engine.spectrum(past,asof,mode),run);
    assert.deepEqual(engine.spectrum(poisoned,asof,mode),run);
    assert.ok(run.points.every(p=>Number.isFinite(p.value)&&p.value>0));
    assert.ok(run.inputs.every(x=>x.k>=3&&x.k<=195));
  }
}
const archive=key=>JSON.parse(readFileSync(new URL('../'+key+'-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
const dow=load('DJI');
for(const year of [2026,2023]){
  const date=(year-1)+'-12-11',cut=engine.day(date);
  const runs=Object.fromEntries(modes.map(m=>[m,engine.spectrum(dow,date,m)]));
  if(process.argv[2]){
    const past=dow.filter(([t])=>t<=cut);
    writeFileSync(join(process.argv[2],'spectrum-'+year+'.json'),JSON.stringify({date,past,runs}));
    continue;
  }
  const screens=archive('spectrum');
  const {cases,transfer}=screens.find(r=>r.year===year);
  assert.deepEqual(transfer.bins,screens.find(r=>r.year!==year).cases.oracle.bins);
  assert.ok(transfer.refit>=transfer.price-1e-8&&transfer.refit<=cases.oracle.corr+1e-8);
  const {dates}=archive('axis').find(r=>r.year===year);
  const y=archive('trace').find(r=>r.year===year).values;
  for(const [mode,m] of Object.entries(cases)){
    if(mode!=='oracle'){
      const run=runs[mode];
      const prices=dates.map(d=>run.points[engine.day(d)-cut].value);
      assert.ok(prices.every((v,i)=>Math.abs(100*Math.log(v/prices[0])-m.path[i])<1e-6));
      assert.deepEqual(run.inputs.map(x=>x.k),m.bins);
    }
    const delta=a=>a.slice(5).map((v,i)=>v-a[i]);
    const a=delta(m.path),b=delta(y);
    const mean=x=>x.reduce((s,v)=>s+v,0)/x.length;
    const cov=(x,z)=>mean(x.map((v,i)=>(v-mean(x))*(z[i]-mean(z))));
    assert.ok(Math.abs(cov(a,b)/Math.sqrt(cov(a,a)*cov(b,b))-m.corr)<1e-7);
    assert.ok(m.corr<=cases.oracle.corr+1e-7);
    console.log(year,mode,m.bins,m.corr.toFixed(4),m.hits,m.count);
  }
}
console.log('Spectrum checks passed');
