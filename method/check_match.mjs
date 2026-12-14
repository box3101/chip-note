import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
function read(name){
  const url=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(url),'Missing '+name+' study');
  const s=readFileSync(url,'utf8').trim();
  return JSON.parse(s.slice(s.indexOf('=')+1,-1));
}
const {states,markets}=read('match'),annual=read('annual');
const sum=a=>a.reduce((s,x)=>s+x,0);
const avg=a=>sum(a)/a.length;
const dot=(a,b)=>sum(a.map((v,i)=>v*b[i]));
function residual(a){
  const t=a.map((_,i)=>i-(a.length-1)/2),k=dot(a,t)/dot(t,t);
  return a.map((v,i)=>v-avg(a)-k*t[i]);
}
function cor(x,y){
  const a=residual(x),b=residual(y);
  return dot(a,b)/Math.sqrt(dot(a,a)*dot(b,b));
}
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-6,[a,b]);
const days=(a,b)=>(Date.parse(a)-Date.parse(b))/86400000;
assert.equal(Object.keys(states).length,41);
for(const [year,s] of Object.entries(states)){
  const y=+year-1;
  assert.equal(s.vintage,y+'-11');
  assert.equal(s.term,(year-1)%4+1);
  for(const [a,x,b,z] of [s.rate,s.oil]){
    assert.ok(x>0&&z>0);
    assert.ok(days(y+'-12-11',b)>=7&&days(y+'-12-11',b)<=14);
    assert.ok(days(y+'-12-11',a)>=98&&days(y+'-12-11',a)<=105);
  }
  assert.ok(s.ip[0]<=s.vintage&&s.ip[0].startsWith(y+'-'));
  assert.ok(s.ip.slice(1).every(v=>v>0));
}
assert.equal(states[2026].ip[0],'2025-08');
assert.equal(states[2027].ip[0],'2026-10');
function traits(y,rev){
  const s=states[y],ip=s.ip;
  return {rate:s.rate[3]>s.rate[1],oil:s.oil[3]>s.oil[1],ip:rev?ip[4]>ip[3]:ip[2]>ip[1],term:s.term};
}
const modes=['price','full','rate','oil','ip','term','revised'];
function select(r,mode){
  const now=traits(r.year,mode==='revised');
  const scores=Object.keys(r.pool).map(Number).map(y=>{
    assert.ok(y<r.year);
    const prev=traits(y,mode==='revised'),keys=Object.keys(now).filter(k=>k!==mode);
    const matches=keys.filter(k=>prev[k]===now[k]).length;
    const price=(r.pool[y].r+1)/2;
    return [y,mode==='price'?price:(price+matches/keys.length)/2];
  });
  return scores.sort((a,b)=>b[1]-a[1]||b[0]-a[0]).slice(0,5).map(a=>a[0]);
}
const direction=a=>Array.from({length:12},(_,i)=>a[i*4+4]>a[i*4]);
const tally=(a,b)=>a.filter((v,i)=>v===b[i]).length;
function signTest(diffs){
  let ways=new Map([[0,1]]);
  for(const n of diffs){
    const next=new Map();
    for(const [s,v] of ways)for(const j of [s+n,s-n])next.set(j,(next.get(j)||0)+v);
    ways=next;
  }
  return sum([...ways].filter(([s])=>Math.abs(s)>=Math.abs(sum(diffs))).map(x=>x[1]))/2**diffs.length;
}
assert.deepEqual(markets.map(m=>m.code),['DJI','GSPC','KOSPI']);
for(const m of markets){
  assert.equal(m.rows.length,24);
  const history=annual.outlook.find(t=>t.code===m.code).rows;
  for(const [i,r] of m.rows.entries()){
    assert.equal(r.year,2004+i);
    assert.equal(r.cut,(r.year-1)+'-12-11');
    assert.equal(r.actual.length,i===23?0:i===22?50:r.dates.length);
    assert.ok(r.dates.every((d,i)=>d.startsWith(r.year+'-')&&new Date(d).getUTCDay()===5&&(!i||days(d,r.dates[i-1])===7)));
    const old=history.find(x=>x.year===r.year);
    if(old)assert.deepEqual(r.actual,old.actual);
    if(r.year===2026&&m.code==='DJI')assert.deepEqual(r.actual,annual.assets[0].actual);
    const feb=r.dates.findIndex(d=>d.slice(5)>='02-12');
    assert.ok(r.dates[feb].slice(5)<='02-18');
    assert.equal(feb,r.feb);
    const actual=direction(r.actual);
    const ref=m.code==='DJI'?(r.year===2023?annual.archive.trace:r.year===2026?annual.lines[0].trace:null):null;
    for(const mode of modes){
      const selected=select(r,mode);
      assert.deepEqual(selected,r.picks[mode]);
      const v=r.dates.map((_,j)=>avg(selected.map(y=>r.pool[y].p[j])));
      if(['price','full'].includes(mode)){
        v.forEach((x,j)=>near(x,r.paths[mode][j]));
        if(ref)near(cor(v,ref),r.trace[mode]);
      }
      if(i!==23)assert.equal(tally(direction(v),actual),r.hits[mode]);
    }
    if(i!==23)assert.equal(r.hits.up,actual.filter(Boolean).length);
    else assert.equal(r.hits,null);
  }
  const past=m.rows.slice(0,-1),d=past.map(r=>r.hits.full-r.hits.price);
  near(m.p,signTest(d));
  for(const a of [past.slice(0,11),past.slice(11),past]){
    const sums=Object.fromEntries([...modes,'up'].map(k=>[k,sum(a.map(r=>r.hits[k]))]));
    const feb=a.map(r=>[r.paths.price,r.paths.full,r.actual].map(v=>v[r.feb]>v[0]));
    console.log(m.code,a[0].year,a.at(-1).year,JSON.stringify(sums),'Feb price/full/up',...[0,1,2].map(j=>feb.filter(z=>j===2?z[2]:z[j]===z[2]).length));
  }
  const last=m.rows.at(-1);
  for(const t of past){
    const mark=t.dates[t.feb].slice(5);
    assert.ok(mark>='02-12'&&mark<='02-18');
  }
  const downs=past.flatMap(r=>direction(r.paths.full).map((up,i)=>up?null:!direction(r.actual)[i])).filter(x=>x!==null);
  console.log(m.name,'down hits / calls',downs.filter(Boolean).length,downs.length);
  if(m.code==='KOSPI'){
    assert.ok(last.picks.price.includes(1998)&&last.picks.full.includes(2016));
    assert.ok(!last.picks.revised.includes(2016)&&last.picks.revised.includes(1998));
    const four=last.picks.price.filter(y=>y!==1998).map(y=>last.pool[y].p[last.feb]);
    assert.equal(avg(four).toFixed(2),'0.80');
    assert.equal(avg(last.picks.revised.map(y=>last.pool[y].p[last.feb])).toFixed(2),'6.02');
  }
  console.log(m.code,'p',m.p,'revised rankings',past.filter(r=>r.picks.full.join()!==r.picks.revised.join()).length,
    '2027',last.picks.price,last.picks.full,'Feb',last.paths.price[last.feb],last.paths.full[last.feb]);
  for(const r of past.filter(t=>t.trace))console.log(r.year,r.trace);
}
console.log(states[2027]);
console.log('OK 41 dated states, 3 markets, all rankings, macro omissions, published curves, matched tests');
