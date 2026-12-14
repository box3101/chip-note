import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=name=>JSON.parse(readFileSync(new URL('../'+name+'-data.js',import.meta.url),'utf8').trim().split('=')[1].slice(0,-1));
const {rows,short,calendar,walk,control}=read('exit');
const id=r=>r.code+r.origin, base=new Map(read('absorb').rows.filter(r=>r.buy).map(r=>[id(r),r]));
const near=(a,b)=>assert.ok(Math.abs(a-b)<.00011,a+' vs '+b);
const med=a=>{const v=a.slice().sort((a,b)=>a-b);return (v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2};
assert.equal(base.size,822);
assert.equal(rows.length+short.length,822);
for(const r of short){
  assert.ok(r.n>=63&&r.n<126);
  assert.ok(base.delete(id(r)));
}
for(const r of rows){
  const q=base.get(id(r));
  assert.ok(q);
  base.delete(id(r));
  const {close,net,out}=r;
  assert.equal(close.length,146);
  assert.equal(r.opens.length,126);
  assert.equal(r.opens[0],0);
  assert.equal(net.length,126);
  assert.equal(calendar[r.first],q.dates[12]);
  assert.equal(r.start,q.dates[12]);
  assert.equal(r.core,q.core);
  assert.equal(calendar[r.first+125+(r.skip?.[125]||0)],r.end);
  assert.equal(net[0],q.inst[10]);
  const off=x=>x!=null&&x<=0;
  const found={};
  for(let n=1;n<=125;n++){
    const c=close[n+19],down=c<Math.min(...close.slice(n-1,n+19));
    const weak=off(net[n]),avg=close.slice(n,n+20).reduce((a,b)=>a+b,0)/20;
    const maWeak=c<=avg+1e-7;
    if(weak)found.flow??=n+1;
    if(down)found.price??=n+1;
    if(weak&&down)found.both??=n+1;
    if(weak||down)found.either??=n+1;
    if(off(net[n-1])&&down)found.delay??=n+1;
    if(n>=63&&(weak||maWeak))found.extend??=n+1;
    if(n===63)assert.equal(r.strong,maWeak?false:net[n]==null?null:net[n]>0);
  }
  assert.deepEqual(Object.keys(out).sort(),['both','d126','d63','d64','d70','delay','either','extend','flow','price']);
  for(const [k,o] of Object.entries(out)){
    const fixed={d63:63,d70:70,d126:126,d64:64}[k];
    assert.equal(o.n,fixed||found[k]||126,k+' '+id(r));
    assert.equal(o.open,k==='d64'||!!found[k]);
    const values=[0,...close.slice(20,20+o.n-Number(o.open))];
    if(o.open){
      near(r.opens[o.n-1]/10000,o.ret);
      values.push(o.ret); // preserve ties at identical lows for the recovery clock
    }
    near(o.ret,values.at(-1));
    const low=Math.min(...values),at=values.indexOf(low);
    near(o.low,low);
    const back=values.slice(at).findIndex(x=>x>=0);
    assert.equal(o.back,back===-1?null:back);
    let peak=0,mdd=0;
    for(const v of values){peak=Math.max(peak,v);mdd=Math.min(mdd,100*((100+v)/(100+peak)-1))}
    near(mdd,o.mdd);
    near(peak-o.ret,o.give);
  }
  near(out.d63.ret,q.trades[12][0]);
  near(out.d63.mdd,q.trades[12][2]);
  near(100*((100+out.d126.ret)/(100+out.d64.ret)-1),r.forward);
}
assert.equal(base.size,0);
for(const [code,choices] of Object.entries(walk)){
  const g=rows.filter(r=>code==='extra'?!r.core:r.code===code);
  const compare=[];
  for(const r of g){
    const peers=g.filter(x=>x!==r&&x.code===r.code);
    if(!peers.length)continue;
    const alt=peers.map(x=>{
      const {n,open}=x.out.both;
      const ret=open?r.opens[n-1]/10000:r.close[n+19];
      let top=0,dd=0;
      for(const p of r.close.slice(20,19+n).concat([ret])){
        top=Math.max(top,p);
        dd=Math.min(dd,100*((100+p)/(100+top)-1));
      }
      return [ret,dd];
    });
    compare.push([r.out.both.ret,r.out.both.mdd,...[0,1].map(i=>alt.reduce((s,x)=>s+x[i],0)/alt.length),r.out.d63.mdd]);
  }
  assert.equal(compare.length,control[code].n);
  control[code].means.forEach((m,i)=>near(m,compare.reduce((s,x)=>s+x[i],0)/compare.length));
  const test=g.filter(r=>r.start>=(code==='extra'?'2020':'2011'));
  assert.equal(test.length,choices.length);
  test.forEach((r,i)=>{
    const past=g.filter(t=>t.end.slice(0,4)<r.start.slice(0,4));
    const pick=past.length>=3&&med(past.map(t=>t.out.both.ret-t.out.d63.ret))>0;
    assert.deepEqual(choices[i],[id(r),pick?'both':'d63']);
  });
}
console.log('OK: 822 entries,',rows.length,'complete paths, ten exit scenarios, drawdowns, recovery and annual decisions');

function report(label,g){
  const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const summary={};
  for(const k of Object.keys(g[0].out)){
    const all=g.map(r=>r.out[k]),returns=all.map(o=>o.ret);
    const gaps=g.map(r=>r.out[k].ret-r.out.d63.ret);
    const recovered=all.filter(o=>o.back!=null);
    summary[k]={
      up:returns.filter(v=>v>0).length,mean:mean(returns),median:med(returns),day:med(all.map(o=>o.n)),
      better:gaps.filter(x=>x>0).length,gap:med(gaps),worst:Math.min(...all.map(o=>o.mdd)),
      mdd:med(all.map(o=>o.mdd)),low:med(all.map(o=>o.low)),give:med(all.map(o=>o.give)),
      recovery:recovered.length?med(recovered.map(o=>o.back)):null,unrecovered:g.length-recovered.length,
      beatIndex:g.filter(r=>r.out[k].ret>r.market).length
    };
    for(const key in summary[k])if(summary[k][key]!=null)summary[k][key]=+summary[k][key].toFixed(4);
  }
  console.log(label,g.length,'events',new Set(g.map(r=>r.code)).size,'stocks');
  console.table(summary);
  const extended=g.filter(r=>r.out.extend.n>64);
  console.log('extended',extended.length,'better than day 64 open',extended.filter(r=>r.out.extend.ret>r.out.d64.ret).length);
}
if(process.argv.includes('--report')){
  for(const code of Object.keys(walk)){
    const g=rows.filter(r=>code==='extra'?!r.core:r.code===code);
    report(code,g);
    const pick=new Map(walk[code]),test=g.filter(r=>pick.has(id(r)));
    console.log('control',control[code],'walk',test.length,'both',test.filter(r=>pick.get(id(r))==='both').length,
      'median',med(test.map(r=>r.out[pick.get(id(r))].ret)),'baseline',med(test.map(r=>r.out.d63.ret)));
  }
  const extra=rows.filter(r=>!r.core),last=new Map();
  report('before 2022',extra.filter(r=>r.end<'2022'));
  report('since 2022',extra.filter(r=>r.start>='2022'));
  report('complete flow and calendar',extra.filter(r=>!r.net.includes(null)&&!r.skip));
  report('disjoint',extra.slice().sort((a,b)=>a.start.localeCompare(b.start)).filter(r=>{
    if(last.get(r.code)>=r.start)return false;
    last.set(r.code,r.end);
    return true;
  }));
  report('SK without April 2025',rows.filter(r=>r.code==='000660'&&r.origin!=='2025-04-11'));
}
