// Read-only resampling and rule replay, independent of Python / pandas.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';

const read=p=>readFileSync(p,'utf8').trim();
const dataset=name=>JSON.parse(read(new URL('../'+name+'-data.js',import.meta.url)).replace(/^[^=]*=/,'').slice(0,-1));
const {cases,rule,search,scale}=dataset('analog');
const traces=dataset('trace');
const root=process.argv[2];
const avg=a=>a.reduce((x,y)=>x+y,0)/a.length;
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-7,[a,b]);
const lag=(a,k)=>a.slice(k).map((v,i)=>v-a[i]);
const center=a=>a.map((x,i,arr)=>x-avg(arr));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function corr(a,b){
  const u=center(a),v=center(b);
  return dot(u,v)/Math.sqrt(dot(u,u)*dot(v,v));
}
function grid(a){
  return Array.from({length:253},(_,i)=>{
    const j=i*(a.length-1)/252,k=Math.min(a.length-2,Math.floor(j));
    return a[k]+(a[k+1]-a[k])*(j-k);
  });
}
function extrema(a){
  const out=[];
  for(let i=10;i<a.length-10;i++){
    const w=a.slice(i-10,i+11);
    if(w.indexOf(Math.max(...w))===10)out.push([i,1]);
    else if(w.indexOf(Math.min(...w))===10)out.push([i,-1]);
  }
  return out;
}
assert.equal(search.length,72);
assert.deepEqual(rule,[52,'level',3,'log',7]);
assert.deepEqual(search.reduce((a,b)=>a[1]>=b[1]?a:b)[0],rule);
assert.ok(scale>0);
let prices;
if(root){
  prices=new Map();
  const csv=read(join(root,'djia-long.csv')).split(/\r?\n/).slice(1);
  for(const row of csv){
    const [,date,x]=row.split(',');
    if(date>='1914-12'&&date<'1985')prices.set(date,Number(x));
  }
  for(const row of read(join(root,'dow.raw')).split(/\r?\n/).slice(1)){
    const [date,x]=row.split(',');
    if(date<'1999')prices.set(date,Number(x));
  }
  const chart=JSON.parse(read(join(root,'year-DJI.json'))).chart.result[0];
  chart.timestamp.forEach((t,i)=>prices.set(new Date(t*1000).toISOString().slice(0,10),chart.indicators.quote[0].close[i]));
}
function replay(c){
  const dates=[...prices.keys()].filter(x=>x<=c.cut).sort();
  const close=iso=>{
    const i=dates.findLastIndex(x=>x<=iso);
    assert.ok(i>=0&&iso<=c.cut);
    return prices.get(dates[i]);
  };
  function signature(y){
    return Array.from({length:53},(_,i)=>{
      const t=Date.UTC(y-1,11,11-7*(52-i));
      return Math.log(close(new Date(t).toISOString().slice(0,10)));
    });
  }
  const current=signature(c.year);
  const scores=c.every.years.map(y=>[y,corr(current,signature(y))]).sort((a,b)=>b[1]-a[1]);
  assert.deepEqual(scores.slice(0,3).map(t=>t[0]),c.main.years);
  const rows=c.main.years.map(y=>{
    const start=close((y-1)+'-12-31');
    const logs=dates.filter(d=>d.startsWith(String(y))).map(d=>100*Math.log(prices.get(d)/start));
    return grid([0,...logs]);
  });
  const mix=rows[0].map((_,i)=>avg(rows.map(a=>a[i])));
  const smooth=mix.map((_,i)=>avg(mix.slice(Math.max(0,i-3),i+4)));
  smooth.forEach((x,i)=>near((x-smooth[0])*scale,c.main.path[i]));
  const file=key=>JSON.parse(read(join(root,'nc-'+c.year+'-'+key+'.json')));
  const rea=file('price-rea');
  for(const [name,role] of [['ref','before'],['price','after']]){
    const png=Buffer.from(file(name).data_base64,'base64');
    assert.equal(createHash('sha256').update(png).digest('hex'),rea.parameters[role+'_artifact_sha256']);
  }
  assert.equal(rea.normalized_result.changed_pixels,c.png.changed);
  assert.equal(rea.parameters.channel_threshold,0);
}
for(const c of cases){
  const ref=grid(traces.find(t=>t.year===c.year).values);
  assert.equal(c.cut,(c.year-1)+'-12-11');
  assert.equal(c.every.years.length,c.year-1917);
  assert.deepEqual(c.decade.years,c.every.years.filter(y=>y%10===c.year%10));
  for(const a of [c.main,c.every,c.decade]){
    assert.equal(a.path.length,253);
    assert.ok(Math.max(...a.years)<=c.year-2);
    near(corr(a.path,ref),a.level);
    near(corr(lag(a.path,5),lag(ref,5)),a.five);
    near(corr(lag(a.path,1),lag(ref,1)),a.one);
    assert.deepEqual(extrema(a.path),a.generated);
    assert.deepEqual(extrema(ref),a.reference);
    for(const [i,j] of a.pairs){
      assert.ok(Math.abs(i-j)<=5);
      assert.equal(new Map(a.reference).get(j),new Map(a.generated).get(i));
    }
  }
  assert.equal(c.randomScores.length,1000);
  assert.equal(c.randomScores.filter(x=>x>=c.main.five).length,c.randomAbove);
  assert.equal(c.png.union-c.png.overlap,c.png.changed);
  assert.equal(c.eligible,false);
  if(root)replay(c);
}
console.log('OK fixed 2023 rule, shape and turns, random controls',root?'with raw price replay and REA':'from archive');
