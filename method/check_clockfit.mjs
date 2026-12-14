import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import engine from '../path-engine.js';
import {load,markets} from './generate_path.mjs';

const archive=key=>JSON.parse(readFileSync(new URL('../'+key+'-data.js',import.meta.url),'utf8').trim().replace(/^[^=]*=/,'').slice(0,-1));
const modes=['plain','speed','turn'];
for(const code of Object.keys(markets())){
  const rows=load(code);
  for(const date of ['2022-12-11',engine.iso(rows.at(-1)[0])]){
    const cut=engine.day(date),past=rows.filter(([t])=>t<=cut);
    const poisoned=rows.map(([t,v])=>[t,t<=cut?v:v+Math.log(9)]);
    const plain=engine.timing(rows,date,'plain');
    for(const mode of modes){
      const result=engine.timing(rows,date,mode);
      assert.deepEqual(engine.timing(past,date,mode),result);
      assert.deepEqual(engine.timing(poisoned,date,mode),result);
      assert.deepEqual(result.inputs.map(a=>a.origin),plain.inputs.map(a=>a.origin));
      assert.ok(result.inputs.every(a=>a.end<=date&&a.weight===.2));
      assert.equal(result.points[0].value,100);
      assert.ok(result.points.every((p,i)=>p.equal===plain.points[i].equal&&p.low<=p.high&&p.value>0));
      assert.ok(engine.exportCSV(result).startsWith('date,aligned,unadjusted,'));
    }
  }
}
const rows=load('DJI');
function correlation(a,b){
  const center=x=>x.map(v=>v-x.reduce((s,t)=>s+t,0)/x.length);
  const dot=(x,y)=>x.reduce((s,t,i)=>s+t*y[i],0);
  const x=center(a),y=center(b);
  return dot(x,y)/Math.sqrt(dot(x,x)*dot(y,y));
}
assert.throws(()=>engine.timing(rows.slice(-500),engine.iso(rows.at(-1)[0])),/5개/);
assert.throws(()=>engine.timing(rows,'2022-12-11','oracle'));
for(const {year,cut,dates} of archive('axis')){
  const run=engine.timing(rows,cut,'speed',true);
  console.log(year,run.library.length,run.inputs.map(v=>v.origin));
  assert.ok(run.library.every(a=>a.variants.length===15&&a.variants.every(v=>v.end<=cut)));
  if(process.argv[2]){
    writeFileSync(join(process.argv[2],'timing-'+year+'.json'),JSON.stringify(run));
    continue;
  }
  const {cases,stop}=archive('clockfit').find(r=>r.year===year);
  const y=archive('trace').find(r=>r.year===year).values;
  assert.equal(stop,Math.floor(y.length/2)+1);
  for(const mode of [...modes,'oracle']){
    const model=cases[mode];
    // Independent calendar lookup and 7-day trailing mean, including the fitted control.
    const raw=dates.map(date=>model.settings.reduce((total,[base,offset,speed],i)=>{
      assert.equal(base,run.inputs[i].origin);
      const d=engine.day(date)-engine.day(cut);
      let s=0;
      for(let j=0;j<7;j++){
        const t=engine.day(base)+offset+Math.round((d-j)*speed/100);
        assert.ok(t<=engine.day(cut));
        s+=engine.asof(rows,t)[1];
      }
      return total+s/35;
    },0));
    const path=raw.map(v=>100*(v-raw[0]));
    assert.ok(path.every((v,i)=>Math.abs(v-model.path[i])<1e-7));
    if(mode!=='oracle'){
      const result=engine.timing(rows,cut,mode);
      const prices=dates.map(d=>result.points[engine.day(d)-engine.day(cut)].value);
      assert.ok(path.every((v,i)=>Math.abs(v-100*Math.log(prices[i]/prices[0]))<1e-7));
    }
    const delta=a=>a.slice(stop+4).map((v,i)=>v-a[i+stop-1]);
    assert.ok(Math.abs(correlation(delta(path),delta(y))-model.corr)<1e-8);
    let hits=0,n=0;
    for(let i=stop+4;i<y.length;i+=5){
      n++;
      hits+=Math.sign(+(path[i]-path[i-5]).toFixed(8))===Math.sign(y[i]-y[i-5]);
    }
    assert.equal(model.hits,hits);
    assert.equal(model.count,n);
  }
}
console.log('Timing checks OK');
