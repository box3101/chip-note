import {strict as assert} from 'node:assert';
import {existsSync,readFileSync} from 'node:fs';
const read=name=>{
  const file=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(file),'Missing '+name+' study');
  const s=readFileSync(file,'utf8').trim();
  return JSON.parse(s.slice(s.indexOf('=')+1,-1));
};
const d=read('selection'),phase=read('phase');
const keys=['fixed','lag','phase','calendar','blend'];
const near=(a,b)=>assert.ok(Math.abs(a-b)<.000002,[a,b]);
const sum=a=>a.reduce((x,y)=>x+y,0);
const avg=a=>sum(a)/a.length;
function corr(a,b){
  const x=a.map(v=>v-avg(a)),y=b.map(v=>v-avg(b));
  return sum(x.map((v,i)=>v*y[i]))/Math.hypot(...x)/Math.hypot(...y);
}
function context(r){
  const [p,v,t]=r.inputs;
  for(const [i,[from,x,to,y]] of r.inputs.entries()){
    assert.ok(x>0&&y>0&&from<to);
    const delay=(Date.parse(r.date)-Date.parse(to))/86400000;
    assert.ok(delay>=[0,1,7][i]&&delay<=[0,7,15][i]);
  }
  assert.equal(r.good,[p[3]>p[1],v[3]<v[1],t[3]<t[1]].filter(Boolean).length>=2);
}
function verify(r,prior,h){
  if(prior.length<16){assert.equal(r[h+'Pick'],null);return}
  assert.equal(prior.length,16);
  assert.equal(prior.at(-1).end,r.date);
  assert.ok(prior.every((x,i)=>x.end<=r.date&&(!i||prior[i-1].end===x.date)));
  const output=r[h+'Pick'],same=prior.filter(x=>x.good===r.good);
  assert.equal(output.same,same.length);
  let primary=null,base=null,top=0,best=0;
  for(const [j,key] of keys.entries()){
    const all=prior.map(x=>x[h][j]),recent=all.slice(-3).filter(x=>x>0).length;
    const positive=all.filter(x=>x>0).length;
    const [n,mean,last,custom]=output.stats[j];
    assert.equal(n,positive);
    near(mean,avg(all));
    assert.equal(last,recent);
    const score=avg(same.map(x=>x[h][j]));
    if(same.length)near(custom,score);else assert.equal(custom,null);
    if(positive<=8||avg(all)<=0||recent<2)continue;
    if(avg(all)>best){best=avg(all);base=key}
    if(same.length>=4&&score>top){top=score;primary=key}
  }
  assert.equal(output.base,base);
  assert.equal(output.pick,primary);
}
assert.equal(d.length,4);
for(const [j,a] of d.entries()){
  const b=phase.assets[j];
  assert.equal(a.name,b.name);
  assert.equal(a.days,j===3?43:41);
  assert.equal(a.history.length,b.history.length);
  for(const [i,r] of a.history.entries()){
    context(r);
    const row=b.history[i];
    assert.equal(row.dates[0],r.date);
    assert.equal(row.dates.at(-1),r.end);
    near(row.actual.at(-1),100*Math.log(r.last/r.inputs[0][3]));
    // The published log path is rounded to nine decimals. Restore exact entry-price ties.
    const path=[0,...row.actual.slice(1).map(x=>{
      const v=100*(Math.exp(x/100)*r.inputs[0][3]/r.open-1);
      return Math.abs(v)<1e-9?0:v;
    })];
    const low=Math.min(...path),back=path.slice(path.indexOf(low)).findIndex(x=>x>=0);
    let peak=0,mdd=0;
    for(const x of path){peak=Math.max(x,peak);mdd=Math.min(mdd,100*((100+x)/(100+peak)-1))}
    near(path.at(-1),r.trade[0]);near(low,r.trade[1]);near(mdd,r.trade[2]);
    assert.equal(r.trade[3],back<0?null:back);
    for(const [h,n] of [['full',63],['short',a.days]]){
      verify(r,a.history.slice(Math.max(0,i-16),i),h);
      keys.forEach((k,m)=>near(corr(row.paths[k].slice(0,n+1),row.actual.slice(0,n+1)),r[h][m]));
    }
  }
  for(const [i,r] of a.views.entries()){
    context(r);
    assert.equal(r.date,b.views[i].dates[0]);
    r.past.forEach(context);
    for(const h of ['full','short'])verify(r,r.past,h);
  }
  assert.equal(a.offsets.length,63);
  for(const [h,n] of [['full',63],['short',a.days]]){
    const rows=a.history.slice(16);
    const total=[rows.length,0,0,0,0,0,0,0,0];
    rows.forEach((r,i)=>{
      const v=b.history[i+16],up=v.actual[n]>0,choice=r[h+'Pick'];
      const pred=k=>k==null||v.paths[k][n]>0;
      const hit=pred(choice.pick)===up,active=choice.pick!=null;
      const vote=keys.filter(pred).length>=3;
      [up,active,active&&hit,active&&up,hit,pred(choice.base)===up,vote===up,r.good===up].forEach((x,j)=>total[j+1]+=Number(x));
    });
    assert.deepEqual(a.offsets[0][h],total);
  }
}
console.log('OK 4 assets, market release lags, path correlations, 16-window decisions, matched benchmarks and next-open results');

function report(a,b,h){
  const n=h==='full'?63:a.days;
  const [total,up,active,hits,matched,combined,base,vote,good]=a.offsets[0][h];
  const gaps=a.offsets.map(o=>o[h][5]-o[h][1]).sort((x,y)=>x-y);
  const median=g=>{const v=g.slice().sort((x,y)=>x-y);return (v[v.length>>1]+v[(v.length-1)>>1])/2};
  const eligible=a.history.slice(16).map((r,i)=>{
    const v=b.history[i+16],{pick:k,base}=r[h+'Pick'];
    return {r,v,k,base,bull:k&&v.paths[k][n]>0,up:v.actual[n]>0};
  });
  const used=eligible.filter(x=>x.k);
  assert.ok(used.every(x=>x.base!=null));
  const historical=used.filter(x=>(x.v.paths[x.base][n]>0)===x.up).length;
  console.log('same intervals: history only',historical,'changed lines',used.filter(x=>x.k!==x.base).length);
  console.log(a.name,h,'n/up/used/hits/matched/combined/base/vote/market',total,up,active,hits,matched,combined,base,vote,good,
    'offsets',gaps.filter(x=>x>0).length,gaps[0],gaps[31],gaps[62],
    'corr',used.length?avg(used.map(x=>x.r[h][keys.indexOf(x.k)])).toFixed(4):null);
  for(const [i,row] of a.views.entries()){
    if(i&&h==='short')continue;
    const q=b.views[i],p=row[h+'Pick'],j=i?Math.max(0,q.dates.indexOf('2026-12-07')):0;
    const end=i?q.dates.findIndex(x=>x>='2027-02-15'):n;
    console.log(row.date,row.good,p.same,p.base,p.pick,p.pick?q.paths[p.pick][end]>q.paths[p.pick][j]:null);
  }
  if(h==='short')return;
  for(const sub of [used.filter(x=>x.r.end<'2022'),used.filter(x=>x.r.date>='2022')]){
    console.log('period hits,always,selected',sub.filter(x=>x.bull===x.up).length,sub.filter(x=>x.up).length,sub.length);
  }
  const entries=used.filter(x=>x.bull);
  const predicted=used.flatMap(x=>x.v.turns[x.k].map((p,j)=>[p,x.v.truth[j]]));
  const correct=predicted.filter(([p,t])=>p!=null&&t!=null&&Math.abs(p-t)<=5).length;
  console.log('turns hits/calls/actual',correct,predicted.filter(x=>x[0]!=null).length,predicted.filter(x=>x[1]!=null).length);
  if(entries.length){
    const returns=entries.map(x=>x.r.trade[0]);
    console.log('long n/win/mean/median/worstDD/low/recovery/unrecovered/meanCash/always',
      entries.length,returns.filter(x=>x>0).length,avg(returns),median(returns),Math.min(...entries.map(x=>x.r.trade[2])),
      median(entries.map(x=>x.r.trade[1])),median(entries.map(x=>x.r.trade[3]).filter(x=>x!=null)),
      entries.filter(x=>x.r.trade[3]==null).length,sum(returns)/total,avg(eligible.map(x=>x.r.trade[0])));
    const f=entries.sort((x,y)=>x.r.trade[0]-y.r.trade[0])[0];
    console.log('worst',f.r.date,f.r.end,f.k,f.r.trade);
  }
}
if(process.argv.includes('--report'))d.forEach((a,i)=>['full','short'].forEach(k=>report(a,phase.assets[i],k)));
