import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8');
const {google:g,cocoa:c,korea}=JSON.parse(read('../will-data.js').split('=')[1].trim().slice(0,-1));
const proofs=JSON.parse(read('will-rea.json'));
for(const [key,n] of Object.entries({mid:827,forum:4929,same:2417,delayed:1703})){
  const tag=['mid','forum'].includes(key)?'will':'willcc';
  assert.equal(proofs['nc-'+tag+'-'+key].changed,n);
}
const sum=a=>a.reduce((s,v)=>s+v,0);
const near=(x,y,tol=.0001)=>assert.ok(Math.abs(x-y)<tol,[x,y]);
assert.equal(g.dates.length,162);
assert.equal(g.dates.at(-1),'2020-09-01');
assert.equal(g.last.toFixed(2),'1600.14');
const e=g.line.map((v,i)=>734*Math.abs(Math.log(v/g.observed[i])));
near(sum(e)/162,g.scores.mid[2].mae);
assert.equal(e.slice(118).filter(v=>v<=3).length,42);
assert.equal(c.line.length,46);
assert.equal(c.close.filter((v,i)=>(v-c.observed[i])*(v-c.stop[i])<0).length,6);
assert.ok(c.scores.delayed.mae<c.scores.same.mae);
for(const group of Object.values(korea))for(const block of Object.values(group))for(const s of Object.values(block)){
  assert.equal(s.trades.length,s.n);
  assert.equal(s.trades.filter(t=>t.ret>0).length,s.wins);
  near(sum(s.trades.map(t=>t.ret))/s.n,s.avg);
  assert.equal(Math.min(...s.trades.map(t=>t.ret)),s.worst.ret);
  assert.equal(s.trades.filter(t=>t.recovery===null).length,s.unrecovered);
  for(let i=1;i<s.n;i++)assert.ok(s.trades[i-1].exit<s.trades[i].entry);
}
if(process.argv[2]){
  const root=process.argv[2];
  const {timestamp,indicators}=JSON.parse(readFileSync(join(root,'pp-googl.json'),'utf8')).chart.result[0];
  const q=indicators.quote[0],arr=key=>q[key].map(v=>Math.round(v*2000)/100);
  const [high,low,close,open]=['high','low','close','open'].map(arr);
  const dates=timestamp.map(t=>new Date(t*1000).toISOString().slice(0,10));
  const n=dates.indexOf('2020-09-02');
  high[n]=1698.42;
  low[n]=1660.19;
  const tr=high.map((v,j)=>Math.max(v-low[j],Math.abs(v-close[j-1]),Math.abs(low[j]-close[j-1])));
  let sign=1,level=-Infinity,peak=-Infinity,count=0;
  for(let i=66;i<=n;i++){
    const m=(high[i]+low[i])/2,span=sum(tr.slice(i-65,i+1))*2.236/66;
    if(sign*(m-level)<0){sign*=-1;peak=-Infinity;level=-sign*Infinity;}
    peak=Math.max(peak,sign*m);
    level=sign*Math.max(sign*level,peak-span);
    const j=g.dates.indexOf(dates[i]);
    if(j>=0){
      near(g.line[j],level);
      assert.equal(sign===1,g.side[j]);
      count++;
    }
  }
  near(level,g.last);
  assert.equal(count,162);
  for(const run of Object.values(g.runs))for(const t of run){
    const j=dates.indexOf(t.exit);
    near(100*((t.forced?close[j]:open[j])/open[dates.indexOf(t.entry)]-1),t.ret);
  }
  for(const [code,groups] of Object.entries(korea)){
    const csv=readFileSync(join(root,code+'-bars.csv'),'utf8').trim().split(/\r?\n/).slice(1);
    const prices=new Map(csv.map(row=>{const [d,o,,,v]=row.split(',');return [d,[+o,+v]];}));
    for(const block of Object.values(groups))for(const s of Object.values(block)){
      let cash=1;
      for(const t of s.trades){
        const multiple=prices.get(t.exit)[+t.forced]/prices.get(t.entry)[0]*.999**2;
        near(100*(multiple-1),t.ret);
        cash*=multiple;
      }
      near(100*(cash-1),s.total);
    }
  }
}
console.log('WillTrend display, position changes, two-chart checks and compound returns OK');
