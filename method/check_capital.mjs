import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {join,dirname} from 'node:path';
const file=new URL('../capital-data.js',import.meta.url);
assert.ok(existsSync(file),'Missing shared cash run');
const {events,dates,runs,initial,blends,index}=JSON.parse(readFileSync(file,'utf8').trim().split('=',2)[1].slice(0,-1));
assert.equal(blends?.length,2,'Missing index/cash controls');
assert.ok(Object.values(runs).every(x=>Number.isFinite(x.cases.omit)));
const prices=process.argv[2]?JSON.parse(readFileSync(process.argv[2],'utf8')):null;
const near=(x,y,tol=.00011)=>assert.ok(Math.abs(x-y)<=tol,[x,y]);
if(prices){
  const csv=readFileSync(join(dirname(process.argv[2]),'KOSPI.csv'),'utf8');
  const market=new Map(csv.trim().split(/\r?\n/).slice(1).map(row=>{
    const [date,open,close]=row.split(',');
    return [date,[+open,+close]];
  }));
  assert.deepEqual(blends.map(b=>b.weight),[.25,.20]);
  for(const {weight,nav} of blends){
    let value=initial,stock=0,priorClose=1;
    for(const [i,date] of dates.entries()){
      const [open,close]=market.get(date);
      near(index.nav[i],initial*close/market.get(dates[0])[0]);
      const overnight=stock*(open/priorClose-1);
      value+=overnight;
      stock+=overnight;
      if(!i||date.slice(0,7)!==dates[i-1].slice(0,7))stock=value*weight;
      value+=stock*(close/open-1);
      stock*=close/open;
      priorClose=close;
      near(nav[i],value);
    }
  }
}
for(const e of events){
  if(e.daily)assert.ok(e.fear<=e.daily&&e.first<=e.daily&&e.through<e.daily);
  if(e.confirm)assert.ok(e.daily&&e.confirm>=e.daily);
  if(e.weekly)assert.ok(e.daily&&e.weekly>=e.daily);
}
for(const [key,s] of Object.entries(runs)){
  const mode=key.split('_')[0], trades=s.ledger, changes=new Map(), live=new Map();
  const push=(d,a)=>{if(!changes.has(d))changes.set(d,[]);changes.get(d).push(a)};
  let fees=0;
  assert.equal(s.nav.length,dates.length);
  for(const t of trades){
    const e=events[t.event];
    assert.equal(e.code,t.code);
    const signal=e[({immediate:'origin',half:'daily',split:'daily'})[mode]??mode];
    assert.ok(t.fills.length===1||(mode==='split'&&t.fills.length===2));
    let cost=0,qty=0;
    t.fills.forEach((f,j)=>{
      const d=j?e.confirm:signal;
      assert.equal(dates[dates.indexOf(f.date)-1],d);
      assert.ok(Number.isInteger(f.qty)&&f.qty>0);
      const target=s.nav[dates.indexOf(t.fills[0].date)-1]*.1;
      const half=mode==='half'||(mode==='split'&&e.daily!==e.confirm);
      const max=target/(half?2:1);
      assert.ok(f.qty*f.price*1.0015<=max+.01&&(f.qty+1)*f.price*1.0015>=max-.01);
      cost+=f.qty*f.price*1.0015;
      fees+=f.qty*f.price*.0015;
      qty+=f.qty;
      if(prices)assert.equal(f.price,prices[t.code][f.date][0]);
      push(f.date,{code:t.code,qty:f.qty,cash:-f.qty*f.price*1.0015,phase:0});
    });
    if(t.end){
      assert.ok(t.end>=t.fills.at(-1).date);
      if(prices)assert.equal(t.price,prices[t.code][t.end][t.reason==='hold'?1:0]);
      if(t.reason==='hold')assert.equal(t.held,63);
      const proceeds=qty*t.price*.9985;
      fees+=qty*t.price*.0015;
      near(t.ret,100*(proceeds/cost-1));
      push(t.end,{code:t.code,qty:-qty,cash:proceeds,phase:t.reason==='hold'?2:1});
    }
  }
  let cash=initial,high=initial,mdd=0;
  for(const [i,d] of dates.entries()){
    for(const tx of (changes.get(d)||[]).sort((a,b)=>a.phase-b.phase)){
      cash+=tx.cash;
      assert.ok(cash>=-.0001);
      const shares=(live.get(tx.code)?.shares||0)+tx.qty;
      assert.ok(shares>=0);
      if(!shares)live.delete(tx.code);
      else live.set(tx.code,{shares});
    }
    assert.ok(live.size<=10);
    let nav=cash;
    if(prices)for(const [code,h] of live){
      h.mark=prices[code][d]?.[1]??h.mark;
      nav+=h.shares*h.mark;
    }
    if(prices||!live.size)near(nav,s.nav[i]);
    high=Math.max(high,s.nav[i]);mdd=Math.min(mdd,s.nav[i]/high-1);
  }
  near(s.summary.mdd,100*mdd);
  near(fees,s.summary.cost);
  near(100*(s.nav.at(-1)/initial-1),s.summary.total);
  assert.equal(live.size,s.summary.buys-s.summary.closed);
}
const closed=k=>runs[k].ledger.filter(t=>t.end);
const weekly=new Map(closed('weekly').map(t=>[t.event,t]));
const common=closed('daily').filter(t=>weekly.has(t.event));
const distinct=common.filter(t=>t.fills[0].date!==weekly.get(t.event).fills[0].date);
assert.equal(common.length,91);
for(const [a,b,n,wins,mean] of [['2017','2022',26,17,3.86],['2022','2027',30,10,-1.9],['2017','2027',56,27,.77]]){
  const gaps=distinct.filter(t=>events[t.event].origin>=a&&events[t.event].origin<b)
    .map(t=>weekly.get(t.event).ret-t.ret);
  assert.equal(gaps.length,n);
  assert.equal(gaps.filter(x=>x>0).length,wins);
  near(gaps.reduce((x,y)=>x+y,0)/n,mean,.005);
}
console.log('OK',events.length,'panics',Object.keys(runs).length,'ledgers',dates.length,'days; price replay',Boolean(prices))
