// Verify integer lower bounds and witnesses with no solver or screenshots.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {votes} from './price_votes.mjs';
import {load} from './generate_path.mjs';
import engine from '../path-engine.js';

const read=f=>readFileSync(new URL(f,import.meta.url),'utf8').trim();
const data=k=>JSON.parse(read('../'+k+'-data.js').slice(('const '+k+'Data=').length,-1));
const proof=JSON.parse(read('rounding-proof.json')),records=data('rounding');
const trace=data('trace'),axis=data('axis'),history=load('DJI');
const evidence=JSON.parse(read('rounding-rea.json')),reference=JSON.parse(read('trace-rea.json'));
const abs=v=>v<0n?-v:v;

function lower(y,cert,tight){
  const {k,weights}=cert;
  const a=Array(y.length-1).fill(0n);
  for(const [i,w] of weights){
    assert.ok(i>=0&&i<a.length&&Number.isSafeInteger(w));
    a[i]=BigInt(w);
  }
  // Expand a dot k*diff(height) once by heights, once by inputs.
  const u=Array(a.length+k-1).fill(0n);
  let signal=0n,error=0n;
  for(let i=0;i<y.length;i++){
    const w=(a[i-1]??0n)-(a[i]??0n);
    signal+=w*BigInt(y[i]);error+=abs(w);
    if(i<a.length)for(let j=i;j<i+k;j++)u[j]+=a[i];
  }
  const num=BigInt(k)*(2n*signal-error)+(tight?error:0n);
  const den=2n*u.reduce((t,x)=>t+abs(x),0n);
  assert.ok(den>0n&&num>0n);
  assert.equal(BigInt(cert.num),num);assert.equal(BigInt(cert.den),den);
  assert.equal(BigInt(cert.ceiling),(num+den-1n)/den);
  return cert.ceiling;
}
function forward(x,k,q){
  let sum=q;
  const out=[Math.floor(sum/k)];
  for(let t=0;t<=x.length-k;t++){
    for(let i=t;i<t+k;i++)sum+=x[i];
    out.push(Math.floor(sum/k));
  }
  return out;
}
function verify(y,tests){
  for(const c of tests){
    const k=c.k;
    assert.ok(c.relaxed.k===k&&c.integer.k===k);
    const lo=lower(y,c.relaxed,false),bound=lower(y,c.integer,true);
    assert.ok(lo<=bound);
    if([5,10,20].includes(k)){
      const {x,q,limit}=c.example;
      assert.equal(bound,limit);
      assert.ok(Number.isInteger(q)&&q>=0&&q<k);
      assert.equal(x.length,y.length+k-2);
      assert.ok(x.every(v=>Number.isInteger(v)&&Math.abs(v)<=limit));
      assert.deepEqual(forward(x,k,q),y);
    }
  }
}

assert.deepEqual(proof.map(r=>r.year),[2026,2023]);
assert.throws(()=>votes(history,2028),/cutoff/);
for(const r of proof){
  const yr=r.year,publicRow=records.find(a=>a.year===yr);
  const a=axis.find(t=>t.year===yr);
  const y=trace.find(t=>t.year===yr).values;
  assert.deepEqual(r.tests.map(c=>c.k),Array.from({length:29},(_,i)=>i+2));
  verify(y,r.tests);
  const alt=y.slice();
  for(const [i,v] of r.alternate)alt[i]=v;
  assert.deepEqual(r.sensitivity.map(c=>c.k),[5,10,20]);
  verify(alt,r.sensitivity);
  const cases=r.tests.filter(c=>c.example);
  assert.deepEqual(publicRow.examples,Object.fromEntries(cases.map(c=>[c.k,c.example])));
  assert.deepEqual(publicRow.paths,r.paths);
  const cut=engine.day(a.cut);
  const gen=votes(history.filter(([d])=>d<=cut),yr);
  assert.deepEqual(gen,votes(history.map(([d,v])=>[d,d>cut?v+Math.log(9):v]),yr));
  for(const key of ['five','ten']){
    const actual=gen.paths[key],saved=r.paths[key];
    assert.ok(actual.years.every(t=>t<=yr-2));
    assert.deepEqual(saved.years,actual.years);
    const v=a.dates.map(d=>actual.values[engine.day(d)-engine.day(gen.start)]);
    assert.deepEqual(saved.path,v.map(x=>x-v[0]));
    assert.equal(saved.equal,saved.path.filter((x,i)=>x===y[i]).length);
    assert.equal(saved.peak,Math.max(...saved.path.map((x,i)=>Math.abs(x-y[i]))));
  }
  for(const tag of ['round5','votefive','voteten']){
    const ev=evidence['nc-'+yr+'-'+tag];
    assert.match(ev.id,/^ev_[a-f0-9]{64}$/);
    assert.equal(ev.before,reference[yr].step.before);
    if(tag==='round5')assert.equal(ev.after,reference[yr].step.after);
    assert.equal(ev.changed,r.masks[tag].changed);
  }
  console.log(yr,'minima',cases.map(c=>c.example.limit),'threshold 50',r.sensitivity.map(c=>c.example.limit));
}
console.log('OK 128 integer certificates, 12 exact witnesses, frozen prices and REA records');
