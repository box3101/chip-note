// Independently derive comparisons from published dated event rows.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const data=name=>JSON.parse(readFileSync(new URL('../'+name+'-data.js',import.meta.url),'utf8').trim().split('=')[1].slice(0,-1));
const flow=data('flow'), {rows,walk,pairs,matched}=data('four');
const sum=a=>a.reduce((t,x)=>t+x,0);
const mean=a=>sum(a)/a.length;
const median=a=>{const b=a.slice().sort((a,b)=>a-b);return (b[Math.floor(b.length/2)]+b[Math.floor((b.length-1)/2)])/2};
const core=rows.filter(r=>r.core), ext=rows.filter(r=>!r.core), hy=core.filter(r=>r.code==='000660');
assert.equal(core.length,181);
assert.equal(new Set(rows.map(r=>r.code+r.origin)).size,rows.length);
for(const stock of flow) for(const r of stock.rows){
  const x=core.find(x=>x.code===stock.code&&x.origin===r.origin);
  for(const k of ['date','through','start','end','buy','bounce','r63','turn','market','low','mdd','recovery']) assert.equal(x[k],r[k],stock.code+r.origin+k);
}
assert.equal(hy.filter(r=>r.buy&&r.r63>0).length,9);
assert.equal(hy.filter(r=>r.buy).length,10);
const shared=hy.filter(r=>r.origin>='2017'&&r.end<='2026-08-21');
assert.equal(shared.length,9);
for(const r of shared){
  assert.equal(r.detail.length,7);
  assert.equal(sum(r.detail),r.a+r.b+sum(r.diff.map(x=>x[1])));
  assert.equal(sum(r.detail)>0,r.buy);
}
assert.deepEqual(shared.filter(r=>r.diff.length).map(r=>[r.date,sum(r.diff.map(x=>x[1]))]),[['2022-04-29',17587]]);
const both=r=>r.detail?r.detail[0]>0&&r.detail[1]>0:r.actors[0]&&r.actors[1];
for(const [g,n,up] of [[shared,4,4],[ext,403,195]]){
  assert.equal(g.filter(both).length,n);
  assert.equal(g.filter(r=>both(r)&&r.r63>0).length,up);
}
for(const r of rows){
  assert.ok(r.origin<r.through&&r.through<r.date&&r.date<r.start&&r.start<r.end);
  assert.ok(!r.pinch||r.origin<=r.pinch&&r.pinch<=r.date);
  assert.equal(r.buy,r.a+r.b>0);
  assert.equal(r.season.length,15);
  assert.equal(r.good,median(r.season)>0);
  assert.ok(!r.exit||r.start<=r.exit[0]&&r.exit[0]<r.exit[1]&&r.exit[1]<=r.end);
  assert.equal(r.all,!!(r.buy&&r.turn&&r.good&&r.pinch));
}
assert.equal(pairs.length,10);
for(const pair of pairs){
  const r=hy.find(x=>x.buy&&x.date===pair.date);
  for(const key of ['yes','no']){
    const q=pair[key]; if(!q)continue;
    assert.ok(q.end<r.origin);
    assert.equal(q.buy,key==='yes');
    assert.ok(Math.abs(sum(['fall','bounce','index'].map(k=>Math.abs(q[k]-r[k])))-q.distance)<0.00021);
  }
}
for(const [name,list,year] of [['hy',hy,'2011'],['ext',ext,'2020']]){
  const tally={n:0,up:0,buy:0,pinch:0,good:0,turn:0,all:0};
  for(const r of list.filter(x=>x.date>=year)){
    const past=list.filter(x=>x.end.slice(0,4)<r.date.slice(0,4));
    const up=r.r63>0;
    tally.n++;tally.up+=up;
    for(const key of ['buy','pinch','good','turn','all']){
      const mark=x=>x.buy&&!!x[key];
      const same=past.filter(x=>mark(x)===mark(r)), group=same.length?same:past;
      tally[key]+=((2*group.filter(x=>x.r63>0).length>=group.length)===up);
    }
  }
  assert.deepEqual(tally,walk[name]);
}
const diffs=[];
for(const d of new Set(ext.map(r=>r.date)))for(const bounced of [false,true]){
  const g=ext.filter(r=>r.date===d&&(r.bounce>0)===bounced);
  const sides=[true,false].map(b=>g.filter(r=>r.buy===b).map(r=>r.r63-r.market));
  if(sides.every(v=>v.length)) diffs.push(mean(sides[0])-mean(sides[1]));
}
assert.equal(matched.n,diffs.length);
assert.ok(Math.abs(mean(diffs)-matched.gap)<.000051);
const summary=g=>[g.filter(r=>r.r63>0).length,g.length,+median(g.map(r=>r.r63)).toFixed(2)];
const h=hy.filter(r=>r.buy), e=ext.filter(r=>r.buy);
assert.deepEqual(summary(h),[9,10,22.42]);
assert.deepEqual(summary(e),[324,667,-0.57]);
assert.deepEqual(summary(ext.filter(r=>r.all)),[48,106,-1.21]);
assert.deepEqual(summary(hy.filter(r=>r.post>0)),[9,11,19.19]);
assert.deepEqual(summary(ext.filter(r=>!r.buy)),[539,1050,0.41]);
assert.equal(h.filter(r=>r.exit&&r.exit[2]>r.r63).length,1);
const delta=g=>median(g.filter(r=>r.buy).map(r=>r.r63))-median(g.filter(r=>!r.buy).map(r=>r.r63));
const gaps=[];
for(const code of new Set(ext.map(r=>r.code))){
  const g=ext.filter(r=>r.code===code);
  if([true,false].every(b=>g.filter(r=>r.buy===b).length>=3))gaps.push(delta(g));
}
console.log('Stock gaps: eligible, positive, above full and common-period Hynix',
  gaps.length,gaps.filter(d=>d>0).length,gaps.filter(d=>d>delta(hy)).length,gaps.filter(d=>d>delta(shared)).length);
for(const key of ['yes','no']){
  const gaps=pairs.filter(x=>x[key]?.close).map(x=>h.find(r=>r.date===x.date).r63-x[key].r63);
  console.log('Hynix vs prior weeks',key,gaps.length,gaps.filter(d=>d>0).length,median(gaps));
}
console.log('OK: 181 prior trades, 10 matching sets,',ext.length,'additional events, dates, season, matched returns and annual votes');
