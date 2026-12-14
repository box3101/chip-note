import {strict as assert} from 'node:assert';
import {existsSync,readFileSync} from 'node:fs';
const file=new URL('../annual-data.js',import.meta.url);
assert.ok(existsSync(file),'missing annual comparison');
const source=readFileSync(file,'utf8').trim();
const {assets,lines,keys,dates,outlook}=JSON.parse(source.slice(source.indexOf('=')+1,-1));
const avg=a=>a.reduce((x,y)=>x+y,0)/a.length;
const dot=(a,b)=>avg(a.map((v,i)=>v*b[i]));
const center=a=>a.map(x=>x-avg(a));
function detrend(a){
  const t=center(a.map((_,i)=>i)),v=center(a),k=dot(t,v)/dot(t,t);
  return v.map((x,i)=>x-k*t[i]);
}
const z=a=>{const x=center(a),s=Math.sqrt(dot(x,x));return x.map(v=>v/s)};
const corr=(a,b)=>dot(z(a),z(b));
const diff=a=>a.slice(1).map((x,i)=>x-a[i]);
const metrics=(x,y)=>[corr(x,y),corr(detrend(x),detrend(y)),corr(diff(x),diff(y))];
const near=(x,y)=>assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<.00002,[x,y]);
function check(x,y,s){metrics(x,y).forEach((v,j)=>near(v,s[j]))}
assert.equal(dates.length,52);
dates.forEach((d,i)=>assert.equal(Date.parse(d),Date.UTC(2026,0,2+7*i)));
assert.equal(assets.length,2);
assert.equal(lines.length,3);
assert.equal(keys.length,8);
for(const a of assets){
  assert.equal(a.actual.length,50);
  assert.equal(a.cut,'2025-12-24');
  assert.ok(a.lastWeek<=a.cut);
  assert.equal(a.test.length,13);
  for(const [i,t] of a.test.entries()){
    assert.equal(t.year,2013+i);
    assert.equal(t.cut,(t.year-1)+'-12-24');
    assert.ok(t.lastWeek<=t.cut);
    assert.ok(t.years.every(y=>y<t.year));
    for(const k of keys){
      const p=t.paths[k];
      assert.equal(p.length,t.actual.length);
      assert.equal(t.calls[k][0],p.at(-1)>p[0]);
      near(t.calls[k][1],corr(detrend(p),detrend(t.actual)));
      assert.equal(t.calls[k][2],diff(p).filter((v,j)=>(v>0)===(t.actual[j+1]>t.actual[j])).length);
    }
  }
}
function design(a){
  return keys.map(k=>{
    const x=a.paths[k],first=x.slice(0,26),v=detrend(first),s=Math.sqrt(dot(v,v));
    return x.map(y=>y/s);
  });
}
function mix(a,weights){return dates.map((_,i)=>weights.reduce((s,w,j)=>s+w*a[j][i],0))}
for(const r of lines){
  const a=assets[r.asset],y=r.trace;
  assert.equal(y.length,52);
  check(y.slice(0,50),a.actual,r.actual);
  for(const k of keys){
    check(y,a.paths[k],r.stats[k]);
    check(y.slice(26),a.paths[k].slice(26),r.hold[k]);
  }
  const x=design(a),w=r.weights;
  const pred=mix(x,w);
  // First order conditions for non-negative regularized least squares.
  const target=z(detrend(y.slice(0,26))),error=detrend(pred.slice(0,26)).map((v,i)=>v-target[i]);
  for(const [j,v] of w.entries()){
    assert.ok(v>=0);
    const g=dot(error,detrend(x[j].slice(0,26)))+.25*v;
    if(v>0)near(g,0);else assert.ok(g>=-.00002);
  }
  check(y.slice(0,26),pred.slice(0,26),r.fit);
  check(y.slice(26),pred.slice(26),r.valid);
  for(const [i,other] of lines.entries()){
    const cross=mix(design(assets[other.asset]),w);
    check(other.trace.slice(26),cross.slice(26),r.transfer[i]);
  }
}
assert.equal(outlook?.length,7,'include S&P 500');
assert.equal(outlook.at(-1).code,'GSPC');
function tally(study,k){
  const up=r=>r.actual.at(-1)>r.actual[0];
  return [study.filter(up).length,study.filter(t=>t.calls[k][0]===up(t)).length,
    study.reduce((s,t)=>s+t.calls[k][2],0),study.reduce((s,t)=>s+diff(t.actual).filter(v=>v>0).length,0)];
}
for(const market of outlook){
  const long=['DJI','GSPC'].includes(market.code),first=long?1998:2016;
  assert.equal(market.rows.length,2026-first+1);
  for(const [i,r] of market.rows.entries()){
    assert.equal(r.year,i<market.rows.length-1?first+i:2027);
    assert.equal(r.cut,(r.year-1)+'-12-11');
    assert.ok(r.lastWeek<=r.cut&&r.years.every(y=>y<r.year));
    assert.ok(r.dates.every((d,j)=>d.startsWith(String(r.year))&&new Date(d).getUTCDay()===5&&
      (!j||Date.parse(d)-Date.parse(r.dates[j-1])===604800000)));
    assert.equal(r.actual.length,r.year<2026?r.dates.length:0);
    for(const k of keys){
      const v=r.paths[k];
      assert.ok(v.length===r.dates.length&&v.every(Number.isFinite));
      if(r.year<2026){
        assert.equal(r.calls[k][0],v.at(-1)>v[0]);
        near(r.calls[k][1],corr(detrend(v),detrend(r.actual)));
        assert.equal(r.calls[k][2],diff(v).filter((x,j)=>(x>0)===(r.actual[j+1]>r.actual[j])).length);
      }
    }
  }
  console.log(market.name,'always,10y,weekly,weekly always',tally(market.rows.slice(-11,-1),'10'));
}
console.log('OK: 3 traces, 8 models, weights, holdouts, transfers, 132 replays and seven 2027 experiments');
