import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
function read(name){
  const url=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(url),'Missing '+name+' experiment');
  const str=readFileSync(url,'utf8').trim();
  return JSON.parse(str.slice(str.indexOf('=')+1,-1));
}
const {charts,selected,tests}=read('steps'),annual=read('annual');
const avg=x=>x.reduce((s,v)=>s+v,0)/x.length;
const dot=(a,b)=>avg(a.map((v,i)=>v*b[i]));
const center=a=>a.map(v=>v-avg(a));
const diff=a=>a.slice(1).map((v,i)=>v-a[i]);
function detrend(a){
  const x=center(a.map((_,i)=>i)),b=dot(x,a)/dot(x,x);
  return center(a).map((v,i)=>v-b*x[i]);
}
const corr=(a,b)=>dot(center(a),center(b))/Math.sqrt(dot(center(a),center(a))*dot(center(b),center(b)));
const near=(a,b,t=2e-6)=>assert.ok(Math.abs(a-b)<t,[a,b]);
function lowpass(p,h){
  if(!h)return p;
  const n=p.length,line=p.map((v,i)=>p[0]+i*(p.at(-1)-p[0])/(n-1));
  const x=p.map((v,i)=>v-line[i]),out=line.map(v=>v+avg(x));
  for(let j=1;j<=h;j++)for(const fn of [Math.cos,Math.sin]){
    const basis=x.map((_,i)=>fn(2*Math.PI*i*j/n)),weight=2*dot(x,basis);
    basis.forEach((v,i)=>out[i]+=v*weight);
  }
  return out;
}
for(const [i,c] of charts.entries()){
  assert.equal(c.year,[2023,2026][i]);
  assert.equal(c.cut,(c.year-1)+'-12-11');
  assert.equal(Object.keys(c.paths).length,108);
  const ref=i?annual.lines[0].trace:annual.archive.trace;
  for(const k of Object.keys(c.paths)){
    const [group,type,h]=k.split('-');
    const ys=c.groups[group],w=ys.map((_,j)=>group==='rank'?5-j:1);
    assert.ok(ys.every(y=>y<c.year));
    const v=ys.map(y=>{
      const {price,day}=c.inputs[y];
      if(type==='price')return price;
      if(type==='day')return day;
      assert.equal(type,'week');
      let n=0;
      return [0,...diff(price).map(d=>n+=Math.sign(d))];
    });
    const raw=v[0].map((_,j)=>dot(w,v.map(a=>a[j]))/avg(w));
    const p=lowpass(raw,Number(h));
    assert.equal(p.length,52);
    p.forEach((x,j)=>near(x,c.paths[k][j]));
    [a=>a,detrend,diff].forEach((fn,j)=>near(c.stats[k][j],corr(fn(ref),fn(p))));
  }
  const ranking=Object.keys(c.inputs).filter(y=>c.inputs[y].similarity!==null)
    .sort((a,b)=>c.inputs[b].similarity-c.inputs[a].similarity).map(Number);
  for(const g of ['near3','near5','rank'])assert.deepEqual(c.groups[g],ranking.slice(0,g==='near3'?3:5));
  for(const g of c.grid){
    assert.ok(g.pitch>=5&&g.pitch<=15);
    function strength(pitch){
      const angles=g.train.map(v=>2*Math.PI*v/pitch);
      return Math.hypot(avg(angles.map(Math.sin)),avg(angles.map(Math.cos)));
    }
    const best=strength(g.pitch);
    for(let t=1000;t<=3000;t++)assert.ok(strength(t/200)<=best+1e-8);
    const errors=g.later.map(y=>Math.abs(y-g.offset-g.pitch*Math.round((y-g.offset)/g.pitch)));
    near(Math.max(...errors),g.maxError,.0001);
    assert.equal(g.within,errors.filter(e=>e<=1).length);
    console.log(c.year,g.threshold,g.pitch,g.within,g.later.length,g.maxError);
  }
}
function winner(filter,index=2){
  const k=Object.keys(charts[0].paths).filter(filter).sort((a,b)=>charts[0].stats[b][index]-charts[0].stats[a][index])[0];
  console.log(k,...charts.map(c=>c.stats[k]));
  return k;
}
assert.equal(selected,winner(()=>true));
winner(()=>true,1);
for(const t of ['price','day','week'])winner(k=>k.includes('-'+t+'-'));
for(const c of charts)console.log(c.year,c.groups.near5,c.stats['mid-price-0']);
assert.equal(tests.length,23);
for(const [i,t] of tests.entries()){
  assert.equal(t.year,2004+i);
  const a=t.year===2026?annual.assets[0]:annual.outlook.find(m=>m.code==='DJI').rows.find(r=>r.year===t.year);
  assert.equal(t.actual.length,a.actual.length);
  t.actual.forEach((v,j)=>near(v,a.actual[j]));
  for(const k of ['chosen','all','mid']){
    const values=t[k];
    if(t.year!==2026&&k!=='chosen')values.forEach((v,j)=>near(v,a.paths[k==='all'?'annual':'mid'][j]));
    if(k==='chosen'&&[2023,2026].includes(t.year))assert.deepEqual(values,charts.find(c=>c.year===t.year).paths[selected]);
    const hits=Array.from({length:12},(_,j)=>4*j).filter(j=>(values[j+4]>values[j])===(t.actual[j+4]>t.actual[j])).length;
    assert.equal(t.hits[k],hits);
  }
  assert.equal(t.hits.up,Array.from({length:12},(_,j)=>4*j).filter(j=>t.actual[j+4]>t.actual[j]).length);
  if(t.year>=2024)for(let j=0;j<48;j+=4)assert.ok(t.chosen[j+4]>t.chosen[j]);
}
for(const rows of [tests.slice(0,20),tests.slice(20,22),tests.slice(-1)]){
  console.log(rows[0].year,rows.at(-1).year,Object.fromEntries(['chosen','all','mid','up'].map(k=>[k,rows.reduce((s,t)=>s+t.hits[k],0)])));
}
console.log('OK: 216 paths, 2 image grids at 2 thresholds, 23 years of matched 4-week results');
