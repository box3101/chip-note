import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {near,mean} from './curve_scores.mjs';
const {rows,sources}=JSON.parse(readFileSync(new URL('../october-data.js',import.meta.url),'utf8').trim().split('=')[1].slice(0,-1));
function load(symbol){
  const body=readFileSync(join(process.argv[2],'oct-'+symbol+'.json'));
  assert.equal(createHash('sha256').update(body).digest('hex'),sources[symbol]);
  const q=JSON.parse(body).chart.result[0],bars=q.indicators.quote[0];
  return q.timestamp.map((t,i)=>{
    const c=q.indicators.adjclose[0].adjclose[i];
    return {date:new Date(t*1000).toISOString().slice(0,10),o:bars.open[i]*c/bars.close[i],c};
  });
}
const ibm=process.argv[2]?load('IBM'):null,spy=process.argv[2]?load('SPY'):null;
const ret=(x,y)=>100*(y/x-1);
const nearPct=(x,y)=>near(x,y,.000002);
assert.equal(rows.length,32);
for(const [j,r] of rows.entries()){
  assert.equal(r.year,1994+j);
  assert.equal(r.actual.length,r.dates.length+1);
  assert.equal(r.events.length,r.dates.length);
  assert.equal(r.ret,r.actual.at(-1));
  if(!j)assert.equal(r.prior,null);
  else r.prior.forEach((v,k)=>nearPct(v,mean(rows.slice(0,j).map(({actual:a})=>{
    const pos=(a.length-1)*k/50,l=Math.floor(pos),u=Math.ceil(pos);
    return a[l]+(pos-l)*(a[u]-a[l]);
  }))));
  if(ibm){
    const start=ibm.findIndex(b=>b.date>=r.year+'-10-15');
    const market=spy.filter(b=>b.date>=r.year+'-10-15'&&b.date<=r.year+'-12-31');
    assert.deepEqual(r.dates,market.map(b=>b.date));
    nearPct(r.spy,ret(market[0].o,market.at(-1).c));
    r.dates.forEach((d,i)=>{
      assert.equal(d,ibm[start+i].date);
      nearPct(r.actual[i+1],ret(ibm[start].o,ibm[start+i].c));
    });
    r.control.forEach((v,m)=>{
      const a=ibm.findIndex(b=>b.date>=r.year+'-0'+(m+1)+'-15');
      nearPct(v,ret(ibm[a].o,ibm[a+r.dates.length-1].c));
    });
    for(const [key,t] of Object.entries(r.trades)){
      const first=r.events.findIndex(([f,p],i)=>{
        const ready={trend:true,flow:f,turn:p,both:f&&p}[key],idx=start+i;
        return i<r.dates.length-1&&ready&&ibm.slice(idx-5,idx).every(b=>b.c<ibm[idx].c);
      });
      if(first<0){assert.equal(t,null);continue}
      assert.equal(t.signal,r.dates[first]);
      assert.equal(t.entry,r.dates[first+1]);
      const invalid=r.dates.findIndex((_,i)=>i>first&&i<r.dates.length-1&&
        ibm.slice(start+i-5,start+i).every(b=>b.c>ibm[start+i].c));
      assert.equal(t.invalid,invalid<0?null:r.dates[invalid]);
      assert.equal(t.exit,invalid<0?r.dates.at(-1):r.dates[invalid+1]);
      const open=ibm[start+first+1].o,final=ibm[start+r.dates.length-1].c;
      nearPct(t.ret,ret(open,invalid<0?final:ibm[start+invalid+1].o));
      nearPct(t.hold,ret(open,final));
    }
  }
}
const wins=(a,key)=>a.filter(r=>r[key]>0).length;
assert.deepEqual(['ret','spy'].map(k=>wins(rows,k)),[19,27]);
assert.deepEqual(['ret','spy'].map(k=>wins(rows.slice(16),k)),[8,15]);
assert.equal(rows.filter(r=>r.trades.both).length,15);
console.log('32 IBM seasons and past-only mean paths OK'+(ibm?' with price, benchmark, window and entry/exit checks':''));
