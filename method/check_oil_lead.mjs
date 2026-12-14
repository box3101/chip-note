import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const file=new URL('../oil-lead-data.js',import.meta.url);
assert.ok(existsSync(file),'Missing oil lead experiment');
const str=readFileSync(file,'utf8').trim(),{dates,us,markets}=JSON.parse(str.slice(str.indexOf('=')+1,-1));
const n=dates.length,year=i=>Number(dates[i].slice(0,4)),start=dates.findIndex(d=>d>='2011');
const range=(a,b)=>Array.from({length:Math.max(0,b-a)},(_,i)=>a+i);
const sum=a=>a.reduce((s,v)=>s+v,0),avg=a=>sum(a)/a.length;
const near=(x,y,eps=1e-6)=>assert.ok(Math.abs(x-y)<eps,[x,y]);
assert.equal(dates[0],'2003-01-03');
assert.equal(dates.at(-1),'2026-12-11');
assert.equal(markets.length,3);
for(const x of Object.values(us)){
  assert.equal(x.v.length,n-1);
  x.v.forEach((v,i)=>{
    const delay=(Date.parse(dates[i+1])-Date.parse(x.asof[i]))/86400000;
    assert.ok(v>0&&delay>=7&&delay<=18,[dates[i],delay]);
  });
}
assert.equal(us.oil.v.at(-1),85.15);
const lr=(a,t)=>Math.log(a[t]/a[t-4]);
const input=i=>[1,lr(us.oil.v,i),us.rate.v[i]-us.rate.v[i-4],lr(us.gold.v,i)];
const dot=(a,b)=>sum(a.map((v,i)=>v*b[i]));
function flags(v,side,lag){
  return v.map((x,i)=>i>=8&&i+lag<v.length&&
    v.slice(i-8,i).every(p=>side*(x-p)>0)&&v.slice(i+1,i+lag+1).every(p=>side*(x-p)>=0));
}
function calendar(i,months){
  const a=new Date(dates[i]);
  return Math.min(Date.UTC(a.getUTCFullYear(),a.getUTCMonth()+months,a.getUTCDate()),
    Date.UTC(a.getUTCFullYear(),a.getUTCMonth()+months+1,0));
}
function checkTurns(v,side,L,H,result,calendarMode=false){
  const oil=flags(us.oil.v,side,2),target=flags(v,side,8);
  const records=range(8,n).map(t=>{
    const lo=calendarMode?Math.ceil((calendar(t,3)-Date.parse(dates[t]))/604800000):L;
    const hi=calendarMode?Math.floor((calendar(t,6)-Date.parse(dates[t]))/604800000):H;
    return {t,valid:t+hi+8<n,peaks:range(t+lo,t+hi+1).filter(j=>target[j])};
  });
  const signals=records.filter(r=>oil[r.t]);
  assert.deepEqual(result.events,signals.map(r=>[r.t,r.valid?r.peaks:null]));
  assert.ok(signals.every(r=>r.t+3<n));
  const median=a=>{const s=a.slice().sort((a,b)=>a-b);return (s[Math.floor((s.length-1)/2)]+s[Math.floor(s.length/2)])/2};
  for(const [j,lag] of [3,4].entries()){
    const paths=signals.filter(r=>r.valid).map(({t})=>{
      const hi=calendarMode?Math.floor((calendar(t,6)-Date.parse(dates[t]))/604800000):H;
      const a=v.slice(t+lag,t+hi+1),low=a.indexOf(Math.min(...a));
      return {ret:100*(a.at(-1)/a[0]-1),mae:100*(a[low]/a[0]-1),
        dd:Math.min(...a.map((x,i)=>100*(x/Math.max(...a.slice(0,i+1))-1))),
        back:low===0?null:a.slice(low).findIndex(x=>x>=a[0])};
    });
    const risk=result.risk[j],recovered=paths.filter(t=>t.back>0);
    assert.equal(risk.positive,paths.filter(t=>t.ret>0).length);
    near(risk.mean,avg(paths.map(t=>t.ret)));
    near(risk.median,median(paths.map(t=>t.ret)));
    near(risk.worst,Math.min(...paths.map(t=>t.mae)));
    near(risk.drawdown,Math.min(...paths.map(t=>t.dd)));
    assert.equal(risk.under,paths.filter(t=>t.mae<0).length);
    assert.equal(risk.recovered,recovered.length);
    assert.equal(risk.weeks,median(recovered.map(t=>t.back)));
    let last=-1;
    const valid=records.filter(r=>r.valid).map(({t})=>{
      const end=calendarMode?t+Math.floor((calendar(t,6)-Date.parse(dates[t]))/604800000):t+H;
      const keep=oil[t]&&t+lag>=last;
      if(keep)last=end;
      return {event:oil[t],keep,year:year(end),ret:100*(v[end]/v[t+lag]-1)};
    });
    for(const [label,filter] of Object.entries({base:x=>true,separate:x=>x.keep,
        before:x=>x.event&&x.year<2025,beforeBase:x=>x.year<2025})){
      const values=valid.filter(filter).map(x=>x.ret),s=risk[label];
      assert.equal(s.n,values.length);
      assert.equal(s.positive,values.filter(r=>r>0).length);
      near(s.mean,avg(values));near(s.median,median(values));
    }
  }
  for(const [k,fn] of [['all',()=>true],['early',t=>t<start],['late',t=>t>=start]]){
    const a=records.filter(r=>r.valid&&fn(r.t)),s=a.filter(r=>oil[r.t]),m=result[k];
    const hits=s.filter(r=>r.peaks.length).length;
    assert.deepEqual([m.hits,m.calls,m.base,m.n,m.caught,m.total],
      [hits,s.length,a.filter(r=>r.peaks.length).length,a.length,new Set(s.flatMap(r=>r.peaks)).size,new Set(a.flatMap(r=>r.peaks)).size]);
    const loc=a.map((r,i)=>oil[r.t]?i:null).filter(i=>i!==null);
    const count=a.filter((_,shift)=>loc.filter(i=>a[(i+shift)%a.length].peaks.length).length>=hits).length;
    near(m.p,count/a.length);
  }
}
function checkModel(v,L,H,d){
  const y=t=>Math.log(v[t+H]/v[t+L-1]),trials=range(start,n-H),stride=H-L+1;
  const first=range(4,n-H);
  const x0=avg(first.map(i=>input(i)[1])),y0=avg(first.map(y));
  const a=first.map(i=>input(i)[1]-x0),b=first.map(i=>y(i)-y0);
  near(d.corr,dot(a,b)/Math.sqrt(dot(a,a)*dot(b,b)));
  assert.equal(d.fits.length,16);
  d.fits.forEach((f,j)=>{
    const train=first.filter(i=>year(i+H)<2011+j);
    assert.equal(f.year,2011+j);
    assert.equal(f.n,train.length);
    near(f.mean,avg(train.map(y)));
    for(const betas of [f.oil,f.combo])for(let k=0;k<betas.length;k++){
      near(sum(train.map(i=>(dot(betas,input(i))-y(i))*input(i)[k])),0,1e-7);
    }
  });
  const assess=(idx,score)=>{
    const rows=idx.map(i=>{
      const f=d.fits[year(i)-2011],x=input(i);
      return {i,r:y(i),o:dot(f.oil,x),c:dot(f.combo,x),base:f.mean,s:x[1]};
    });
    const count=fn=>rows.filter(t=>fn(t)===(t.r>0)).length;
    assert.deepEqual([score.n,score.up,score.same,score.inverse,score.oil,score.combo],
      [idx.length,count(()=>true),count(t=>t.s>0),count(t=>t.s<0),count(t=>t.o>0),count(t=>t.c>0)]);
    const loss=k=>sum(rows.map(t=>(t.r-t[k])**2));
    near(score.rOil,1-loss('o')/loss('base'));
    near(score.rCombo,1-loss('c')/loss('base'));
  };
  assert.equal(d.phases.length,stride);
  d.phases.forEach((s,j)=>assess(trials.filter((_,i)=>i%stride===j),s));
  const idx=trials.filter((_,i)=>i%stride===0);
  assert.deepEqual(d.cases.map(a=>a[0]),idx);
  for(const [i,o,c] of d.cases){
    const f=d.fits[year(i)-2011];
    near(o,dot(f.oil,input(i)));near(c,dot(f.combo,input(i)));
  }
  assess(idx.filter(i=>year(i)<2019),d.early);
  assess(idx.filter(i=>year(i)>=2019),d.late);
}
for(const m of markets){
  assert.equal(m.close.length,n);
  for(const [i,w] of m.windows.entries()){
    const [L,H]=i?[13,26]:[6,10];
    assert.deepEqual([w.lo,w.hi],[L,H]);
    for(const [k,side] of [['high',1],['low',-1]]){
      checkTurns(m.close,side,L,H,w[k]);
      if(i)checkTurns(m.close,side,L,H,w.calendar[k],true);
    }
    checkModel(m.close,L,H,w.direction);
    const s=w.direction.phases[0];
    console.log(m.name,L,H,'corr',w.direction.corr,'n/up/same/inverse/oil/combo/r2',Object.values(s).join(' '),
      'wins',...['oil','combo'].map(k=>w.direction.phases.filter(p=>p[k]>p.up).length));
    for(const k of ['high','low'])console.log(k,JSON.stringify(w[k].all),'late',JSON.stringify(w[k].late));
  }
}
console.log('OK: weekly inputs, turns, calendar months, controls, OLS normal equations, cutoffs and all offsets');
