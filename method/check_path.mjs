import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {runInNewContext} from 'node:vm';
import engine from '../path-engine.js';
import {markets} from './generate_path.mjs';

const script=readFileSync(new URL('../path-engine.js',import.meta.url),'utf8');
const isolated=runInNewContext(script+'\nPricePath',{});
const {day,iso,generate,asof,unpack,csv}=engine;
const hash=a=>createHash('sha256').update(JSON.stringify(a)).digest('hex');
const root=process.argv[2];
assert.equal(iso(engine.shift(day('2024-02-29'),-1)),'2023-02-28');
assert.throws(()=>day('2023-02-29'));
assert.throws(()=>csv('date,close\n2020-01-01,0'));
assert.throws(()=>csv('date,close\n2020-01-01,1\n2020-01-01,3'));
assert.deepEqual(csv('날짜,종가\n20200102,2\n20200101,1'),[[day('2020-01-01'),0],[day('2020-01-02'),Math.log(2)]]);
const toy=Array.from({length:5000},(_,i)=>[day('2012-01-01')+i,1+i*.0001]);
const sample=generate(toy,'2024-02-29');
assert.ok(sample.inputs.every(x=>Math.abs(x.weight-1/sample.inputs.length)<1e-8));
assert.ok(Math.abs(sample.points[300].value-100*Math.exp(.03))<1e-8);
assert.throws(()=>generate(toy.slice(0,800),'2014-01-01'));
assert.throws(()=>generate(toy.filter(([d])=>Math.abs(d-day('2023-11-02'))>21),'2024-02-29'));
const results={};
for(const [code,data] of Object.entries(markets())){
  const rows=unpack(data);
  let hit=[0,0,0],total=0,origins=[];
  for(let year=2015;year<=2026;year++){
    const date=year+'-12-11',cut=day(date);
    let path;
    try{path=generate(rows,date)}catch(e){
      if(!e.message.includes('5개 미만'))throw e;
      continue;
    }
    const truncated=rows.filter(([d])=>d<=cut);
    const modified=rows.map(([d,v])=>[d,d<=cut?v:v+Math.log(9)]);
    assert.equal(hash(isolated.generate(truncated,date)),hash(path));
    assert.equal(hash(generate(modified,date)),hash(path));
    assert.equal(path.points[0].value,100);
    assert.equal(path.points.at(-1).date,(year+2)+'-12-31');
    assert.ok(path.inputs.every(a=>a.end<=date&&a.weight>0));
    assert.ok(Math.abs(path.inputs.reduce((v,a)=>v+a.weight,0)-1)<1e-12);
    assert.ok(path.points.every(p=>p.low<=p.high&&[p.low,p.high,p.value,p.equal].every(v=>Number.isFinite(v)&&v>0)));
    if(root&&code==='DJI'&&[2022,2025].includes(year)){
      writeFileSync(join(root,'price-only-'+(year+1)+'.json'),JSON.stringify(path));
    }
    if(year>2024)continue;
    const run=[0,0,0];
    for(let j=0;j<364;j+=28){
      const a=asof(rows,cut+j),b=asof(rows,cut+j+28);
      assert.ok(cut+j+28-b[0]<=14);
      const actual=Math.sign(b[1]-a[1]);
      const p=path.points;
      const pred=['value','equal'].map(k=>Math.sign(p[j+28][k]-p[j][k]));
      [...pred,1].forEach((v,k)=>{run[k]+=Number(v===actual)});
    }
    hit=hit.map((x,i)=>x+run[i]);
    total+=13;origins.push([year,...run]);
  }
  const final=generate(rows,'2026-12-11');
  const meeting=generate(rows,'2026-10-30');
  results[code]={total,hit,origins,hash:hash(final)};
  console.log(code,total,hit.join('/'),final.inputs.length,hash(final).slice(0,10));
  if(code==='KOSPI'){
    const levels=meeting.points.filter(p=>['2026-12-07','2027-02-15'].includes(p.date));
    console.log('Interview',levels.map(x=>[x.date,x.value,x.equal]),'inputs',meeting.inputs.length);
  }
}
const body='const pathTest='+JSON.stringify(results)+';\n';
const dest=new URL('../path-test.js',import.meta.url);
if(process.argv.includes('--write'))writeFileSync(dest,body);
else assert.ok(readFileSync(dest,'utf8').replaceAll('\r','')===body);
console.log('OK, no chart or later price inputs.');
