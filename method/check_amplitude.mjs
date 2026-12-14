// Independent integer verification of the price-size tests.
import assert from 'node:assert/strict';
import {base,years,read,data} from './lag_history.mjs';

const checks=JSON.parse(read('amplitude-proof.json'));
const drift=JSON.parse(read('amplitude-drift.json'));
const records=data('amplitude');
const rea=JSON.parse(read('amplitude-rea.json'));
const original=JSON.parse(read('trace-rea.json'));
const sum=a=>a.reduce((x,y)=>x+y,0);
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-6,[a,b]);
const dot=(x,y)=>x.reduce((s,v,i)=>s+BigInt(v)*BigInt(y[i]),0n);
const modes=['log','price'];

function block(year,kind,k,common=false,trim=false){
  const {axis,y,other,levels}=base[year],first=trim?30:0;
  const stop=trim&&axis.uncertain!=null?axis.uncertain:y.length;
  const x=[],radius=[];
  for(const mode of (kind==='both'?modes:[kind])){
    for(const p of levels.slice(0,common?106:levels.length)){
      const raw=mode==='log'?p:p.map(v=>{
        const ratio=Math.exp((v-p[20])/1e6);
        assert.ok(ratio<2.49);
        return Math.round(1e6*ratio);
      });
      // Difference of two sums of levels, independent of the cumulative
      // differences used by Python. The offset absorbs the anchor error.
      const window=t=>sum(raw.slice(t+21-k,t+21));
      const anchor=window(first);
      x.push(Array.from({length:stop-first},(_,i)=>window(first+i)-anchor));
      radius.push(mode==='log'?1:3);
    }
  }
  return {x,radius,y:y.slice(first,stop),other:other.slice(first,stop)};
}

function verify(c,parts,k,trim=false){
  const {q,num,den}=c;
  assert.equal(q.length,sum(parts.map(p=>p.y.length)));
  assert.ok(q.every(Number.isSafeInteger));
  assert.equal(sum(q.map(Math.abs)),den);
  assert.equal(dot(q,parts.flatMap(p=>p.y)),BigInt(num));
  assert.ok(2n*BigInt(num)>BigInt(den));
  if(!trim){
    assert.equal(dot(q,parts.flatMap(p=>p.other)),BigInt(c.altNum));
    assert.ok(2n*BigInt(c.altNum)>BigInt(den));
  }
  const cols=Array(parts[0].x.length).fill(0n);
  let at=0;
  const errors=[];
  for(const [j,{x,y}] of parts.entries()){
    const z=q.slice(at,at+y.length);at+=y.length;
    assert.equal(sum(z),0);
    if(trim)assert.equal(dot(z,z.map((v,i)=>i)),0n);
    x.forEach((r,i)=>{cols[i]+=dot(r,z)});
    if(!trim){
      assert.equal(c.weights.length,x.length);
      assert.ok(c.weights.every(w=>w>=0));
      errors.push(...y.map((v,t)=>Math.abs(c.offsets[j]-v+sum(x.map((r,i)=>c.weights[i]*r[t]))/(k*10000))));
    }
  }
  for(const [i,d] of cols.entries()){
    assert.ok(d+BigInt(parts[0].radius[i]*k)*BigInt(den)<=0n);
  }
  if(!trim)near(Math.max(...errors),c.upper);
  assert.ok(c.upper>=num/den-1e-7);
}

assert.deepEqual(checks.map(c=>c.kind+c.k),[...modes,'both'].flatMap(m=>[5,10,20].map(k=>m+k)));
for(const {k,kind,tests} of checks){
  for(const yr of years)verify(tests[yr],[block(yr,kind,k)],k);
  verify(tests.joint,years.map(y=>block(y,kind,k,true)),k);
}

for(const year of years){
  assert.deepEqual(drift[year].map(c=>c.k),Array.from({length:29},(_,i)=>i+2));
  for(const c of drift[year])verify(c,[block(year,'both',c.k,false,true)],c.k,true);
  const {cases,stop}=records.find(r=>r.year===year);
  for(const kind of modes){
    const {x,y}=block(year,kind,5);
    assert.equal(stop,Math.floor(y.length/2)+1);
    for(const key of ['selected','direct','equal',...(year===2026?['transfer']:[])]){
      const label=kind+key,v=cases[label];
      assert.equal(v.weights.length,x.length);
      if(key==='direct'){
        assert.equal(v.offset,0);
        assert.ok(v.weights.every(w=>w===1/x.length));
      }
      if(key==='transfer'){
        const train=checks.find(c=>c.kind===kind&&c.k===5).tests['2023'];
        assert.deepEqual(v.weights,[...train.weights,0,0,0]);
      }
      if(key==='equal')assert.ok(v.weights.every(w=>w===v.weights[0]));
      const line=y.map((_,t)=>v.offset+sum(x.map((r,i)=>v.weights[i]*r[t]))/50000);
      line.forEach((a,i)=>near(a,v.path[i]));
      const err=line.map((a,i)=>Math.abs(a-y[i]));
      near(Math.max(...err.slice(0,stop)),v.head);
      near(Math.max(...err.slice(stop)),v.peak);
      near(sum(err.slice(stop))/(y.length-stop),v.mae);
      let hits=0,count=0;
      for(let j=stop-1;j+5<y.length;j+=5){
        hits+=Number(Math.sign(Math.round((v.path[j+5]-v.path[j])*1e8))===Math.sign(y[j+5]-y[j]));
        count++;
      }
      assert.equal(hits,v.hits);assert.equal(count,v.count);
      if(key==='selected'||key==='direct'){
        const ev=rea['nc-'+year+'-amp'+label];
        assert.equal(ev.before,original[year].step.before);
        assert.equal(ev.changed,v.png.changed);
        assert.match(ev.id,/^ev_[a-f0-9]{64}$/);
      }
    }
  }
  console.log(year,'drift lower bound',Math.min(...drift[year].map(c=>c.num/c.den)));
}
console.log('OK 27 planned + 58 exploratory bounds, 14 paths and 8 REA records');
