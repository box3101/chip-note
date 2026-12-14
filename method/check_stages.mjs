// Rebuild the integer paths and verify the dual, including all ambiguous branches.
import assert from 'node:assert/strict';
import {base,years,read,data} from './lag_history.mjs';

const proof=JSON.parse(read('stages-proof.json'));
const records=data('stages'),prior=data('amplitude');
const rea=JSON.parse(read('stages-rea.json'));
const refs=JSON.parse(read('trace-rea.json'));
const amp=JSON.parse(read('amplitude-rea.json'));
const sum=a=>a.reduce((s,x)=>s+x,0);
const dot=(x,y)=>x.reduce((s,v,i)=>s+BigInt(v)*BigInt(y[i]),0n);
const diff=x=>x.slice(1).map((v,i)=>v-x[i]);
const near=(x,y)=>assert.ok(Math.abs(x-y)<1e-7,[x,y]);
const round=(n,d=1)=>Math.floor(n/d+.5);
const modes=['last','change','height','step'];

function prices(row){
  return row.map(x=>{
    const ratio=Math.exp((x-row[20])/1e6);
    assert.ok(ratio<2.49);
    return Math.round(1e6*ratio);
  });
}

// A chronological reconstruction. prefix[t] is the sum of changes into
// level t. Average those prefixes and subtract the initial average.
function rebuild(p,k,mode,factor,q){
  const width=10000/factor;
  const direction=(v,w,eps)=>{
    const r=v-w*round(v,w);
    return Math.abs(r)*2>=w-2*eps?Math.sign(r):0;
  };
  let extra=0n,branches=0;
  const account=value=>{branches++;if(value>0n)extra+=value};
  const prefix=[0];
  const end=p.length-20;
  for(let t=1;t<p.length;t++){
    const v=p[t]-p[t-1];
    prefix.push(prefix.at(-1)+(mode==='change'?round(v,width):v));
    if(mode==='change'&&q){
      const d=direction(v,width,6);
      if(!d||t+k<=21)continue;
      // A flipped change moves each later prefix once. Its contribution
      // to the k-point sum is the count of affected prefixes in that sum.
      let value=0n;
      for(let i=0;i<end;i++){
        const count=Math.min(k,Math.max(0,i+21-t))-Math.min(k,Math.max(0,21-t));
        value+=BigInt(d*count)*BigInt(q[i]);
      }
      account(value);
    }
  }
  const levels=prefix.slice(20).map((_,i)=>sum(prefix.slice(i+21-k,i+21)));
  const path=levels.map((v,i)=>{
    const z=v-levels[0];
    if(mode!=='height')return z;
    const d=direction(z,width*k,6*k);
    if(d&&q)account(BigInt(d)*BigInt(q[i]));
    return round(z,width*k);
  });
  return {x:mode==='step'?diff(path):path,den:mode==='height'?factor:mode==='change'?factor*k:10000*k,extra,branches};
}

assert.equal(proof.length,48);
for(const year of years){
  const {y,other,levels}=base[year];
  const rows=levels.map(prices);
  for(const k of [5,10,20])for(const stage of modes.slice(1)){
    for(const factor of (stage==='step'?[1]:[1,10,100]))for(const bias of (stage==='step'?[false,true]:[true])){
      const c=proof.find(t=>t.year===year&&t.stage===stage&&t.k===k&&t.factor===factor&&t.bias===bias);
      const q=c.q;
      assert.equal(q.length,y.length-Number(stage==='step'));
      assert.ok(q.every(Number.isSafeInteger));
      if(bias)assert.equal(sum(q),0);
      assert.equal(sum(q.map(Math.abs)),c.den);
      for(const [target,num] of [[y,c.num],[other,c.altNum]]){
        assert.equal(dot(q,stage==='step'?diff(target):target),BigInt(num));
        assert.ok(2n*BigInt(num)>BigInt(c.den));
      }
      let branches=0;
      for(const row of rows){
        const r=rebuild(row,k,stage,factor,q);
        const uncertain=stage==='step'?6n*BigInt(c.den):r.extra;
        assert.ok(dot(r.x,q)+uncertain<=0n);
        branches+=r.branches;
      }
      assert.equal(branches,c.branches);
    }
  }
  const {stop,cases}=records.find(r=>r.year===year);
  const old=prior.find(r=>r.year===year).cases.priceselected;
  assert.equal(stop,Math.floor(y.length/2)+1);
  for(const stage of modes){
    const matrix=rows.map(p=>rebuild(p,5,stage,1));
    const step=stage==='step';
    for(const mode of ['fixed','locked','refit']){
      const m=cases[stage+mode];
      const {weights,offset}=mode==='fixed'?{weights:rows.map(()=>1/rows.length),offset:0}:mode==='locked'?old:m;
      assert.ok(weights.length===rows.length&&weights.every(w=>w>=0));
      const line=step?[round(offset)]:[];
      for(let i=0;i<matrix[0].x.length;i++){
        const x=sum(matrix.map(({x,den},j)=>weights[j]*(x[i]/den)))+(step?0:offset);
        const v=round(Math.round(1e8*x)/1e8);
        line.push(step?line.at(-1)+v:v);
      }
      assert.deepEqual(m.path,line);
      const err=line.map((v,i)=>Math.abs(v-y[i])).slice(stop);
      near(sum(err)/err.length,m.mae);
      assert.equal(Math.max(...err),m.peak);
      assert.equal(err.filter(x=>!x).length,m.equal);
      let hits=0,n=0;
      for(let j=stop-1;j+5<line.length;j+=5){
        hits+=Number(Math.sign(line[j+5]-line[j])===Math.sign(y[j+5]-y[j]));
        n++;
      }
      assert.equal(n,m.count);assert.equal(hits,m.hits);
      if(mode==='locked'){
        const e=rea['nc-'+year+'-stage'+stage+mode];
        assert.equal(e.changed,m.png.changed);
        assert.equal(e.before,refs[year].step.before);
        assert.match(e.id,/^ev_[a-f0-9]{64}$/);
        if(stage==='last')assert.equal(e.after,amp['nc-'+year+'-amppriceselected'].after);
      }
    }
  }
  console.log(year,'minimum lower bound',Math.min(...proof.filter(c=>c.year===year).map(c=>c.num/c.den)));
}
console.log('OK 48 certificates, 24 reconstructed paths, 8 REA checks');
