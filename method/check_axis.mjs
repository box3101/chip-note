// Cross-check against the independent browser engine without screenshots or Python.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import engine from '../path-engine.js';
import {load} from './generate_path.mjs';

const read=file=>readFileSync(new URL(file,import.meta.url),'utf8').trim();
const data=name=>JSON.parse(read('../'+name+'-data.js').slice(('const '+name+'Data=').length,-1));
const rows=data('axis'),refs=data('trace'),evidence=JSON.parse(read('axis-rea.json'));
const original=JSON.parse(read('trace-rea.json'));
const history=load('DJI');
const {day,iso}=engine;
const close=(a,b,eps=1e-6)=>assert.ok(Math.abs(a-b)<eps,a+' vs '+b);
function sample(v){
  return Array.from({length:253},(_,i)=>{
    const t=i*(v.length-1)/252,j=Math.min(Math.floor(t),v.length-2);
    return v[j]+(t-j)*(v[j+1]-v[j]);
  });
}
function moves(v){
  const diff=v.slice(5).map((x,i)=>x-v[i]),mean=diff.reduce((a,b)=>a+b)/diff.length;
  const norm=Math.hypot(...diff.map(x=>x-mean));
  return diff.map(x=>(x-mean)/norm);
}
function turns(v){
  const points=[];
  for(let i=10;i<v.length-10;i++){
    const s=v.slice(i-10,i+11);
    if(s.indexOf(Math.max(...s))===10)points.push([i,1]);
    else if(s.indexOf(Math.min(...s))===10)points.push([i,-1]);
  }
  return points;
}
function check(line,ref,stats){
  const a=sample(line),b=sample(ref),u=moves(a),v=moves(b);
  close(stats.five,u.reduce((sum,x,i)=>sum+x*v[i],0));
  const pred=turns(a),actual=turns(b);
  assert.equal(stats.count,actual.length);
  assert.equal(stats.generated,pred.length);
  const edges=pred.flatMap(([i,s])=>actual.filter(([j,t])=>s===t&&Math.abs(i-j)<=5).map(([j])=>[i,j]));
  edges.sort(([i,j],[k,l])=>Math.abs(i-j)-Math.abs(k-l)||i-k||j-l);
  const selected=[];
  for(const [i,j] of edges)if(!selected.some(([k,l])=>k===i||l===j))selected.push([i,j]);
  assert.equal(stats.hits,selected.length);
}

assert.deepEqual(rows.map(r=>r.year),[2026,2023]);
for(const row of rows){
  const {year,dates,cut,alternative,uncertain}=row;
  const trace=refs.find(t=>t.year===year),n=dates.length;
  assert.equal(cut,(year-1)+'-12-11');
  assert.equal(trace.values.length,n);
  const grid=row.grid.find(g=>g.mode===row.mode);
  const step=(trace.end-trace.start)/(n-1);
  assert.equal(grid.shift,0);
  assert.ok(grid.test[0]>.95&&grid.rmse<.5);
  assert.ok(row.grid.every(g=>g.test[0]<=grid.test[0]&&g.rmse>=grid.rmse));
  const origin=day(year+'-01-01');
  const sessions=new Set(history.map(([d])=>d));
  // Timestamp presence here audits the historical axis only. The forecast is truncated below.
  const slots=Array.from({length:345},(_,i)=>origin+i).filter(d=>year===2026?sessions.has(d):![0,6].includes(new Date(d*86400000).getUTCDay()));
  assert.deepEqual(slots.slice(3).map(iso),dates.slice(0,slots.length-3));
  for(let m=1;m<=12;m++){
    const i=slots.findIndex(d=>+iso(d).slice(5,7)===m);
    close(trace.months[m-1]-trace.months[0]-i*step,grid.errors[m-1],.0001);
  }
  const frozen=engine.generate(history.filter(([d])=>d<=day(cut)),cut);
  const pts=new Map(frozen.points.map(p=>[p.date,p]));
  const calendar=frozen.points.filter(p=>p.date.startsWith(year+'-')).map(p=>p.date);
  for(const key of ['equal','value']){
    const c=row.cases[key];
    const line=ds=>ds.map(d=>100*Math.log(pts.get(d)[key]/pts.get(ds[0])[key]));
    const path=line(dates);
    path.forEach((x,i)=>close(x,c.after.path[i]));
    check(line(calendar),trace.values,c.before);
    check(path,trace.values,c.after);
    if(alternative)check(line(dates.slice(0,uncertain).concat(alternative)),trace.values,c.tail);
    const ev=evidence['nc-'+year+(key==='value'?'-axisW':'-axisE')];
    assert.equal(ev.before,original[year].step.before);
    assert.equal(ev.changed,c.after.png.changed);
    assert.match(ev.id,/^ev_[a-f0-9]{64}$/);
    assert.match(ev.after,/^[a-f0-9]{64}$/);
  }
  console.log(year,row.mode,grid.rmse,dates[0],dates.at(-1),'OK');
}
