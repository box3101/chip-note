import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';

const file=p=>readFileSync(new URL(p,import.meta.url),'utf8').trim();
const d=JSON.parse(file('../weekly-audit-data.js').split('=')[1].slice(0,-1));
const proof=JSON.parse(file('kospi_cycle/weekly-rea.json'));
assert.equal(proof['nc-wk-mean'].changed,2238);
assert.equal(proof['nc-wk-sine'].changed,2264);
assert.equal(proof['nc-wk-mean'].before,proof['nc-wk-sine'].before);
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
const sd=a=>Math.sqrt(mean(a.map(v=>(v-mean(a))**2)));
const near=(x,y,tol=.00001)=>assert.ok(Math.abs(x-y)<tol,[x,y]);
const direction=(a,i)=>Math.sign(a[i]-a[i-1]);
const norm=a=>a.map(v=>(v-a[49])/sd(a.slice(0,50)));
const peak=a=>a.indexOf(Math.max(...a.slice(50)),50);
const {observed,dates,models}=d;
assert.equal(dates[49],'2026-11-02');
assert.equal(dates[peak(observed)],'2027-01-04');
assert.equal(dates[61],'2027-01-25');
assert.equal(Object.keys(models).length,8);
for(const m of Object.values(models)){
  assert.equal(m.line.length,62);
  near(sd(m.line.slice(0,50)),1);
  assert.equal(m.line[49],0);
  assert.equal(peak(m.line),m.peak);
  const hits=m.line.map((_,i)=>direction(m.line,i)===direction(observed,i)).slice(50);
  assert.equal(hits.filter(Boolean).length,m.direction);
  assert.equal(hits.slice(1).filter(Boolean).length,m.internal);
  near(Math.sqrt(mean(m.line.slice(50).map((v,i)=>(v-observed[i+50])**2))),m.rmse);
}
assert.equal(Object.values(d.shift).filter(r=>r.best<d.shift[0].best).length,34);
assert.equal(d.omit[2020].direction,6);
assert.equal(Object.values(d.omit).filter(v=>v.direction>=10).length,7);
if(process.argv[2]){
  const csv=f=>readFileSync(join(process.argv[2],'kospi_cycle',f),'utf8').trim().split(/\r?\n/).slice(1).map(s=>s.split(','));
  const prices=new Map(csv('prices/KS11-long.csv').filter(([k])=>k<='2026-10-26').map(([k,v])=>[Date.parse(k),+v]));
  const source=csv('target.csv');
  norm(source.map(r=>+r[3])).forEach((v,i)=>near(v,observed[i]));
  const week=604800000;
  function path(y){
    let t=Date.UTC(y,10,1);
    while(new Date(t).getUTCDay()!==1)t+=86400000;
    return dates.map((_,i)=>{
      let j=t+(i-49)*week;
      while(!prices.has(j)&&j>=Date.UTC(2000,0,1))j-=week;
      assert.ok(prices.has(j));
      return Math.log(prices.get(j));
    });
  }
  const years=Array.from({length:20},(_,i)=>2006+i);
  for(const [key,m] of Object.entries(models)){
    if(key==='sine')continue;
    const n=Number(key.slice(1));
    const paths=(key[0]==='B'?years.slice(-n):years.filter(y=>(2026-y)%n===0)).map(path);
    norm(dates.map((_,i)=>mean(paths.map(a=>a[i])))).forEach((v,i)=>near(v,m.line[i],1e-6));
  }
}
console.log("Weekly timeline, scores, stress tests and REA evidence OK");
