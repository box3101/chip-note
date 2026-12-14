// Validate the dual certificates with integers, independently of SciPy.
import assert from 'node:assert/strict';
import {base,years,read,data} from './lag_history.mjs';
const proof=JSON.parse(read('lags-proof.json')),rea=JSON.parse(read('lags-rea.json'));
const original=JSON.parse(read('trace-rea.json'));
const screens=data('lags');
const near=(a,b,tol=1e-6)=>assert.ok(Math.abs(a-b)<tol,[a,b]);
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
