// Validate the dual certificates with integers, independently of SciPy.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {load} from './generate_path.mjs';
import engine from '../path-engine.js';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8').trim();
const data=k=>JSON.parse(read('../'+k+'-data.js').replace(/^[^=]*=/,'').slice(0,-1));
const proof=JSON.parse(read('lags-proof.json')),rea=JSON.parse(read('lags-rea.json'));
const original=JSON.parse(read('trace-rea.json'));
const axes=data('axis'),trace=data('trace'),screens=data('lags');
const alt=JSON.parse(read('rounding-proof.json'));
const {day,iso,shift,asof}=engine;
const near=(a,b,tol=1e-6)=>assert.ok(Math.abs(a-b)<tol,[a,b]);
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
  const votes=Array.from({length:year-1917},(_,lag)=>{
    const p=dates.map(t=>{
      const d=shift(t,-lag-2),row=asof(history,d);
      assert.ok(d<=cut&&d-row[0]<=14);
      return row[1];
    });
    return p.slice(1).map((v,i)=>Math.sign(v-p[i]));
  });
  const other=y.slice();
  for(const [i,v] of alt.find(a=>a.year===year).alternate)other[i]=v;
  base[year]={axis,y,votes,other};
}
function block(year,k,drift=false,crop=false,common=false){
  const {axis,y,votes,other}=base[year];
  const start=drift?30:0,end=(crop||drift)&&axis.uncertain!=null?axis.uncertain:y.length;
  const x=votes.slice(0,common?106:votes.length).map(row=>{
    const out=[0];
    for(let i=start+1;i<end;i++){
      let change=0;
      for(let j=0;j<k;j++)change+=row[19+i-j];
      out.push(out.at(-1)+change);
    }
    return out;
  });
  return {x,y:y.slice(start,end),other:other.slice(start,end)};
}
const dot=(x,y)=>x.reduce((s,v,i)=>s+BigInt(v)*BigInt(y[i]),0n);
const sum=v=>v.reduce((a,b)=>a+b,0);
const maxabs=v=>Math.max(...v.map(Math.abs));
function verify(cert,parts,k,drift=false){
  const {q,num,den}=cert;
  assert.equal(q.length,sum(parts.map(p=>p.y.length)));
  assert.ok(q.every(Number.isSafeInteger));
  assert.equal(BigInt(sum(q.map(Math.abs))),BigInt(den));
  assert.equal(dot(q,parts.flatMap(p=>p.y)),BigInt(num));
  assert.ok(2n*BigInt(num)>BigInt(den));
  if(!drift){
    assert.equal(dot(q,parts.flatMap(p=>p.other)),BigInt(cert.altNum));
    assert.ok(2n*BigInt(cert.altNum)>BigInt(den));
  }
  let at=0;
  const columns=Array(parts[0].x.length).fill(0n);
  const errors=[];
  for(const [j,{x,y}] of parts.entries()){
    const z=q.slice(at,at+y.length);at+=y.length;
    assert.equal(sum(z),0);
    if(drift)assert.equal(dot(z,z.map((_,i)=>i)),0n);
    x.forEach((v,i)=>{columns[i]+=dot(v,z)});
    if(!drift){
      assert.ok(cert.weights.every(w=>w>=-1e-10));
      errors.push(maxabs(y.map((v,t)=>cert.offsets[j]+sum(x.map((a,i)=>a[t]*cert.weights[i]))/k-v)));
    }
  }
  assert.ok(columns.every(v=>v<=0n));
  if(!drift)near(Math.max(...errors),cert.upper);
  assert.ok(cert.upper-num/den<.005&&cert.upper>=num/den-1e-8);
}
assert.deepEqual(proof.planned.map(c=>c.k),[5,10,20]);
for(const {k,tests} of proof.planned){
  for(const yr of years)verify(tests[yr],[block(yr,k)],k);
  for(const name of ['joint','cropped'])verify(tests[name],years.map(y=>block(y,k,false,name==='cropped',true)),k);
}
for(const yr of years){
  const extended=proof.extended[yr];
  assert.deepEqual(extended.map(t=>t.k),Array.from({length:29},(_,i)=>i+2));
  for(const t of extended)verify(t,[block(yr,t.k,true)],t.k,true);
  const {x,y}=block(yr,5);
  const {stop,cases}=screens.find(r=>r.year===yr);
  assert.equal(stop,Math.floor(y.length/2)+1);
  if(yr===2026)assert.deepEqual(cases.transfer.weights,[...proof.planned[0].tests[2023].weights,0,0,0]);
  assert.ok(cases.equal.weights.every(w=>w===cases.equal.weights[0]));
  for(const [name,c] of Object.entries(cases)){
    assert.equal(c.weights.length,x.length);
    const path=y.map((_,t)=>c.offset+sum(x.map((a,i)=>a[t]*c.weights[i]))/5);
    path.forEach((v,i)=>near(v,c.path[i]));
    const err=path.map((v,i)=>Math.abs(v-y[i]));
    near(maxabs(err.slice(0,stop)),c.head);
    near(maxabs(err.slice(stop)),c.peak);
    near(sum(err.slice(stop))/(y.length-stop),c.mae);
    let hits=0,count=0;
    for(let i=stop-1;i+5<y.length;i+=5){
      hits+=Number(Math.sign(Math.round((c.path[i+5]-c.path[i])*1e8))===Math.sign(y[i+5]-y[i]));
      count++;
    }
    assert.equal(count,c.count);assert.equal(hits,c.hits);
    if(name!=='flat'){
      const id=rea['nc-'+yr+'-lag'+name];
      assert.equal(id.before,original[yr].step.before);
      assert.equal(id.changed,c.png.changed);
      assert.match(id.id,/^ev_[a-f0-9]{64}$/);
    }
  }
  console.log(yr,'minimum drift lower bound',Math.min(...extended.map(c=>c.num/c.den)),'MAE',cases.selected.mae,cases.equal.mae);
}
console.log('OK 12 planned + 58 drift certificates, historical inputs, frozen paths and 5 REA records');
