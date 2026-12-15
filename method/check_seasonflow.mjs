import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import engine from '../path-engine.js';
import {data,read} from './lag_history.mjs';
import {mean,near} from './curve_scores.mjs';

const {rows}=data('seasonflow'),old=data('absorb').rows.filter(r=>r.buy);
const {day,iso,shift}=engine;
const rea=JSON.parse(read('seasonflow-rea.json'))['nc-spy-seasonadx'];
assert.ok(rea.changed===3442&&rea.before!==rea.after);
assert.equal(rows.length,822);
assert.deepEqual(rows.map(r=>r.code+r.origin),old.map(r=>r.code+r.origin));
const pct=(a,b)=>100*(b/a-1);
for(const [i,r] of rows.entries()){
  const q=old[i];
  assert.equal(q.inst[10],r.net);
  assert.equal(r.through,q.dates[10]);
  assert.equal(r.cut,q.dates[11]);
  assert.equal(r.dates.at(-1),q.end);
  assert.ok(r.net>0);
  assert.equal(r.actual.length,64);
  assert.equal(r.dates.length,64);
  assert.equal(r.line!==null,r.anchors.length>=3);
  assert.equal(r.signal===11,q.breakout[11]);
  if(r.line)assert.equal(r.line.length,64);
  assert.equal(r.up,r.line&&r.trade?r.line.at(-1)>r.line[r.signal-11]:null);
  if(r.trade){
    assert.ok(r.signal>=11&&r.signal<=20);
    const path=[r.trade.open,...r.actual.slice(r.signal-10)].map(v=>v+100);
    near(pct(path[0],path.at(-1)),r.trade.ret,.0001);
    near(pct(path[0],Math.min(...path)),r.trade.low,.0001);
    near(Math.min(...path.map((v,k)=>pct(Math.max(...path.slice(0,k+1)),v))),r.trade.mdd,.0001);
    if(r.signal===11)assert.equal(r.trade.ret,q.trades[12][0]);
  }
}
if(process.argv[2]){
  const raw=readFileSync(join(process.argv[2],'seasonflow-audit.ndjson'),'utf8');
  let checked=0;
  for(const block of raw.trim().split(/\r?\n/)){
    const code=block.slice(0,6);
    const {index,data:quotes}=JSON.parse(block.slice(7));
    const ticks=index.map(t=>t/86400),close=quotes.map(v=>v[1]);
    for(const r of rows.filter(row=>row.code===code)){
      const cut=day(r.cut),last=ticks.indexOf(cut);
      const anchors=[],lines=[];
      for(let k=1;shift(cut,-k)>=ticks[0];k++){
        const d=shift(cut,-k),i=ticks.findLastIndex(v=>v<=d);
        if(i+63>last||d-ticks[i]>7||ticks[i+63]-ticks[i]>120)continue;
        anchors.unshift(iso(ticks[i]));
        lines.push(close.slice(i,i+64).map(v=>pct(close[i],v)));
      }
      assert.deepEqual(anchors,r.anchors);
      if(r.line)r.line.forEach((v,j)=>near(v,mean(lines.map(a=>a[j])),1e-7));
      const pos=Array.from({length:10},(_,i)=>i+last).find(i=>close[i]>Math.max(...close.slice(i-5,i)));
      assert.equal(r.signal,pos==null?null:pos-last+11);
      r.actual.forEach((v,j)=>near(v,pct(close[last],close[last+j]),.000006));
      if(r.trade)near(r.trade.ret,pct(quotes[pos+1][0],close[last+63]),.000051);
      checked++;
    }
  }
  assert.equal(checked,822);
}
function summarize(a){
  const subset=a.filter(r=>r.up!==null);
  const ref=mean(subset.map(r=>r.trade.ret));
  const keep=mean(subset.map(r=>r.up?r.trade.ret:0));
  const trials=new Float64Array(1000);
  for(const r of subset){
    const bits=Buffer.from(r.random,'hex');
    assert.equal(bits.length,125);
    for(let i=0;i<1000;i++)if(bits[i>>3]&(128>>(i%8)))trials[i]+=r.trade.ret;
  }
  return [subset.length,subset.filter(r=>r.up).length,+ref.toFixed(4),+keep.toFixed(4),
    trials.filter(v=>v/subset.length>=keep-1e-9).length];
}
assert.deepEqual(summarize(rows.filter(r=>!r.core)),[436,258,3.6237,1.8858,810]);
assert.deepEqual(summarize(rows.filter(r=>r.core)),[69,49,2.8241,4.2802,36]);
assert.deepEqual(summarize(rows.filter(r=>!r.core&&r.turn)),[131,74,3.0315,2.755,405]);
console.log('822 net flows, outcomes, 1000 controls and REA record verified'+(process.argv[2]?' with independent price replay':''));
