import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import analysis from '../absorb-study.js';

const read=name=>JSON.parse(readFileSync(new URL('../'+name+'-data.js',import.meta.url),'utf8').trim().split('=')[1].slice(0,-1));
const {rows,walk}=read('absorb'), pressure=read('pressure'), desks=read('desks');
const key=x=>x.code+x.origin;
const reference=new Map([...pressure.rows,...desks.windows['10'].rows.filter(r=>!desks.core.includes(r.code))].map(r=>[key(r),r]));
assert.equal(rows.length,1924);
assert.equal(reference.size,rows.length);
const near=(a,b)=>assert.ok(Math.abs(a-b)<.00012,'values '+a+' '+b);
for(const r of rows){
  const q=reference.get(key(r));
  assert.ok(q);
  reference.delete(key(r));
  const {dates,close,inst,foreign,vol,ratio,dip,breakout,trades}=r;
  assert.equal(dates[0],r.origin);
  assert.equal(dates[10],q.through);
  assert.equal(dates[12],q.start);
  assert.equal(r.end,q.end);
  assert.deepEqual([...new Set(dates)].sort(),dates);
  assert.equal(r.core,desks.core.includes(r.code));
  if(r.core){
    for(let i=1;i<=10;i++){
      assert.equal(inst[i]-inst[i-1],q.institution.qty[i-1]);
      assert.equal(foreign[i]-foreign[i-1],q.foreign.qty[i-1]);
      assert.equal(vol[i]-vol[i-1],q.volume[i-1]);
    }
  }else near(100*inst[10]/vol[10],q.flow[0]);
  assert.equal(r.buy,inst[10]>0);
  assert.equal(r.tail,inst[10]>inst[8]);
  near(trades[12][0],q.r63);
  near(trades[12][1],q.low);
  near(trades[12][2],q.mdd);
  assert.equal(trades[12][3],q.recovery);
  for(let i=5;i<=11;i++)assert.equal(breakout[i],close[i]>Math.max(...close.slice(i-5,i)));
  const hit={};
  for(let i=1;i<=8;i++){
    if(!(inst[i]>0&&inst[i]>inst[i-1]))continue;
    hit.first??=i;
    if(i>=2)hit[inst[i-1]>inst[i-2]?'two':'turn']??=i;
    if(foreign[i]<foreign[i-1])hit.cross??=i;
    if(ratio[i]>=1.5&&dip[i]&&close[i]>=close[i-1])hit.absorb??=i;
    if(i>=6){
      const now=(inst[i]-inst[i-3])/(vol[i]-vol[i-3]);
      const prev=(inst[i-3]-inst[i-6])/(vol[i-3]-vol[i-6]);
      if(now>0&&now>prev)hit.speed??=i;
    }
  }
  assert.deepEqual(hit,r.hit,key(r));
  for(const i of Object.values(hit)){
    assert.ok(dates[i]<dates[i+1]&&dates[i+1]<dates[i+2]&&dates[i+2]<q.start);
    const [ret,low,mdd,back]=trades[i+2];
    near(ret,100*((100+r.last)/(100+r.open[i+2])-1));
    assert.ok(low<=0&&mdd<=low+.0001&&(back==null||back>=0));
  }
}
for(const [code,counts] of Object.entries(walk)){
  const group=rows.filter(r=>code==='extra'?!r.core:r.code===code);
  const totals=[0,0,0,0];
  for(const x of group.filter(r=>r.origin>=(code==='extra'?'2020':'2011'))){
    const past=group.filter(r=>r.end.slice(0,4)<x.origin.slice(0,4));
    const g=past.filter(r=>!!r.hit.two===!!x.hit.two);
    const vote=a=>a.filter(r=>r.trades[12][0]>0).length*2>=a.length;
    const up=x.trades[12][0]>0;
    totals[0]++;totals[1]+=up;totals[2]+=vote(past)===up;totals[3]+=vote(g.length<3?past:g)===up;
  }
  assert.deepEqual(totals,counts);
  const s=analysis.analyze(group,'two');
  const eight=group.filter(r=>r.inst[8]>0);
  assert.equal(s.eight.n,eight.length);
  const expected=group.map(r=>{
    if(!r.hit.two)return r.buy?r.trades[12][0]:0;
    const cost=r.open[r.hit.two+2];
    return 100*((100+(r.buy?r.last:r.open[12]))/(100+cost)-1);
  });
  near(s.recheck.cash,expected.reduce((x,y)=>x+y,0)/group.length);
  assert.equal(s.recheck.n,s.early.n+s.missed.n);
  assert.equal(s.recheck.up,expected.filter(v=>v>0.00005).length);
  if(code==='000660'){
    assert.equal(s.matched.better,11);
    assert.equal(s.falseHit.up,0);
    assert.equal(s.before.n,1);
  }
}
console.log('OK: 1,924 events, six first hits, prices, fixed exits and annual votes');
