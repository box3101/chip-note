import {strict as assert} from 'node:assert';
import {readFileSync,existsSync} from 'node:fs';
const read=name=>{
  const path=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(path),'Missing experiment '+name);
  const s=readFileSync(path,'utf8').trim();
  return JSON.parse(s.slice(s.indexOf('=')+1,-1));
};
const d=read('phase'),examples=read('curve').examples;
const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
const near=(a,b,t=.00002)=>assert.ok(Math.abs(a-b)<t,[a,b]);
const diff=a=>a.slice(1).map((x,i)=>x-a[i]);
const corr=(a,b)=>{
  const ma=mean(a),mb=mean(b),x=a.map(v=>v-ma),y=b.map(v=>v-mb);
  return x.reduce((s,v,i)=>s+v*y[i],0)/Math.hypot(...x)/Math.hypot(...y);
};
const argmax=a=>a.indexOf(Math.max(...a));
function checkWave(row){
  assert.equal(row.parts.length,3);
  for(const [i,[p,score,angle,coherence]] of row.parts.entries()){
    assert.ok(p>=21&&p<=126&&score>0&&coherence<=1.000001&&coherence>=0);
    for(const [q] of row.parts.slice(0,i))assert.ok(Math.abs(1/p-1/q)>=1/252-1e-10);
  }
  const wave=row.paths.phase.map((_,i)=>row.parts.reduce((s,[p,w,a])=>s+w*(Math.cos(2*Math.PI*i/p-a)-Math.cos(a)),0));
  const scale=Math.sqrt(mean(wave.map(x=>x*x)));
  wave.forEach((x,i)=>near(x/scale,row.paths.phase[i]));
}
assert.equal(d.slides.length,5);
for(const [i,r] of d.slides.entries()){
  const e=examples[i];
  assert.equal(r.symbol,e.symbol);
  assert.equal(r.date,e.day);
  const idx=r.prior.length-1;
  const best=[];
  for(let lag=66;lag<=198;lag++){
    const byMode=[];
    for(const m of [0,1]){
      const trace=e.level.map((_,j)=>{
        const k=idx-lag+j+(e.forward?1:-148);
        return mean([21,m?42:63,63].map(n=>100*(r.prior[k]/r.prior[k-n]-1)));
      });
      const pair=r.grid[lag-66][m];
      near(corr(trace,e.level),pair[0]);
      near(corr(diff(trace),diff(e.level)),pair[1]);
      byMode.push(pair[1]);
    }
    best.push(Math.max(...byMode));
  }
  assert.equal(r.best,argmax(best)+66);
  assert.equal(r.oldLimit,e.prior.length-1+(e.forward?1:-148)-63);
  const original=Array.from({length:r.oldLimit-65},(_,j)=>Math.max(...[0,1].map(m=>{
    const v=e.level.map((_,u)=>{
      const k=e.prior.length-1+u+(e.forward?1:-148)-66-j;
      return mean([21,m?42:63,63].map(n=>100*(e.prior[k]/e.prior[k-n]-1)));
    });
    return corr(diff(v),diff(e.level));
  })));
  assert.equal(r.originalBest,argmax(original)+66);
  const others=[...new Set(examples.map(x=>x.symbol))].filter(x=>x!==e.symbol);
  const score=best.map((_,j)=>mean(others.map(sym=>mean(d.slides.filter(x=>x.symbol===sym).map(s=>Math.max(...s.grid[j].map(t=>t[1])))))));
  assert.equal(r.omit,argmax(score)+66);
  if(e.forward){
    checkWave(r);
    near(r.fit[0],corr(e.level,r.paths.phase.slice(1)));
    near(r.fit[1],corr(diff(e.level),diff(r.paths.phase.slice(1))));
  }
}
const methods=['fixed','lag','phase','calendar','blend'];
const turns=(a,limit=0)=>[1,-1].map(sign=>{
  const v=a.map(x=>x*sign);
  let max=1e-10,at=null;
  for(let i=1;i<v.length-1;i++){
    const strength=v[i]-Math.max(Math.min(...v.slice(0,i+1)),Math.min(...v.slice(i)));
    if(v[i]>v[i-1]&&v[i]>=v[i+1]&&strength>max&&strength>=limit){at=i;max=strength}
  }
  return at;
});
for(const a of d.assets){
  assert.equal(a.offsets.length,63);
  for(const t of a.tests)assert.deepEqual(a.offsets[t.offset],[t.n,t.up,t.hits.fixed,t.hits.phase]);
  assert.deepEqual(a.tests.map(t=>t.offset),[0,1,5,21,42]);
  for(const [i,r] of a.history.entries()){
    checkWave(r);
    assert.equal(r.dates.length,64);
    assert.equal(r.actual.length,64);
    if(i)assert.equal(r.dates[0],a.history[i-1].dates[63]);
    assert.ok(r.dates.at(-1)<='2026-10-30');
    assert.deepEqual(r.truth,turns(r.actual,Math.log1p(.03)*100));
  }
  for(const r of [...a.history,...a.views]){
    checkWave(r);
    assert.ok(r.lag>=66&&r.lag<=198);
    assert.equal(r.lag,66+argmax(r.scores));
    for(const key of methods){
      const v=r.paths[key];
      assert.equal(v.length,r.dates.length);
      near(v[0],0);
      near(mean(v.map(x=>x*x)),1);
      assert.deepEqual(turns(v),r.turns[key]);
    }
    const mix=r.paths.phase.map((x,i)=>x+r.paths.calendar[i]);
    near(corr(mix,r.paths.blend),1);
    assert.ok(r.actual.length<=r.dates.length);
  }
  const hist=a.history,t=a.tests[0];
  assert.equal(t.up,hist.filter(r=>r.actual.at(-1)>0).length);
  for(const key of methods){
    assert.equal(t.hits[key],hist.filter(r=>(r.actual.at(-1)>0)===(r.paths[key].at(-1)>0)).length);
    const counts=hist.map((_,j)=>hist.reduce((s,r,i)=>s+r.turns[key].filter((x,k)=>{
      const y=hist[(i+j)%hist.length].truth[k];
      return x!=null&&y!=null&&Math.abs(x-y)<=5;
    }).length,0));
    assert.equal(counts[0],t.timing[key][0]);
    near(mean(counts.slice(1)),t.timing[key][1]);
  }
}
const cases=read('continuation').cases.filter(r=>r.bounce);
assert.equal(d.events.length,cases.length);
for(const [i,r] of d.events.entries()){
  const c=cases[i];
  assert.equal(r.id,c.id);
  assert.equal(r.date,c.date);
  assert.equal(r.fixed,c.flags[0]);
  assert.equal(r.ret,c.ret);
  assert.equal(r.phase==null,r.n<756);
}
console.log('OK 5 traces, 133 lags, omitted symbols, 4 assets, wave synthesis, turns, direction and 404 rebounds');

if(process.argv.includes('--report')){
  const median=a=>{
    const v=a.slice().sort((x,y)=>x-y);
    return (v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2;
  };
  for(const s of d.slides){
    console.log(s.symbol,s.date,'best',s.best,'original',s.originalBest,'excluded',s.omit,
      '66',s.grid[0],'132',s.grid[66],'best fit',s.grid[s.best-66],'phase',s.fit??'historical');
  }
  for(const a of d.assets){
    const gaps=a.offsets.map(x=>x[3]-x[1]);
    console.log(a.name,a.tests[0],'vs always',gaps.filter(x=>x>0).length,'vs B',a.offsets.filter(x=>x[3]>x[2]).length,
      'range',Math.min(...gaps),median(gaps),Math.max(...gaps));
    for(const r of a.views){
      const start=Math.max(0,r.dates.indexOf('2026-12-07')),end=r.dates.findIndex(x=>x>='2027-02-15');
      console.log(r.dates[0],r.parts.map(x=>x[0]),r.lag,r.dates[start],r.dates[end],
        methods.map(k=>r.paths[k][end]>r.paths[k][start]),r.turns.phase.map(i=>i==null?null:r.dates[i]));
    }
  }
  const eligible=d.events.filter(r=>r.phase!=null);
  for(const k of ['phase','fixed']){
    const selected=eligible.filter(r=>r[k]);
    console.log(k,'eligible',eligible.length,'up',eligible.filter(r=>r.ret>0).length,
      'hits',eligible.filter(r=>r[k]===(r.ret>0)).length,'cash included',mean(eligible.map(r=>r[k]?r.ret:0)),
      'full',mean(eligible.map(r=>r.ret)),'selected',selected.length,'up',selected.filter(r=>r.ret>0).length,
      'median',median(selected.map(r=>r.ret)));
  }
}
